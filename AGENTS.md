# Repository guidance

- Python 3.14 is managed with uv. Use `uv sync --locked` and run Python commands with `uv run`.
- Preserve existing CLI, scraper, configuration, and output behavior unless the task explicitly changes it.
- Keep credentials, local configuration, caches, generated data, and virtual environments out of Git.
- Verification must not contact real targets unless the user explicitly requests and authorizes it.
- Ask before every commit. Ask separately before any push or PR.

## Keep the tool target-agnostic

- No site, endpoint path, id or query parameter belongs in the code, the docs or the examples.
  Targets are configuration the user supplies for systems they are authorized to test.
- Everything under `config/` is ignored except `update_config.py` and the `*.example.*`
  templates. Never track a real target list, config, or user-agent file.
- Keep the authorized-use framing in `README.md` intact: this is a permission-based testing
  tool, and the prohibited-use list is part of the project, not boilerplate.
- Keep the configurable delays, `max_concurrent_targets`, timeouts and graceful shutdown.
  They are the safety features that stop it overwhelming a server.

## Multi-target mode

- `config/master.json` enables multi-target mode with `clicks_per_target`, `parallel_workers`, `max_concurrent_targets`, `min_delay`, `max_delay`, `agents_file`, `targets_file`.
- `config/targets.json` lists targets with `name` (optional label), `detail_url`, `click_url`, `data_id` and `done`. Each target carries its own endpoints.
- `main.py` runs only targets with `"done": false` concurrently up to `max_concurrent_targets`.
- `config/update_config.py --url <page>` writes a single `config/config.json` from a page, with `--id-pattern`, `--click-path`/`--click-url` and `--config` as options.
- Without `master.json`, `main.py` falls back to single `config.json` behavior.
