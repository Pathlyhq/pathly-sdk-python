"""The SDK against a server simulated from the API contract.

Every operation of the contract must be called once by this module, so a
route added to the SDK without its contract, or the other way round, breaks
the build.
"""

from __future__ import annotations

from typing import Iterator

import pytest

from mock_server import MockServer, operation_ids, start_mock_server, validate
from pathly import APIError, Client, ScenarioInput, SlaTargetInput, WebhookInput
from pathly.models import MaintenanceWindowInput

SCENARIO = "11111111-1111-4111-8111-111111111111"
RUN = "22222222-2222-4222-8222-222222222222"
INCIDENT = "33333333-3333-4333-8333-333333333333"
SPACE = "44444444-4444-4444-8444-444444444444"
PAGE = "55555555-5555-4555-8555-555555555555"
WEBHOOK = "66666666-6666-4666-8666-666666666666"
WINDOW = "77777777-7777-4777-8777-777777777777"
TARGET = "88888888-8888-4888-8888-888888888888"


@pytest.fixture(scope="module")
def server() -> Iterator[MockServer]:
    srv = start_mock_server()
    yield srv
    srv.close()
    assert srv.violations == []
    called = {c.operation_id for c in srv.calls}
    assert [op for op in operation_ids() if op not in called] == []


@pytest.fixture()
def client(server: MockServer) -> Client:
    return Client(token="test-token", base_url=server.url, sleep=lambda _s: None)


def test_scenarios_and_space_filing(server: MockServer, client: Client) -> None:
    server.on("post_v1_scenarios", lambda c: (201, {"id": SCENARIO, **c.body}))
    created = client.create_scenario(
        ScenarioInput(
            name="Checkout",
            type="http",
            url="https://shop.example.com/",
            intervalSec=300,
            spaceId=SPACE,
        )
    )
    assert created.spaceId == SPACE
    assert server.last().headers["idempotency-key"]

    server.on("get_v1_scenarios__id_", lambda c: {"id": SCENARIO, "name": "Checkout"})
    assert client.get_scenario(SCENARIO).spaceId is None

    server.on("patch_v1_scenarios__id_", lambda c: {"id": SCENARIO, "name": "Checkout", **c.body})
    assert client.update_scenario(SCENARIO, {"spaceId": None}).spaceId is None
    assert server.last().body == {"spaceId": None}

    server.on(
        "get_v1_scenarios",
        lambda c: {
            "items": [{"id": SCENARIO, "name": "Checkout", "spaceId": c.query.get("space_id")}]
        },
    )
    assert client.list_scenarios(space_id=SPACE)[0].spaceId == SPACE
    assert server.last().query == {"limit": "200", "space_id": SPACE}
    client.list_scenarios()
    assert server.last().query == {"limit": "200"}

    client.mute_scenario(SCENARIO, "2099-01-01T00:00:00Z")
    assert server.last().body == {"mutedUntil": "2099-01-01T00:00:00Z"}

    server.on("post_v1_scenarios__id__baseline", lambda c: {"ok": True, "baselineRunId": RUN})
    assert client.set_scenario_baseline(SCENARIO)["baselineRunId"] == RUN

    client.delete_scenario(SCENARIO)
    assert server.last().operation_id == "delete_v1_scenarios__id_"


def test_runs(server: MockServer, client: Client) -> None:
    server.on("post_v1_scenarios__id__run", lambda c: {"ok": True, "queued": True, "jobId": "j"})
    assert client.run_scenario(SCENARIO)["queued"] is True

    def runs(call):  # type: ignore[no-untyped-def]
        if call.query.get("cursor"):
            return {"items": [{"id": RUN, "monitor_id": SCENARIO, "status": "ok"}]}
        return {
            "items": [{"id": RUN, "monitor_id": SCENARIO, "status": "fail", "extra": 1}],
            "nextCursor": "next",
        }

    server.on("get_v1_runs", runs)
    out = client.list_runs(scenario_id=SCENARIO)
    assert [r.status for r in out] == ["fail", "ok"]
    assert out[0].raw["extra"] == 1
    assert server.last().query == {"limit": "200", "scenarioId": SCENARIO, "cursor": "next"}
    client.list_runs()
    assert "scenarioId" not in server.last().query

    server.on(
        "get_v1_runs__id_",
        lambda c: {"id": RUN, "status": "fail", "screenshotUrl": "https://api.example/s"},
    )
    assert client.get_run(RUN).screenshotUrl == "https://api.example/s"


def test_incidents_and_members(server: MockServer, client: Client) -> None:
    server.on(
        "get_v1_incidents",
        lambda c: {"items": [{"id": INCIDENT, "monitor_id": SCENARIO, "status": "open"}]},
    )
    assert client.list_incidents()[0].status == "open"

    server.on("patch_v1_incidents__id_", lambda c: {"item": {"id": INCIDENT, **c.body}})
    closed = client.update_incident(
        INCIDENT, status="resolved", postmortem="CDN purge", public_postmortem=True
    )
    assert closed.status == "resolved"
    assert server.last().body == {
        "status": "resolved",
        "postmortem": "CDN purge",
        "publicPostmortem": True,
    }

    server.on(
        "get_v1_members",
        lambda c: {"items": [{"id": "u1", "email": "ops@example.com", "role": "owner"}]},
    )
    assert client.list_members()[0].role == "owner"
    server.on("get_v1_members", lambda c: {})
    assert client.list_members() == []


def test_spaces(server: MockServer, client: Client) -> None:
    server.on("post_v1_spaces", lambda c: (201, {"id": SPACE, **c.body}))
    assert client.create_space("Client A", kind="client").kind == "client"
    assert server.last().body == {"name": "Client A", "kind": "client"}
    client.create_space("Client B")
    assert server.last().body == {"name": "Client B"}

    server.on("get_v1_spaces__id_", lambda c: {"id": SPACE, "scenarioIds": [SCENARIO]})
    assert client.get_space(SPACE).scenarioIds == [SCENARIO]

    server.on("patch_v1_spaces__id_", lambda c: {"id": SPACE, **c.body})
    assert client.update_space(SPACE, name="Client C").name == "Client C"
    assert server.last().body == {"name": "Client C"}

    server.on("get_v1_spaces", lambda c: {"items": [{"id": SPACE, "sites": 1}], "maxSpaces": 5})
    assert client.list_spaces()[0].sites == 1

    server.on("delete_v1_spaces__id_", lambda c: {"ok": True, "archived": SPACE})
    client.archive_space(SPACE)
    assert server.last().operation_id == "delete_v1_spaces__id_"


def test_status_pages(server: MockServer, client: Client) -> None:
    page = {"id": PAGE, "kind": "space", "spaceId": SPACE, "slug": "acme/a", "public": False}
    server.on("post_v1_status_pages", lambda c: (201, {**page, **c.body}))
    assert client.create_status_page(space_id=SPACE, idempotency_key="idem-1").kind == "space"
    assert server.last().headers["idempotency-key"] == "idem-1"
    client.create_status_page(slug="acme", public=True)
    assert server.last().body == {"slug": "acme", "public": True}

    server.on("get_v1_status_pages__id_", lambda c: page)
    assert client.get_status_page(PAGE).slug == "acme/a"

    server.on("patch_v1_status_pages__id_", lambda c: {**page, **c.body})
    assert client.update_status_page(PAGE, public=True).public is True

    server.on("get_v1_status_pages", lambda c: {"items": [page]})
    assert len(client.list_status_pages()) == 1


def test_settings_account_sla(server: MockServer, client: Client) -> None:
    server.on("get_v1_settings", lambda c: {"settings": {"timezone": "Europe/Paris"}})
    assert client.get_settings()["timezone"] == "Europe/Paris"

    server.on("patch_v1_settings", lambda c: {"settings": c.body})
    out = client.update_settings({"alertEmails": ["ops@example.com"], "sslWarnDays": [30, 7]})
    assert out["sslWarnDays"] == [30, 7]

    server.on(
        "get_v1_account",
        lambda c: {
            "organization": {"id": "o", "name": "Acme"},
            "space": None,
            "plan": {"id": "solo", "name": "Solo"},
            "quotas": {"flow": {"used": 1, "limit": 3, "remaining": 2}},
        },
    )
    assert client.get_account()["quotas"]["flow"]["remaining"] == 2

    server.on(
        "get_v1_sla",
        lambda c: {"items": [{"id": TARGET, "objectivePct": 99.9, "status": {"state": "ok"}}]},
    )
    assert client.get_sla()[0].status == {"state": "ok"}
    server.on("get_v1_sla", lambda c: {"items": [{"id": TARGET}]})
    assert client.get_sla()[0].status == {}


def test_previous_surface(server: MockServer, client: Client) -> None:
    server.on("post_v1_webhooks", lambda c: (201, {"id": WEBHOOK, "secret": "s"}))
    client.create_webhook(WebhookInput(url="https://hooks.example.com/p", events=["run.failed"]))
    server.on("get_v1_webhooks__id_", lambda c: {"id": WEBHOOK})
    client.get_webhook(WEBHOOK)
    server.on("get_v1_webhooks", lambda c: {"items": [{"id": WEBHOOK}]})
    assert len(client.list_webhooks()) == 1
    client.delete_webhook(WEBHOOK)

    server.on("post_v1_maintenance_windows", lambda c: (201, {"id": WINDOW}))
    client.create_maintenance_window(
        MaintenanceWindowInput(
            monitorId=SCENARIO, startsAt="2099-01-01T00:00:00Z", endsAt="2099-01-01T01:00:00Z"
        )
    )
    server.on("get_v1_maintenance_windows__id_", lambda c: {"id": WINDOW})
    client.get_maintenance_window(WINDOW)
    server.on("get_v1_maintenance_windows", lambda c: {"items": []})
    assert client.list_maintenance_windows() == []
    client.delete_maintenance_window(WINDOW)

    server.on("put_v1_sla_targets", lambda c: {"id": TARGET})
    client.upsert_sla_target(SlaTargetInput(objectivePct=99.9, windowDays=30, monitorId=SCENARIO))
    server.on("get_v1_sla_targets__id_", lambda c: {"id": TARGET})
    client.get_sla_target(TARGET)
    server.on("get_v1_sla_targets", lambda c: {"items": []})
    client.list_sla_targets()
    client.delete_sla_target(TARGET)

    server.on("get_v1_usage", lambda c: {"planId": "solo"})
    client.ping()


def test_server_rejects_what_the_contract_does_not_describe(
    server: MockServer, client: Client
) -> None:
    before = len(server.violations)
    for method, path, body in (
        ("PATCH", f"/v1/spaces/{SPACE}", {"colour": "red"}),
        ("GET", "/v1/nowhere", None),
        ("GET", "/v1/runs/not-a-uuid", None),
        ("GET", "/v1/runs?verbose=1", None),
    ):
        with pytest.raises(APIError):
            client.request(method, path, body=body)
    assert len(server.violations) - before == 4
    del server.violations[before:]


def test_validator_types() -> None:
    schema = {
        "type": "object",
        "required": ["a"],
        "additionalProperties": False,
        "properties": {
            "a": {"type": "integer"},
            "b": {"type": "array", "items": {"type": "string", "format": "email"}},
            "c": {"type": "string", "enum": ["x"]},
            "d": {"type": "boolean"},
            "e": {"type": "number"},
            "f": {"type": "string", "format": "date-time"},
        },
    }
    ok = {"a": 1, "b": ["a@b.c"], "c": "x", "d": True, "e": 1.5, "f": "2099-01-01T00:00:00Z"}
    assert validate(ok, schema) == []
    bad = {"b": ["nope"], "c": "y", "d": 1, "e": "1", "f": "x", "z": 1}
    assert len(validate(bad, schema)) == 7
    assert validate(None, {"type": "string"}) == ["body: null not allowed"]
