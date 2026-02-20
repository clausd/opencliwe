"""opencliwe - CLI client and library for the OpenClaw AI gateway."""

from __future__ import annotations

import asyncio

from .commands import CommandRegistry

__all__ = ["command", "run", "__version__"]

__version__ = "0.1.0"

_registry = CommandRegistry()


def command(name: str, **param_types: type):
    """Register a slash command that OpenClaw can invoke.

    Usage::

        import opencliwe as oc

        @oc.command('greet', name=str, times=int)
        def greet(name, times):
            return f"Hello {name}! " * times

        oc.run(headless=True)
    """
    def decorator(func):
        _registry.register(name, func, **param_types)
        return func
    return decorator


def run(headless: bool = False, **kwargs):
    """Run the opencliwe client.

    Args:
        headless: If True, run without interactive I/O (command farm only).
        **kwargs: Override config values (host, port, token, ssh_host, etc.)
    """
    asyncio.run(_run_async(headless, **kwargs))


async def _run_async(headless: bool, **kwargs):
    from .chat import ChatSession
    from .config import load_config
    from .connection import GatewayConnection
    from .tunnel import SSHTunnel

    cfg = load_config()
    for k, v in kwargs.items():
        if hasattr(cfg, k):
            setattr(cfg, k, v)

    tunnel = None
    conn = None
    try:
        if cfg.ssh_host:
            tunnel = SSHTunnel(cfg)
            tunnel.start()
            cfg.host = "127.0.0.1"
            cfg.port = cfg.ssh_local_port

        conn = GatewayConnection(cfg)
        await conn.connect()

        session = ChatSession(conn, cfg, _registry)
        if headless:
            await session.headless_loop()
        else:
            await session.interactive_loop()
    finally:
        if conn:
            await conn.close()
        if tunnel:
            tunnel.stop()
