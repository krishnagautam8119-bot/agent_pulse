"""Dependency-free telemetry transport for AgentPulse."""
import json
import os
from datetime import datetime, timezone
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A telemetry endpoint must never forward a bearer token to another URL.
        return None
from uuid import uuid4


class Client:
    def __init__(self, base_url="http://127.0.0.1:8000", timeout=5, token=None):
        self.token = token or os.getenv("AGENTPULSE_ACCESS_TOKEN")
        dest = urlsplit(base_url)
        if (not dest.hostname or dest.username is not None or dest.query or dest.fragment
                or dest.scheme not in ("https", "http")):
            raise ValueError("Use the server origin without credentials or query parameters.")
        if self.token and dest.scheme != "https" and dest.hostname not in ("127.0.0.1", "::1", "localhost"):
            raise ValueError("Authenticated telemetry requires HTTPS outside loopback.")
        self.endpoint = base_url.rstrip("/") + "/api/telemetry"
        self.timeout = timeout

    @staticmethod
    def event(*, trace_id, span_id, workflow_id, agent_id, event_type, status, **fields):
        return {
            "event_id": uuid4().hex,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "trace_id": trace_id,
            "span_id": span_id,
            "workflow_id": workflow_id,
            "agent_id": agent_id,
            "event_type": event_type,
            "status": status,
            **fields,
        }

    def send(self, event):
        """Resend the same event object after transport errors to keep its event ID."""
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        request = Request(self.endpoint, json.dumps(event).encode(), headers)
        with build_opener(_NoRedirect).open(request, timeout=self.timeout) as response:
            return json.load(response)["accepted"]
