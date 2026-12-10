"""Build a web-traffic-simulator config.json from a target page.

Given the URL of a page the simulator should exercise, this fetches the page,
reads the session id out of it, and writes a ready config.json next to this
script. Nothing about a specific site is hard-coded: the id pattern and the
click endpoint are options you point at whatever target you are authorized to
test. Only run it against a site you own or have explicit permission to test.
"""

import argparse
import json
import os
import re
from urllib.parse import urljoin, urlparse

import requests

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")

# The target page exposes a numeric session id in a small inline script. The
# default matches `var id = 12345;`; override --id-pattern for another site.
DEFAULT_ID_PATTERN = r"var\s+id\s*=\s*(\d+)"
# Click endpoint, relative to the target's scheme + host. Override for the site.
DEFAULT_CLICK_PATH = "/click"


def build_config(url, click_url, data_id, existing=None):
    config = {
        "detail_url": url,
        "click_url": click_url,
        "data_id": data_id,
        "run_count": 300,
        "agents_file": "rotation_agents.txt",
        "min_delay": 1,
        "max_delay": 300,
    }
    # Preserve any fields the user already tuned; only refresh the ones above.
    if existing:
        merged = dict(existing)
        merged.update(config)
        return merged
    return config


def update_config(url, click_url=None, click_path=DEFAULT_CLICK_PATH,
                  id_pattern=DEFAULT_ID_PATTERN, config_path=DEFAULT_CONFIG_PATH):
    print(f"Fetching URL: {url}")
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except requests.exceptions.RequestException as error:
        print(f"Error fetching page: {error}")
        return False

    match = re.search(id_pattern, response.text)
    if not match:
        print("Could not find the session id with the given pattern.")
        return False
    data_id = match.group(1)
    print(f"Found session id: {data_id}")

    if not click_url:
        parsed = urlparse(url)
        click_url = urljoin(f"{parsed.scheme}://{parsed.netloc}", click_path)

    existing = None
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as handle:
            try:
                existing = json.load(handle)
            except json.JSONDecodeError:
                print("Existing config.json is invalid; writing fresh defaults.")

    config = build_config(url, click_url, data_id, existing)
    with open(config_path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
    print(f"Configuration written to {config_path}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="target page URL (prompted if omitted)")
    parser.add_argument("--click-url", help="full click endpoint URL (overrides --click-path)")
    parser.add_argument("--click-path", default=DEFAULT_CLICK_PATH,
                        help=f"click path on the target host (default: {DEFAULT_CLICK_PATH})")
    parser.add_argument("--id-pattern", default=DEFAULT_ID_PATTERN,
                        help="regex with one group capturing the session id")
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH,
                        help="where to write config.json (default: next to this script)")
    args = parser.parse_args()

    target = args.url or input("Enter target URL: ")
    ok = update_config(target, click_url=args.click_url, click_path=args.click_path,
                       id_pattern=args.id_pattern, config_path=args.config)
    raise SystemExit(0 if ok else 1)
