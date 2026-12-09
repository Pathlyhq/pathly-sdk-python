# Changelog

## 0.2.0 — 2026-12-09

### Added

- Runs: `run_scenario`, `list_runs(scenario_id=)`, `get_run` (verdict and signed screenshot link of the failed step).
- Incidents: `list_incidents`, `update_incident` (resolve, reopen, write and publish the postmortem).
- Spaces: `create_space`, `get_space`, `update_space`, `archive_space`, `list_spaces`.
- Status pages: `create_status_page`, `get_status_page`, `update_status_page`, `list_status_pages`.
- Settings (`get_settings`, `update_settings`), account (`get_account`), members (`list_members`), measured SLA (`get_sla`), `set_scenario_baseline`.
- `spaceId` on `Scenario` and `ScenarioInput`, and `list_scenarios(space_id=)` (pathly#256).
- Contract tests: the SDK runs against a server simulated from the API OpenAPI contract.

### Fixed

- `list_webhooks`, `list_maintenance_windows` and `list_sla_targets` no longer send `limit` and `cursor`, which these routes do not take.

### Changed

- Package author is now Pathly.

## 0.1.1 — 2026-09-26

- `ScenarioInput.httpChain` for Chain hops (`httpChain` on `/v1/scenarios`).

## 0.1.0 — 2026-09-23

- Initial release: scenarios, maintenance windows, webhooks, SLA targets.
- Stdlib HTTP client with idempotent creates, Retry-After, pagination.
