"""Interactive and headless chat sessions with an OpenClaw agent."""

from __future__ import annotations

import asyncio
import logging
import sys
import uuid
from typing import Any

from .commands import CommandRegistry
from .connection import GatewayConnection
from .types import Config

log = logging.getLogger(__name__)


class ChatSession:
    """Chat session with an OpenClaw agent."""

    def __init__(self, conn: GatewayConnection, config: Config,
                 commands: CommandRegistry):
        self.conn = conn
        self.config = config
        self.commands = commands
        self._current_run_id: str | None = None
        self._printed_streamed = False
        self._handler_registered = False
        self._response_done = asyncio.Event()
        self._final_text: str = ""

    def _ensure_event_handler(self) -> None:
        if not self._handler_registered:
            self.conn.on_event(self.handle_event)
            self._handler_registered = True

    async def send(self, text: str) -> str:
        """Send a message and return the full response."""
        self._ensure_event_handler()
        self._response_done.clear()
        self._final_text = ""
        self._printed_streamed = False

        result = await self.conn.call("chat.send", {
            "sessionKey": self.config.full_session_key,
            "message": text,
            "idempotencyKey": uuid.uuid4().hex,
        })

        self._current_run_id = result.get("runId")

        # Wait for the agent to finish (lifecycle end event)
        try:
            await asyncio.wait_for(self._response_done.wait(), timeout=120)
        except asyncio.TimeoutError:
            log.warning("Response timeout")

        self._current_run_id = None
        self._dispatch_commands(self._final_text)
        return self._final_text

    def handle_event(self, event: dict[str, Any]) -> None:
        """Process gateway events."""
        etype = event.get("event", "")
        payload = event.get("payload", {})
        session_key = payload.get("sessionKey", "")

        # Only process events for our session
        if session_key != self.config.full_session_key:
            return

        if etype == "agent":
            self._handle_agent_event(payload)
        elif etype == "chat":
            self._handle_chat_event(payload)

    def _handle_agent_event(self, payload: dict[str, Any]) -> None:
        stream = payload.get("stream", "")
        data = payload.get("data", {})

        if stream == "assistant":
            delta = data.get("delta", "")
            if delta and sys.stdout.isatty():
                if not self._printed_streamed:
                    print("claw> ", end="", flush=True)
                    self._printed_streamed = True
                print(delta, end="", flush=True)

        elif stream == "lifecycle":
            phase = data.get("phase", "")
            if phase == "end":
                # The gateway fires lifecycle:end before chat:final in some
                # cases.  A short delay lets the final message arrive first;
                # if chat:final already set _response_done this is a no-op.
                asyncio.get_running_loop().call_later(0.5, self._response_done.set)

    def _handle_chat_event(self, payload: dict[str, Any]) -> None:
        state = payload.get("state", "")
        if state == "final":
            msg = payload.get("message", {})
            content = msg.get("content", [])
            if content and isinstance(content, list):
                text_parts = [c.get("text", "") for c in content if c.get("type") == "text"]
                self._final_text = "".join(text_parts)
            self._response_done.set()
        elif state == "delta":
            msg = payload.get("message", {})
            content = msg.get("content", [])
            if content and isinstance(content, list):
                text_parts = [c.get("text", "") for c in content if c.get("type") == "text"]
                self._final_text = "".join(text_parts)

    def _dispatch_commands(self, text: str) -> None:
        if not self.commands or not text:
            return
        result = self.commands.try_dispatch(text)
        if result is not None:
            log.info("Command dispatched: %s", result)
            asyncio.create_task(self._inject_result(result))

    async def _inject_result(self, result: str) -> None:
        """Send command result back to the agent."""
        try:
            await self.conn.call("chat.send", {
                "sessionKey": self.config.full_session_key,
                "message": result,
                "idempotencyKey": uuid.uuid4().hex,
            })
        except Exception:
            log.exception("Failed to inject command result")

    async def interactive_loop(self) -> None:
        """Interactive chat REPL."""
        self._ensure_event_handler()
        agent = self.config.agent_id
        print(f"Connected to OpenClaw (agent: {agent})")
        if self.commands:
            names = [c["name"] for c in self.commands.list_commands()]
            print(f"Registered commands: {', '.join(names)}")
        print("Type /quit to exit.\n")

        while True:
            try:
                user_input = await asyncio.to_thread(input, "you> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if user_input.strip().lower() in ("/quit", "/exit", "/q"):
                break
            if not user_input.strip():
                continue
            await self.send(user_input)
            if self._printed_streamed:
                print()  # newline after streamed output
            else:
                print(f"claw> {self._final_text}")

    async def headless_loop(self) -> None:
        """Headless mode: listen for events and dispatch commands."""
        self._ensure_event_handler()
        log.info("Running headless with %d commands registered", len(self.commands))
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            pass
