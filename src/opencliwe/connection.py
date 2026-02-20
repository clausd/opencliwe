"""WebSocket connection to an OpenClaw gateway with RPC dispatch."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable

from websockets.asyncio.client import connect as ws_connect

from .device import DeviceIdentity
from .protocol import make_connect_params, make_req
from .types import Config

log = logging.getLogger(__name__)


class GatewayConnection:
    """WebSocket connection to an OpenClaw gateway."""

    def __init__(self, config: Config, device: DeviceIdentity | None = None):
        self.config = config
        self.device = device or DeviceIdentity.load_or_create()
        self.ws = None
        self._pending: dict[str, asyncio.Future] = {}
        self._event_handlers: list[Callable] = []
        self._recv_task: asyncio.Task | None = None
        self._tick_task: asyncio.Task | None = None
        self._tick_interval: float = 15.0

    async def connect(self) -> dict[str, Any]:
        """Full handshake: WS open → challenge → connect → hello-ok."""
        self.ws = await ws_connect(self.config.ws_url)

        # 1. Receive challenge
        raw = await asyncio.wait_for(self.ws.recv(), timeout=10)
        challenge = json.loads(raw)
        log.debug("Challenge: %s", challenge)
        if challenge.get("type") != "event" or challenge.get("event") != "connect.challenge":
            raise RuntimeError(f"Expected connect.challenge, got: {challenge}")

        nonce = challenge["payload"]["nonce"]

        # 2. Send connect with Ed25519 device signing
        params = make_connect_params(self.config, self.device, nonce)
        req_id, frame = make_req("connect", params)
        await self.ws.send(frame)

        # 3. Receive hello-ok
        raw = await asyncio.wait_for(self.ws.recv(), timeout=10)
        resp = json.loads(raw)
        log.debug("Connect response: %s", resp)
        if not resp.get("ok"):
            raise RuntimeError(f"Connection rejected: {resp.get('error', resp)}")

        payload = resp.get("payload", {})
        self._tick_interval = payload.get("policy", {}).get("tickIntervalMs", 15000) / 1000

        # 4. Start background loops
        self._recv_task = asyncio.create_task(self._recv_loop())
        self._tick_task = asyncio.create_task(self._tick_loop())

        return payload

    async def call(self, method: str, params: dict[str, Any] | None = None,
                   timeout: float = 60.0) -> dict[str, Any]:
        """Send an RPC request and await its response."""
        req_id, frame = make_req(method, params)
        fut = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut
        await self.ws.send(frame)
        log.debug("→ %s %s", method, req_id)
        try:
            resp = await asyncio.wait_for(fut, timeout)
        finally:
            self._pending.pop(req_id, None)
        if not resp.get("ok"):
            raise RuntimeError(f"RPC {method} failed: {resp.get('error', resp)}")
        return resp.get("payload", resp)

    def on_event(self, handler: Callable) -> None:
        """Register an event handler. Called with (event_dict)."""
        self._event_handlers.append(handler)

    async def _recv_loop(self) -> None:
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                mtype = msg.get("type")
                if mtype == "res":
                    fut = self._pending.get(msg.get("id"))
                    if fut and not fut.done():
                        fut.set_result(msg)
                elif mtype == "event":
                    for handler in self._event_handlers:
                        try:
                            result = handler(msg)
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception:
                            log.exception("Event handler error")
                elif mtype == "ping":
                    await self.ws.send(json.dumps({"type": "pong"}))
                else:
                    log.debug("Unknown frame type: %s", mtype)
        except asyncio.CancelledError:
            pass
        except Exception:
            log.exception("recv loop died")

    async def _tick_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(self._tick_interval)
                if self.ws:
                    await self.ws.send(json.dumps({"type": "ping"}))
        except asyncio.CancelledError:
            pass

    async def close(self) -> None:
        """Shut down background tasks and close the WebSocket."""
        if self._recv_task:
            self._recv_task.cancel()
        if self._tick_task:
            self._tick_task.cancel()
        if self.ws:
            await self.ws.close()
