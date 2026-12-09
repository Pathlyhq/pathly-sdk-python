"""HTTP server simulated from the OpenAPI contract of the Pathly API.

``tests/fixtures/openapi.json`` holds the operations this SDK calls, taken
from the contract the API publishes (``/public/openapi.json``). The server
refuses any call the contract does not describe: unknown route or method,
undeclared query parameter, malformed path id, body field that is missing,
unknown, of the wrong type or outside its enum. A client that drifts from the
API therefore fails here instead of in production.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, unquote, urlsplit

CONTRACT = json.loads(
    (Path(__file__).parent / "fixtures" / "openapi.json").read_text(encoding="utf-8")
)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def operation_ids() -> list[str]:
    return [op["operationId"] for item in CONTRACT["paths"].values() for op in item.values()]


def _check_format(value: str, fmt: str | None, at: str) -> list[str]:
    if fmt == "uuid" and not UUID.match(value):
        return [f"{at}: not a uuid"]
    if fmt == "email" and not re.match(r"^[^@\s]+@[^@\s]+$", value):
        return [f"{at}: not an email"]
    if fmt == "date-time":
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return [f"{at}: not a date-time"]
    if fmt == "uri" and not re.match(r"^https?://", value):
        return [f"{at}: not a uri"]
    return []


def validate(value: Any, schema: dict[str, Any], at: str = "body") -> list[str]:
    """Errors of ``value`` against ``schema``, empty when it conforms."""
    if value is None:
        return [] if schema.get("nullable") else [f"{at}: null not allowed"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{at}: {value!r} not in enum"]
    kind = schema.get("type")
    if kind == "string":
        if not isinstance(value, str):
            return [f"{at}: string expected"]
        return _check_format(value, schema.get("format"), at)
    if kind == "integer":
        ok = isinstance(value, int) and not isinstance(value, bool)
        return [] if ok else [f"{at}: integer expected"]
    if kind == "number":
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        return [] if ok else [f"{at}: number expected"]
    if kind == "boolean":
        return [] if isinstance(value, bool) else [f"{at}: boolean expected"]
    if kind == "array":
        if not isinstance(value, list):
            return [f"{at}: array expected"]
        items = schema.get("items") or {}
        return [e for i, v in enumerate(value) for e in validate(v, items, f"{at}.{i}")]
    if kind == "object":
        if not isinstance(value, dict):
            return [f"{at}: object expected"]
        props = schema.get("properties") or {}
        errors = [f"{at}.{k}: required" for k in schema.get("required", []) if k not in value]
        for k, v in value.items():
            if k in props:
                errors.extend(validate(v, props[k], f"{at}.{k}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{at}.{k}: not in the contract")
        return errors
    return []


ROUTES = [
    (
        method.upper(),
        re.compile("^" + re.sub(r"\{[^}]+\}", "([^/]+)", template) + "$"),
        op,
    )
    for template, item in CONTRACT["paths"].items()
    for method, op in item.items()
]


@dataclass
class Call:
    operation_id: str
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: Any


Reply = tuple[int, Any]
Handler = Callable[[Call], Any]


@dataclass
class MockServer:
    url: str = ""
    calls: list[Call] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)
    handlers: dict[str, Handler] = field(default_factory=dict)
    _server: ThreadingHTTPServer | None = None

    def on(self, operation_id: str, handler: Handler) -> None:
        """``handler(call)`` returns the body, or ``(status, body)``."""
        if operation_id not in operation_ids():
            raise KeyError(f"{operation_id} is not in the contract")
        self.handlers[operation_id] = handler

    def last(self) -> Call:
        return self.calls[-1]

    def close(self) -> None:
        assert self._server is not None
        self._server.shutdown()
        self._server.server_close()


def _success(op: dict[str, Any]) -> int:
    return int(next((c for c in op["responses"] if c.startswith("2")), "200"))


def start_mock_server() -> MockServer:
    state = MockServer()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: Any) -> None:
            return None

        def _send(self, status: int, body: Any) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _handle(self) -> None:
            url = urlsplit(self.path)
            method = self.command
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""

            def reject(message: str) -> None:
                state.violations.append(f"{method} {url.path}: {message}")
                self._send(400, {"error": message})

            route = next(
                ((m, rx, op) for m, rx, op in ROUTES if m == method and rx.match(url.path)),
                None,
            )
            if route is None:
                reject("operation not in the contract")
                return
            _, rx, op = route
            if self.headers.get("Authorization") != "Bearer test-token":
                self._send(401, {"error": "unauthorized"})
                return

            params = op.get("parameters") or []
            errors: list[str] = []
            values = rx.match(url.path).groups()  # type: ignore[union-attr]
            for p, v in zip([p for p in params if p["in"] == "path"], values):
                errors.extend(validate(unquote(v), p.get("schema") or {}, f"path.{p['name']}"))

            query = dict(parse_qsl(url.query, keep_blank_values=True))
            for k, v in query.items():
                declared = next(
                    (p for p in params if p["in"] == "query" and p["name"] == k), None
                )
                if declared is None:
                    errors.append(f"query.{k}: not in the contract")
                    continue
                schema = declared.get("schema") or {}
                value: Any = int(v) if schema.get("type") == "integer" and v.isdigit() else v
                errors.extend(validate(value, schema, f"query.{k}"))
            if self.headers.get("Idempotency-Key") is not None and not any(
                p["in"] == "header" and p["name"] == "Idempotency-Key" for p in params
            ):
                errors.append("header Idempotency-Key: not in the contract")

            body: Any = None
            if raw:
                try:
                    body = json.loads(raw)
                except ValueError:
                    errors.append("body: not JSON")
            schema = (op.get("requestBody") or {}).get("content", {}).get(
                "application/json", {}
            ).get("schema")
            if schema is not None and not raw:
                errors.append("body: required")
            if schema is None and raw:
                errors.append("body: the operation takes none")
            if schema is not None and raw:
                errors.extend(validate(body, schema))
            if errors:
                reject("; ".join(errors))
                return

            call = Call(
                operation_id=op["operationId"],
                method=method,
                path=url.path,
                query=query,
                headers={k.lower(): v for k, v in self.headers.items()},
                body=body,
            )
            state.calls.append(call)
            handler = state.handlers.get(op["operationId"])
            out = handler(call) if handler else {}
            if isinstance(out, tuple):
                self._send(out[0], out[1])
            else:
                self._send(_success(op), out)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state._server = server
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    return state
