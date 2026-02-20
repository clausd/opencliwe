"""SSH port-forward tunnel management."""

from __future__ import annotations

import logging
import socket
import subprocess
import time

from .types import Config

log = logging.getLogger(__name__)


class SSHTunnel:
    """Manages an SSH port-forward subprocess."""

    def __init__(self, config: Config):
        self.config = config
        self._proc: subprocess.Popen | None = None

    def start(self, timeout: float = 10.0) -> None:
        """Start SSH tunnel and wait for local port to become reachable."""
        cmd = [
            "ssh", "-N",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ExitOnForwardFailure=yes",
            "-L", f"{self.config.ssh_local_port}:127.0.0.1:{self.config.ssh_remote_port}",
        ]
        if self.config.ssh_identity:
            cmd += ["-i", self.config.ssh_identity]
        cmd.append(f"{self.config.ssh_user}@{self.config.ssh_host}")

        log.debug("Starting SSH tunnel: %s", " ".join(cmd))
        self._proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(
                    ("127.0.0.1", self.config.ssh_local_port), timeout=0.5
                ):
                    log.info("SSH tunnel up on port %d", self.config.ssh_local_port)
                    return
            except OSError:
                if self._proc.poll() is not None:
                    stderr = self._proc.stderr.read().decode() if self._proc.stderr else ""
                    raise ConnectionError(f"SSH tunnel died: {stderr}")
                time.sleep(0.3)

        self.stop()
        raise TimeoutError(
            f"SSH tunnel did not become reachable within {timeout}s"
        )

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.stop()
