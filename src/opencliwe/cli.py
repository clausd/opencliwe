"""CLI entry point: init, chat, and send subcommands."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from .chat import ChatSession
from .commands import CommandRegistry
from .config import CONFIG_FILE, load_config, write_config
from .connection import GatewayConnection
from .tunnel import SSHTunnel


def main():
    parser = argparse.ArgumentParser(
        prog="opencliwe",
        description="CLI client for the OpenClaw AI gateway",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Debug logging")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="Interactive configuration setup")

    chat_p = sub.add_parser("chat", help="Start interactive chat session")
    chat_p.add_argument("--no-tunnel", action="store_true", help="Skip SSH tunnel")
    chat_p.add_argument("--agent", help="Agent ID override")
    chat_p.add_argument("--session", help="Session key override")

    send_p = sub.add_parser("send", help="Send a single message and print response")
    send_p.add_argument("message", help="Message text")
    send_p.add_argument("--no-tunnel", action="store_true", help="Skip SSH tunnel")
    send_p.add_argument("--agent", help="Agent ID override")
    send_p.add_argument("--session", help="Session key override")

    args = parser.parse_args()

    level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(level=level, format="%(name)s: %(message)s")

    if args.command == "init":
        run_init()
    elif args.command == "chat":
        asyncio.run(_run_chat(args))
    elif args.command == "send":
        asyncio.run(_run_send(args))
    else:
        # Default: start chat
        args.no_tunnel = False
        args.agent = None
        args.session = None
        asyncio.run(_run_chat(args))


async def _run_session(args, callback):
    """Common setup: load config, start tunnel, connect, run callback, cleanup."""
    cfg = load_config()
    if hasattr(args, "agent") and args.agent:
        cfg.agent_id = args.agent
    if hasattr(args, "session") and args.session:
        cfg.session_key = args.session

    tunnel = None
    conn = None
    try:
        if cfg.ssh_host and not getattr(args, "no_tunnel", False):
            print(f"Opening SSH tunnel to {cfg.ssh_user}@{cfg.ssh_host}...", flush=True)
            tunnel = SSHTunnel(cfg)
            tunnel.start()
            cfg.host = "127.0.0.1"
            cfg.port = cfg.ssh_local_port

        conn = GatewayConnection(cfg)
        await conn.connect()
        await callback(conn, cfg)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        logging.getLogger(__name__).debug("", exc_info=True)
        sys.exit(1)
    finally:
        if conn:
            await conn.close()
        if tunnel:
            tunnel.stop()
            print("SSH tunnel closed.")


async def _run_chat(args):
    async def callback(conn, cfg):
        from . import _registry
        session = ChatSession(conn, cfg, _registry)
        await session.interactive_loop()
    await _run_session(args, callback)


async def _run_send(args):
    async def callback(conn, cfg):
        session = ChatSession(conn, cfg, CommandRegistry())
        response = await session.send(args.message)
        print(response)
    await _run_session(args, callback)


def run_init():
    print("opencliwe setup")
    print("=" * 40)
    host = input("Gateway host [127.0.0.1]: ").strip() or "127.0.0.1"
    port = int(input("Gateway port [18789]: ").strip() or "18789")
    token = input("Gateway token: ").strip()
    agent_id = input("Agent ID [main]: ").strip() or "main"
    ssh_host = input("SSH host (blank to skip): ").strip()
    ssh_user = ""
    if ssh_host:
        ssh_user = input("SSH user [root]: ").strip() or "root"

    write_config(
        host=host, port=port, token=token,
        ssh_host=ssh_host, ssh_user=ssh_user, agent_id=agent_id,
    )
    print(f"\nConfig saved to {CONFIG_FILE}")
