from __future__ import annotations

import inspect
import re
from typing import Any, Callable


class SlashCommand:
    __slots__ = ("name", "func", "param_types")

    def __init__(self, name: str, func: Callable, param_types: dict[str, type]):
        self.name = name
        self.func = func
        self.param_types = param_types


class CommandRegistry:
    """Registry for slash commands that OpenClaw can invoke."""

    def __init__(self):
        self._commands: dict[str, SlashCommand] = {}

    def register(self, name: str, func: Callable, **param_types: type) -> None:
        self._commands[name] = SlashCommand(name, func, param_types)

    def try_dispatch(self, text: str) -> str | None:
        """Check if text contains a slash command invocation.

        Looks for patterns like:
            /commandname arg1 arg2
            /commandname: arg1, arg2

        Returns formatted result string, or None if no command matched.
        """
        for cmd_name, cmd in self._commands.items():
            pattern = rf"/{re.escape(cmd_name)}(?::?\s*)(.*?)(?:\n|$)"
            match = re.search(pattern, text)
            if match:
                raw_args = match.group(1).strip()
                try:
                    result = self._invoke(cmd, raw_args)
                    if result is None:
                        return f"[/{cmd_name} completed]"
                    return f"[/{cmd_name} result]: {result}"
                except Exception as e:
                    return f"[/{cmd_name} error]: {e}"
        return None

    def _invoke(self, cmd: SlashCommand, raw_args: str) -> Any:
        parts = [p.strip() for p in re.split(r"[,\s]+", raw_args) if p.strip()]
        kwargs = {}
        for i, (param_name, ptype) in enumerate(cmd.param_types.items()):
            if i < len(parts):
                kwargs[param_name] = ptype(parts[i])
        return cmd.func(**kwargs)

    def list_commands(self) -> list[dict[str, Any]]:
        return [
            {"name": c.name, "params": {k: t.__name__ for k, t in c.param_types.items()}}
            for c in self._commands.values()
        ]

    def __len__(self) -> int:
        return len(self._commands)
