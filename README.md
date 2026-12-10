# Web Traffic Simulator

A Python tool for authorized security testing and QA of web traffic handling. It is designed for lawful testing, development, and research on applications you own or have explicit permission to assess, not for bypassing restrictions, evading limits, inflating metrics, or generating unauthorized traffic.

## Authorized use only

This project is a security testing tool for legitimate, permission-based use. Do not use it to bypass access controls, evade rate limits, manipulate analytics or engagement metrics, violate terms of service, or interact with third-party systems without authorization.

Generated IP-style values are test inputs sent to the configured endpoint. This tool does not proxy traffic, hide the real network source, or provide anonymity.

## Why this tool?

This tool was originally developed after I discovered a validation flaw in an IP-based visitor counting mechanism used by a web application. The script was created to reproduce the issue in a controlled, authorized environment and verify that traffic-handling behavior could be tested safely and consistently. Nothing about that application is baked in: every endpoint is configuration you supply for a target you are allowed to test.

## Overview

The simulator replicates user-like behavior by generating controlled test traffic with configurable timing and headers. It enables effective testing of how authorized applications respond to varied traffic patterns and helps identify weaknesses in traffic-handling logic.

## What it does

The simulator creates simulated user sessions by:

- **Page View Simulation**: Generates page load requests against the configured detail URL
- **Click Event Tracking**: Simulates interaction events with the configured click endpoint
- **Generated Test IP Values**: Sends randomized public IPv4-style values as endpoint parameters for validation testing
- **User-Agent Rotation**: Cycles through browser User-Agent strings you provide
- **Realistic Timing**: Human-like, configurable delays between interactions
- **Session Management**: Maintains proper HTTP session state, with retries for transient errors

## Quick Start

1. **Install dependencies:**

   ```bash
   uv sync --locked
   ```

2. **Create your configuration from the templates.** Everything under `config/` is Git-ignored except the generic tooling and the `*.example.*` templates, so your real targets never get committed:

   ```bash
   cp config/config.example.json config/config.json
   cp config/rotation_agents.example.txt config/rotation_agents.txt
   ```

   Then edit `config/config.json` with a target you are authorized to test:

   ```json
   {
     "detail_url": "https://example.com/article?id=1",
     "click_url": "https://example.com/click",
     "data_id": "1",
     "run_count": 20,
     "min_delay": 1,
     "max_delay": 300
   }
   ```

   `config/update_config.py` can build this file for you from a page URL (see
   [Generating a config from a page](#generating-a-config-from-a-page)).

3. **Add User-Agent strings:**
   Put real browser User-Agent strings in `config/rotation_agents.txt`, one per line
   (`rotation_agents.example.txt` has a starting set).

4. **Run the simulation:**

   ```bash
   uv run python main.py
   ```

5. **Monitor and control:**
   - Press `Ctrl+C` to stop gracefully at any time
   - The tool completes the current simulation and shows final statistics
   - All activity is logged with timestamps

## Configuration Options

The loader requires `data_id`; it sends this value as the endpoint's `id` parameter.
(If you have an older config that used `user_id`, rename it to `data_id`.)

| Setting            | Description                                    | Default               |
| ------------------ | ---------------------------------------------- | --------------------- |
| `detail_url`       | Target page URL for view simulation (required) | -                     |
| `click_url`        | Click tracking endpoint URL (required)         | -                     |
| `data_id`          | Id value sent as the endpoint's `id` (required)| -                     |
| `run_count`        | Number of traffic simulations to execute       | 20                    |
| `parallel_workers` | Number of parallel workers                     | 1                     |
| `agents_file`      | File containing User-Agent strings             | "rotation_agents.txt" |
| `min_delay`        | Minimum delay between requests (seconds)       | 1                     |
| `max_delay`        | Maximum delay between requests (seconds)       | 300                   |

## Generating a config from a page

If the target page exposes its session id in an inline script, `update_config.py`
can read it and write `config/config.json` for you. The site, the id pattern and
the click path are all options — nothing is hard-coded:

```bash
uv run python config/update_config.py --url "https://example.com/article?id=1"
# override the id pattern or click path for a different site:
uv run python config/update_config.py --url "https://example.com/article?id=1" \
  --id-pattern 'data-session="(\d+)"' --click-path /track/click
```

## Multi-target mode

If `config/master.json` exists, `main.py` runs several targets concurrently from
`config/targets.json`, each with its own endpoints. Copy the templates:

```bash
cp config/master.example.json config/master.json
cp config/targets.example.json config/targets.json
```

`config/targets.json` is a list of targets you are authorized to test:

```json
[
  {
    "name": "example-article-1",
    "detail_url": "https://example.com/article?id=1",
    "click_url": "https://example.com/click",
    "data_id": "1",
    "done": false
  },
  {
    "name": "example-article-2",
    "detail_url": "https://example.com/article?id=2",
    "click_url": "https://example.com/click",
    "data_id": "2",
    "done": true
  }
]
```

- `name`: label used in logs (optional; the detail URL is used if omitted)
- `detail_url`, `click_url`, `data_id`: same meaning as the single-target config
- `done`: set to `true` to skip this target

`config/master.json` controls the run:

```json
{
  "clicks_per_target": 1000,
  "parallel_workers": 4,
  "max_concurrent_targets": 2,
  "targets_file": "targets.json"
}
```

- `clicks_per_target`: visits per target
- `parallel_workers`: workers per target
- `max_concurrent_targets`: how many targets run at once (keep low to avoid overload)

Run it the same way; only targets with `"done": false` execute:

```bash
uv run python main.py
```

Without `config/master.json`, `main.py` falls back to the single `config/config.json`.

## Features

- **Generated IP Test Values**: Globally routable unicast IPv4-style test values
- **Robust Retry Logic**: Automatic retry handling for transient network errors
- **Authentic Headers**: Proper referrer, accept, and user-agent headers
- **Comprehensive Error Handling**: Graceful handling of network and application errors
- **Detailed Logging**: Complete activity logging with configurable levels
- **Cache Prevention**: Timestamp-based cache busting for accurate testing
- **Type Safety**: Python type hints throughout
- **Graceful Shutdown**: Safe interruption with statistics and proper cleanup

## File Structure

```
web_traffic_simulator/
├── main.py                          # Entry point (single- and multi-target)
├── src/
│   ├── __init__.py
│   └── web_traffic_simulator.py     # Simulation library
├── config/                          # Your real targets live here (gitignored)
│   ├── update_config.py             # Build a config.json from a page URL (tracked)
│   ├── config.example.json          # Single-target template (tracked)
│   ├── targets.example.json         # Multi-target template (tracked)
│   ├── master.example.json          # Multi-target run settings template (tracked)
│   └── rotation_agents.example.txt  # Starter User-Agent list (tracked)
├── pyproject.toml                   # Python version and dependencies
├── uv.lock                          # Locked dependency versions
├── .gitignore
├── LICENSE
└── README.md
```

## How it works

1. **Campaign Initialization**: Sets up signal handlers and loads configuration
2. **Page View Registration**: Loads the target page to establish a valid session
3. **Click Event Simulation**: Sends interaction events with:
   - Randomized globally routable unicast IPv4-style test value for endpoint validation
   - A browser User-Agent string from your configured list
   - Unique timestamp parameters to prevent caching
   - Proper HTTP referrer headers
4. **Statistics Tracking**: Monitors success rates and performance metrics
5. **Graceful Completion**: Shows detailed campaign statistics on completion or interruption

### Campaign Statistics

Upon completion or interruption, the simulator displays statistics, for example:

```
==================================================
SIMULATION CAMPAIGN COMPLETED
==================================================
Total attempts: 45
Successful visits: 43
Failed visits: 2
Success rate: 95.6%
Campaign duration: 342.1 seconds
==================================================
```

## Safety & Compliance Features

- **Rate Limiting**: Configurable delays prevent overwhelming target servers
- **Public-Routable Test Values**: Excludes private, non-global, and multicast ranges from generated IP-style parameters
- **Graceful Shutdown**: Safe interruption with Ctrl+C, completes current simulation before stopping
- **Campaign Statistics**: Detailed success/failure tracking and performance metrics
- **Timeout Protection**: Request timeouts prevent hanging connections
- **Error Recovery**: Robust error handling maintains stability
- **Signal Handling**: Proper SIGINT and SIGTERM handling for clean exits

## Legitimate Use Cases

- **Authorized Security Testing**: Reproducing and validating traffic-counting weaknesses on approved systems
- **Analytics Validation**: Testing tracking implementations and data collection in owned environments
- **Development**: Testing user interaction flows in controlled environments
- **Research**: Approved academic research on web traffic patterns
- **Quality Assurance**: Automated testing of web application functionality with permission

## Requirements

- Python 3.14 or higher (the project selects 3.14), plus uv
- `requests` library (installed from `pyproject.toml` by `uv sync --locked`)
- Internet connection
- Valid target application URLs you are authorized to test

---

## Legal Notice & Responsible Use

**IMPORTANT**: This tool is for legitimate testing and development only. Users must:

- Only test applications they own or have explicit permission to test
- Comply with all applicable terms of service and legal requirements
- Respect rate limits and server capacity
- Use responsibly and ethically

**Prohibited uses**:

- Unauthorized traffic generation
- Circumventing security measures
- Bypassing access controls, rate limits, or usage restrictions
- Manipulating analytics, rankings, engagement, or visitor metrics
- Violating terms of service
- Any illegal or malicious activities

The developer assumes no responsibility for misuse of this tool. Users are solely responsible for ensuring their use complies with all applicable laws and regulations.

## Development setup

Use the locked environment from Quick Start for development too. `pyproject.toml` and
`uv.lock` are the dependency sources of truth; run project commands through `uv run`.

Check the lock without changing the environment or contacting target applications:

```bash
uv sync --locked --dry-run --offline --no-python-downloads
```
