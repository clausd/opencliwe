from __future__ import annotations

import json
import time
import uuid
from typing import Any

from .device import DeviceIdentity
from .types import Config

PROTOCOL_VERSION = 3
CLIENT_ID = "cli"
CLIENT_VERSION = "0.1.0"
CLIENT_MODE = "cli"

SCOPES = ["operator.admin", "operator.approvals", "operator.pairing"]


def make_req(method: str, params: dict[str, Any] | None = None) -> tuple[str, str]:
    """Build a request frame. Returns (request_id, json_string)."""
    req_id = uuid.uuid4().hex[:8]
    msg = {"type": "req", "id": req_id, "method": method}
    if params:
        msg["params"] = params
    return req_id, json.dumps(msg)


def make_connect_params(
    config: Config, device: DeviceIdentity, nonce: str, ts: int
) -> dict[str, Any]:
    """Build the connect method params with Ed25519 device signing."""
    signed_at_ms = int(time.time() * 1000)

    device_field = device.build_connect_device(
        client_id=CLIENT_ID,
        client_mode=CLIENT_MODE,
        role="operator",
        scopes=SCOPES,
        signed_at_ms=signed_at_ms,
        token=config.token or None,
        nonce=nonce,
    )

    params: dict[str, Any] = {
        "minProtocol": PROTOCOL_VERSION,
        "maxProtocol": PROTOCOL_VERSION,
        "client": {
            "id": CLIENT_ID,
            "version": CLIENT_VERSION,
            "platform": "python",
            "mode": CLIENT_MODE,
        },
        "role": "operator",
        "scopes": SCOPES,
        "device": device_field,
        "caps": [],
    }

    if config.token:
        params["auth"] = {"token": config.token}

    return params


def parse_frame(raw: str) -> dict[str, Any]:
    """Parse a raw JSON frame from the gateway."""
    return json.loads(raw)
