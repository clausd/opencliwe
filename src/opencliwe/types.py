from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Config:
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


@dataclass
class Message:
    role: str
    content: str
    timestamp: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)
