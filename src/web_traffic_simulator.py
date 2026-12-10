#!/usr/bin/env python3
"""
Web Traffic Simulator Script

This script simulates authorized user-like sessions and click events on configured endpoints for testing.
Configuration is loaded from config.json.
"""

import concurrent.futures
import ipaddress
import json
import logging
import os
import random
import signal
import threading
import time
from typing import Any, Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --------------------------------------------------------------
# Configure logging
# --------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# --------------------------------------------------------------
# Global state for graceful shutdown
# --------------------------------------------------------------
shutdown_requested = False
simulation_stats = {
    "total_attempts": 0,
    "successful_visits": 0,
    "failed_visits": 0,
    "start_time": None,
}


def signal_handler(signum: int, frame) -> None:
    """Handle shutdown signals gracefully."""
    global shutdown_requested
    shutdown_requested = True
    logger.info(
        "Shutdown signal received. Completing current simulation and exiting gracefully..."
    )


def print_final_stats() -> None:
    """Print final statistics of the simulation campaign."""
    if simulation_stats["start_time"]:
        duration = time.time() - simulation_stats["start_time"]
        logger.info("=" * 50)
        logger.info("SIMULATION CAMPAIGN COMPLETED")
        logger.info("=" * 50)
        logger.info("Total attempts: %d", simulation_stats["total_attempts"])
        logger.info("Successful visits: %d", simulation_stats["successful_visits"])
        logger.info("Failed visits: %d", simulation_stats["failed_visits"])
        if simulation_stats["total_attempts"] > 0:
            success_rate = (
                simulation_stats["successful_visits"]
                / simulation_stats["total_attempts"]
            ) * 100
            logger.info("Success rate: %.1f%%", success_rate)
        logger.info("Campaign duration: %.1f seconds", duration)
        logger.info("=" * 50)


# --------------------------------------------------------------
# Load configuration from JSON file
# --------------------------------------------------------------
CONFIG_FILE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "config", "config.json"
)


def load_config(filepath: str = CONFIG_FILE) -> Dict[str, Any]:
    """
    Load simulation settings from a JSON configuration file.

    Raises:
        FileNotFoundError: If the config file does not exist.
        json.JSONDecodeError: If the file contains invalid JSON.
    Returns:
        dict: Configuration settings.
    """
    if not os.path.exists(filepath):
        logger.error("Configuration file not found: %s", filepath)
        raise FileNotFoundError(f"Configuration file not found: {filepath}")
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in config file: %s", e)
        raise
    return config


# Load settings
try:
    config = load_config()
except Exception:
    logger.critical("Failed to load configuration. Exiting.")
    exit(1)

# Required settings
try:
    DETAIL_URL = config["detail_url"]
    CLICK_URL = config["click_url"]
    DATA_ID = config["data_id"]
except KeyError as e:
    logger.critical("Missing required config key: %s", e)
    exit(1)

# Optional settings with defaults
RUN_COUNT = config.get("run_count", 20)
PARALLEL_WORKERS = config.get("parallel_workers", 1)
agents_file = config.get("agents_file", "rotation_agents.txt")
# If agents_file is relative, make it relative to config directory
if not os.path.isabs(agents_file):
    AGENTS_FILE = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "config", agents_file
    )
else:
    AGENTS_FILE = agents_file
MIN_DELAY = config.get("min_delay", 1)
MAX_DELAY = config.get("max_delay", 300)


def create_session_with_retries() -> requests.Session:
    """
    Create a requests.Session with automatic retries for transient errors.
    """
    session = requests.Session()
    retry = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def random_ip() -> str:
    """Generate a globally routable IPv4-style unicast test value."""
    while True:
        ip_addr = ipaddress.IPv4Address(random.getrandbits(32))
        if ip_addr.is_global and not ip_addr.is_multicast:
            return str(ip_addr)


def load_user_agents(filepath: str = AGENTS_FILE) -> List[str]:
    """Load User-Agent strings from a file (one per line)."""
    if not os.path.exists(filepath):
        logger.error("User-Agent file not found: %s", filepath)
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        agents = [line.strip() for line in f if line.strip()]
    if not agents:
        logger.warning("No user agents loaded from file.")
    return agents


def simulate_session(
    session: requests.Session,
    user_agents: List[str],
    detail_url: str,
    click_url: str,
    data_id: str,
    worker_id: int = 0,
) -> bool:
    """
    Simulate a single user session:
      1. Load detail page to register a view
      2. Send a click event with simulated IP and User-Agent

    Returns:
        bool: True if simulation completed successfully, False otherwise
    """
    ip_addr = random_ip()
    ua = random.choice(user_agents)
    logger.info(
        "[worker-%d] Sending visit simulation: IP=%s UA=%s", worker_id, ip_addr, ua
    )

    headers = {"User-Agent": ua}

    # Step 1: register page view
    try:
        session.get(detail_url, headers=headers, timeout=10)
        logger.info("[worker-%d] Page visit registered successfully", worker_id)
    except requests.RequestException as e:
        logger.error("[worker-%d] Failed to register page visit: %s", worker_id, e)
        return False

    # Step 2: register click event
    params = {
        "id": data_id,
        "ipaddress": ip_addr,
        "_": random.randint(int(1e12), int(2e12)),
    }
    headers.update({"Referer": detail_url, "Accept": "*/*"})
    try:
        response = session.get(click_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        logger.info(
            "[worker-%d] Visit simulation completed successfully: status=%s",
            worker_id,
            response.status_code,
        )
        return True
    except requests.HTTPError as e:
        logger.error("[worker-%d] Click endpoint HTTP error: %s", worker_id, e)
        return False
    except requests.RequestException as e:
        logger.error("[worker-%d] Failed to send click event: %s", worker_id, e)
        return False


def _worker_campaign(
    worker_id: int,
    visit_count: int,
    user_agents: List[str],
    detail_url: str,
    click_url: str,
    data_id: str,
    min_delay: float,
    max_delay: float,
) -> Dict[str, int]:
    """
    Run a slice of the simulation campaign in a worker thread.

    Each worker gets its own requests.Session because Session is not thread-safe
    when shared across threads.
    """
    session = create_session_with_retries()
    stats = {"total_attempts": 0, "successful_visits": 0, "failed_visits": 0}

    for i in range(1, visit_count + 1):
        if shutdown_requested:
            logger.info("[worker-%d] Shutdown requested, stopping...", worker_id)
            break

        logger.info(
            "[worker-%d] Starting visit simulation %d/%d", worker_id, i, visit_count
        )
        stats["total_attempts"] += 1

        success = simulate_session(
            session, user_agents, detail_url, click_url, data_id, worker_id=worker_id
        )
        if success:
            stats["successful_visits"] += 1
        else:
            stats["failed_visits"] += 1

        # Check for shutdown request before delay
        if shutdown_requested or i == visit_count:
            break

        delay = random.uniform(min_delay, max_delay)
        logger.info(
            "[worker-%d] Waiting %.1f seconds before next visit", worker_id, delay
        )

        # Sleep in small chunks to allow quick response to shutdown
        sleep_chunks = int(delay)
        sleep_remainder = delay - sleep_chunks

        for _ in range(sleep_chunks):
            if shutdown_requested:
                break
            time.sleep(1)

        if not shutdown_requested and sleep_remainder > 0:
            time.sleep(sleep_remainder)

    return stats


def run_simulation(
    count: int = RUN_COUNT,
    min_delay: float = MIN_DELAY,
    max_delay: float = MAX_DELAY,
    workers: int = PARALLEL_WORKERS,
    config_dict: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Execute the traffic simulation campaign with randomized delays between visits.

    Args:
        count (int): Number of visit simulations to execute.
        min_delay (float): Minimum wait time between visits (seconds).
        max_delay (float): Maximum wait time between visits (seconds).
        workers (int): Number of parallel workers to run.
        config_dict (dict, optional): Override global config with these values.
    """
    global shutdown_requested, simulation_stats

    if workers < 1:
        workers = 1

    # Use provided config or fall back to globals
    if config_dict is not None:
        detail_url = config_dict["detail_url"]
        click_url = config_dict["click_url"]
        data_id = config_dict["data_id"]
        agents_file = config_dict.get("agents_file", "rotation_agents.txt")
        if not os.path.isabs(agents_file):
            agents_file = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "config", agents_file
            )
    else:
        detail_url = DETAIL_URL
        click_url = CLICK_URL
        data_id = DATA_ID
        agents_file = AGENTS_FILE

    # Set up signal handlers for graceful shutdown (only in main thread)
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    user_agents = load_user_agents(agents_file)
    if not user_agents:
        logger.critical("No User-Agent strings available. Exiting.")
        return

    simulation_stats["start_time"] = time.time()

    logger.info(
        "Starting traffic simulation campaign: %d visits planned using %d worker(s)",
        count,
        workers,
    )
    logger.info("Press Ctrl+C to stop gracefully")

    base_count, extra = divmod(count, workers)
    futures = []

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            for worker_id in range(workers):
                visit_count = base_count + (1 if worker_id < extra else 0)
                if visit_count <= 0:
                    continue
                futures.append(
                    executor.submit(
                        _worker_campaign,
                        worker_id,
                        visit_count,
                        user_agents,
                        detail_url,
                        click_url,
                        data_id,
                        min_delay,
                        max_delay,
                    )
                )

            for future in concurrent.futures.as_completed(futures):
                try:
                    worker_stats = future.result()
                    simulation_stats["total_attempts"] += worker_stats["total_attempts"]
                    simulation_stats["successful_visits"] += worker_stats[
                        "successful_visits"
                    ]
                    simulation_stats["failed_visits"] += worker_stats["failed_visits"]
                except Exception as e:
                    logger.error("Worker failed with error: %s", e)

    except KeyboardInterrupt:
        logger.warning("Keyboard interrupt received, shutting down gracefully...")
    except Exception as e:
        logger.critical("Unexpected error in simulation campaign: %s", e)
    finally:
        print_final_stats()
