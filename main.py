#!/usr/bin/env python3
"""
Web Traffic Simulator Runner

Entry point for running traffic simulation campaigns.
"""

import concurrent.futures
import json
import os
import sys

# Add project root to Python path
sys.path.insert(0, os.path.dirname(__file__))

from src.web_traffic_simulator import run_simulation

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "config")
MASTER_CONFIG_PATH = os.path.join(CONFIG_DIR, "master.json")


def load_json(filepath):
    """Load a JSON file and return its contents."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def run_target(target, master_config):
    """Run the simulation for a single target.

    Each target names its own endpoints, so no site is hard-coded here. A target
    is a dict with ``detail_url``, ``click_url`` and ``data_id``; ``name`` is an
    optional label for the logs.
    """
    name = str(target.get("name") or target["detail_url"]).strip()

    config_dict = {
        "detail_url": target["detail_url"],
        "click_url": target["click_url"],
        "data_id": target["data_id"],
        "agents_file": master_config.get("agents_file", "rotation_agents.txt"),
    }

    clicks = master_config.get("clicks_per_target", 1000)
    workers = master_config.get("parallel_workers", 4)
    min_delay = master_config.get("min_delay", 1)
    max_delay = master_config.get("max_delay", 300)

    print(f"Starting target: {name}")
    run_simulation(
        count=clicks,
        min_delay=min_delay,
        max_delay=max_delay,
        workers=workers,
        config_dict=config_dict,
    )
    print(f"Finished target: {name}")


def main():
    # Check if master config exists
    if not os.path.exists(MASTER_CONFIG_PATH):
        # Fallback to original single-config behavior
        run_simulation()
        return

    master_config = load_json(MASTER_CONFIG_PATH)
    targets_file = master_config.get("targets_file", "targets.json")
    targets_path = os.path.join(CONFIG_DIR, targets_file)

    if not os.path.exists(targets_path):
        print(f"Targets file not found: {targets_path}")
        print("Falling back to single config.json")
        run_simulation()
        return

    targets = load_json(targets_path)
    pending_targets = [t for t in targets if not t.get("done", False)]

    if not pending_targets:
        print("All targets are already done.")
        return

    max_concurrent = master_config.get("max_concurrent_targets", 2)
    print(
        f"Running {len(pending_targets)} targets with max {max_concurrent} concurrent"
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_concurrent) as executor:
        futures = {
            executor.submit(run_target, target, master_config): target
            for target in pending_targets
        }
        for future in concurrent.futures.as_completed(futures):
            target = futures[future]
            try:
                future.result()
            except Exception as e:
                label = target.get("name") or target.get("detail_url", "target")
                print(f"Target {label} failed: {e}")


if __name__ == "__main__":
    main()
