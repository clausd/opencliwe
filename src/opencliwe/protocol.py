"""OpenClaw gateway protocol v3: JSON frame builders."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from .device import DeviceIdentity
from .types import Config

PROTOCOL_VERSION = 3
CLIENT_ID = "cli"
CLIENT_MODE = "cli"

SCOPES = ["operator.admin", "operator.approvals", "operator.pairing"]


def _client_version() -> str:
    """Read version from package metadata (avoids hardcoded drift)."""
    from . import __version__
    return __version__


def make_req(method: str, params: dict[str, Any] | None = None) -> tuple[str, str]:
    """Build a request frame. Returns (request_id, json_string)."""
    req_id = uuid.uuid4().hex[:8]
    msg: dict[str, Any] = {"type": "req", "id": req_id, "method": method}
    if params:
        msg["params"] = params
    return req_id, json.dumps(msg)


def make_connect_params(
    config: Config, device: DeviceIdentity, nonce: str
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
            "version": _client_version(),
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
