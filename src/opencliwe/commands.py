"""Slash command registry and dispatch."""

from __future__ import annotations

import re
from typing import Any, Callable


class SlashCommand:
    __slots__ = ("name", "func", "param_types", "description")

    def __init__(self, name: str, func: Callable, param_types: dict[str, type]):
        self.name = name
        self.func = func
        self.param_types = param_types
        # Use the first line of the function's docstring, if any.
        doc = getattr(func, "__doc__", None)
        self.description: str = doc.strip().split("\n")[0] if doc else ""


class CommandRegistry:
    """Registry for slash commands that OpenClaw can invoke."""

    def __init__(self):
        self._commands: dict[str, SlashCommand] = {}
        self._register_builtins()

    def _register_builtins(self) -> None:
        """Register built-in commands."""
        def _list_handler() -> str:
            """List all available slash commands."""
            if not self._commands:
                return "No commands registered."
            lines: list[str] = []
            for cmd in self._commands.values():
                sig = ""
                if cmd.param_types:
                    params = ", ".join(
                        f"{k}: {t.__name__}" for k, t in cmd.param_types.items()
                    )
                    sig = f" ({params})"
                desc = f" — {cmd.description}" if cmd.description else ""
                lines.append(f"  /{cmd.name}{sig}{desc}")
            return "\n".join(lines)

        self.register("list", _list_handler)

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
            {
                "name": c.name,
                "params": {k: t.__name__ for k, t in c.param_types.items()},
                "description": c.description,
            }
            for c in self._commands.values()
        ]

    def __len__(self) -> int:
        return len(self._commands)
