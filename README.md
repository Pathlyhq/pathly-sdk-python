# Pathly Python SDK

**English** · [Français](README.fr.md) · [Español](README.es.md)


[![Powered by Pathly](https://img.shields.io/badge/Powered%20by-Pathly-0B5FFF?style=flat-square)](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python)
[![Website](https://img.shields.io/badge/Website-pathlyhq.com-111827?style=flat-square)](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python)
[![API docs](https://img.shields.io/badge/API-developers-2563eb?style=flat-square)](https://pathlyhq.com/en/developers?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python)
[![Start free](https://img.shields.io/badge/Solo-start%20free-16a34a?style=flat-square)](https://pathlyhq.com/en/login?mode=signup&utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python)
[![Checkout verified by Pathly](https://pathlyhq.com/api/v1/badge/pathlyhq.com.svg)](https://pathlyhq.com/en?src=badge&utm_source=github-readme&utm_medium=readme&utm_campaign=pathly-sdk-python)

**See also:** [AttackScout](https://attackscout.com/?utm_source=github-readme&utm_medium=readme&utm_campaign=pathly-sdk-python), a free external security audit of any website.

**To use this SDK, you need an API key. Get your free API key by signing up here: [https://pathlyhq.com/en/login?mode=signup&utm_source=github&utm_medium=readme&utm_campaign=signup_cta](https://pathlyhq.com/en/login?mode=signup&utm_source=github&utm_medium=readme&utm_campaign=signup_cta).**

> **Get started in one click.** Create a free account on [Pathly](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) ([sign up](https://pathlyhq.com/en/login?mode=signup&utm_source=github&utm_medium=readme&utm_campaign=signup_cta)), create an API key in the console, then export `PATHLY_API_TOKEN`. This project is the official bridge to [Pathly monitoring](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) — real-browser and HTTP checks for checkout, login and availability, with data hosted in the EU. Full API reference: [pathlyhq.com/en/developers](https://pathlyhq.com/en/developers?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python).

**Guides:** [Pathly with Python SDK](https://pathlyhq.com/en/developers/sdk-python?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) · [Try a Flow on your own site, no account needed](https://pathlyhq.com/en/try-flow?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python)

Official Python client for the Pathly public `/v1` API. Manage HTTP monitoring
scenarios, runs, incidents, Spaces, status pages, SLA objectives and their
measure, settings, account, members, maintenance windows and signed outbound
webhooks from scripts, CI jobs and automations.

```bash
pip install pathly
export PATHLY_API_TOKEN="sp_…"
```

```python
from pathly import Client, ScenarioInput, SlaTargetInput

client = Client()  # reads PATHLY_API_TOKEN

# One Space per client, site or application.
space = client.create_space("Acme Shop", kind="client")

scenario = client.create_scenario(
    ScenarioInput(
        name="Checkout",
        url="https://shop.example.com/cart",
        intervalSec=300,
        expectText="Your cart",
        spaceId=space.id,
    )
)

# Run it now, then read the verdict.
client.run_scenario(scenario.id)
latest = client.list_runs(scenario_id=scenario.id)[0]
print(latest.status, latest.latency_ms)

# Close an incident with a public postmortem.
for incident in client.list_incidents():
    if incident.status == "open":
        client.update_incident(
            incident.id,
            status="resolved",
            postmortem="CDN cache purged, checkout back at 14:05.",
            public_postmortem=True,
        )
        break

# Publish the status page of the Space.
page = client.create_status_page(space_id=space.id)
client.update_status_page(page.id, public=True)

# SLA objective, then its measured uptime and error budget.
client.upsert_sla_target(
    SlaTargetInput(objectivePct=99.9, windowDays=30, monitorId=scenario.id)
)
print(client.get_sla())

# Plan, quotas, settings and members.
account = client.get_account()
print(account["plan"]["name"], account["quotas"]["flow"])
client.update_settings({"alertEmails": ["ops@example.com"]})
print([m.email for m in client.list_members()])
```

## Authentication

| Variable | Purpose |
|---|---|
| `PATHLY_API_TOKEN` | Organization API key (`sp_` prefix). Required. |
| `PATHLY_API_URL` | API base. Defaults to `https://api.pathlyhq.com`. |

Never hard-code the token in source control. Prefer the environment, or a secret
store injected at runtime.

### Minimum scopes

| Method group | Scopes |
|---|---|
| Scenarios | `scenarios:read`, `scenarios:write` |
| Runs | `runs:read`, `runs:trigger` (`run_scenario`) |
| Incidents | `incidents:read`, `incidents:write` |
| Spaces, settings, account | `org:read`, `org:write` |
| Status pages | `status:read`, `status:write` |
| Members | `members:read` |
| Webhooks | `alerting:read`, `alerting:write` |
| Maintenance windows | `maintenance:read`, `maintenance:write` |
| SLA and SLA targets | `sla:read`, `sla:write` |

`Client.ping()` calls `/v1/usage` and **accepts HTTP 403**: the key is valid but
lacks `org:read`. That keeps least privilege for scenario-only keys.

## What this SDK manages

| Resource | Methods |
|---|---|
| Scenario (HTTP) | `create_scenario`, `get_scenario`, `update_scenario`, `delete_scenario`, `list_scenarios(space_id=)`, `mute_scenario`, `set_scenario_baseline` |
| Run | `run_scenario`, `list_runs(scenario_id=)`, `get_run` (signed screenshot link of a failed step) |
| Incident | `list_incidents`, `update_incident` (resolve, reopen, postmortem, publish) |
| Space | `create_space`, `get_space`, `update_space`, `archive_space`, `list_spaces` |
| Status page | `create_status_page`, `get_status_page`, `update_status_page`, `list_status_pages` |
| SLA | `get_sla` (measured), `upsert_sla_target`, `get_sla_target`, `delete_sla_target`, `list_sla_targets` |
| Settings | `get_settings`, `update_settings` |
| Account | `get_account` (organization, plan, quotas) |
| Member | `list_members` (read only) |
| Maintenance window | `create_maintenance_window`, `get_maintenance_window`, `delete_maintenance_window`, `list_maintenance_windows` |
| Webhook | `create_webhook`, `get_webhook`, `delete_webhook`, `list_webhooks` |

Scenarios carry `spaceId`: set it to file a scenario in a Space; send
`{"spaceId": None}` to `update_scenario` to take it out. `Run` and `Incident`
keep the API's snake_case names (`monitor_id`, `latency_ms`, `opened_at`) and
the whole row in `raw`.

Browser journeys are **not** managed here: their steps carry login credentials
that would end up in logs or tickets. Create them in the console.

The webhook **secret** is returned once at creation time. Store it in a vault
immediately. The API never returns the destination URL on read, only
`urlFingerprint`.

## Behavior

- Creates send an `Idempotency-Key` (auto-generated UUID unless you pass one).
- HTTP 429 and 5xx honor `Retry-After` (capped at 90 seconds, four attempts).
- HTTP 404 raises `NotFoundError` (`is_not_found(err)` helper).
- Zero third-party runtime dependencies (stdlib only).
- Tests run the client against a server simulated from the API OpenAPI contract
  (`tests/fixtures/openapi.json`): a call the contract does not describe fails CI.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
```

Coverage is required at **100%** (`--cov-fail-under=100`).

## Related packages

| Package | Role |
|---|---|
| [terraform-provider-pathly](https://github.com/Pathlyhq/terraform-provider-pathly) | Terraform / OpenTofu |
| [pathly-ansible](https://github.com/pathlyhq/pathly-ansible) | Ansible Galaxy `pathlyhq.pathly` |
| [pathly-sdk-typescript](https://github.com/pathlyhq/pathly-sdk-typescript) | `@pathlyhq/sdk` |
| [pathly-pulumi](https://github.com/pathlyhq/pathly-pulumi) | Pulumi |
| [pathly-crossplane](https://github.com/pathlyhq/pathly-crossplane) | Crossplane |
| [pathly-cdktf](https://github.com/pathlyhq/pathly-cdktf) | CDK for Terraform |

API reference: [pathlyhq.com/en/developers](https://pathlyhq.com/en/developers?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python).




## About Pathly

[Pathly](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) is synthetic monitoring for agencies and e-commerce: replay the customer journey, catch broken checkouts before your clients call, and keep evidence (screenshot, step, runbook) ready for the invoice. Product: [pathlyhq.com](https://pathlyhq.com/en?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) · Developers: [pathlyhq.com/en/developers](https://pathlyhq.com/en/developers?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python) · Status & pricing: [pathlyhq.com/en/pricing](https://pathlyhq.com/en/pricing?utm_source=github&utm_medium=readme&utm_campaign=pathly-sdk-python).

## Author

| | |
|---|---|
| **Company** | Pathly |
| **Author** | Pathly |

See [AUTHORS](AUTHORS).

## License
Apache-2.0
