"""Configuration and data types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Config:
    """Gateway connection and SSH tunnel settings."""

    host: str = "127.0.0.1"
    port: int = 18789
    token: str = ""
    agent_id: str = "main"
    session_key: str = "main"
    use_tls: bool = False
    # SSH tunnel
    ssh_host: str = ""
    ssh_user: str = ""
    ssh_identity: str = ""
    ssh_remote_port: int = 18789
    ssh_local_port: int = 18789

    @property
    def full_session_key(self) -> str:
        return f"agent:{self.agent_id}:{self.session_key}"

    @property
    def ws_url(self) -> str:
        scheme = "wss" if self.use_tls else "ws"
        return f"{scheme}://{self.host}:{self.port}"
