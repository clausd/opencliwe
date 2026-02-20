"""Configuration loading from TOML file and environment variables."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from .types import Config

CONFIG_DIR = Path.home() / ".opencliwe"
CONFIG_FILE = CONFIG_DIR / "config.toml"


def load_config() -> Config:
    """Load config: defaults -> TOML file -> env vars (highest priority)."""
    cfg = Config()

    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "rb") as f:
            _apply_toml(cfg, tomllib.load(f))

    # Env var overrides
    cfg.host = os.environ.get("OPENCLAW_HOST", cfg.host)
    cfg.port = int(os.environ.get("OPENCLAW_PORT", str(cfg.port)))
    cfg.token = os.environ.get("OPENCLAW_TOKEN", cfg.token)
    cfg.agent_id = os.environ.get("OPENCLAW_AGENT_ID", cfg.agent_id)
    cfg.session_key = os.environ.get("OPENCLAW_SESSION", cfg.session_key)
    cfg.ssh_host = os.environ.get("OPENCLAW_SSH_HOST", cfg.ssh_host)
    cfg.ssh_user = os.environ.get("OPENCLAW_SSH_USER", cfg.ssh_user)
    cfg.ssh_identity = os.environ.get("OPENCLAW_SSH_IDENTITY", cfg.ssh_identity)

    return cfg


def _apply_toml(cfg: Config, data: dict) -> None:
    gw = data.get("gateway", {})
    cfg.host = gw.get("host", cfg.host)
    cfg.port = gw.get("port", cfg.port)
    cfg.token = gw.get("token", cfg.token)
    cfg.use_tls = gw.get("tls", cfg.use_tls)

    agent = data.get("agent", {})
    cfg.agent_id = agent.get("id", cfg.agent_id)
    cfg.session_key = agent.get("session", cfg.session_key)

    ssh = data.get("ssh", {})
    cfg.ssh_host = ssh.get("host", cfg.ssh_host)
    cfg.ssh_user = ssh.get("user", cfg.ssh_user)
    cfg.ssh_identity = ssh.get("identity", cfg.ssh_identity)
    cfg.ssh_remote_port = ssh.get("remote_port", cfg.ssh_remote_port)
    cfg.ssh_local_port = ssh.get("local_port", cfg.ssh_local_port)


def write_config(*, host: str, port: int, token: str, ssh_host: str,
                 ssh_user: str, agent_id: str) -> None:
    """Write a config.toml from init wizard values."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    sections = ["[gateway]"]
    sections.append(f'host = "{host}"')
    sections.append(f"port = {port}")
    if token:
        sections.append(f'token = "{token}"')
    if agent_id and agent_id != "main":
        sections.append(f'\n[agent]\nid = "{agent_id}"')
    if ssh_host:
        sections.append(f"\n[ssh]")
        sections.append(f'host = "{ssh_host}"')
        if ssh_user:
            sections.append(f'user = "{ssh_user}"')
    CONFIG_FILE.write_text("\n".join(sections) + "\n")
