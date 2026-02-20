"""Ed25519 device identity: key generation, persistence, and challenge signing."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import logging

from nacl.signing import SigningKey

from .config import CONFIG_DIR


DEVICE_FILE = CONFIG_DIR / "device.json"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    padding = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + padding)


class DeviceIdentity:
    """Ed25519 keypair used to sign gateway connect challenges."""

    def __init__(self, signing_key: SigningKey):
        self._sk = signing_key
        self._vk = signing_key.verify_key
        self.public_key_bytes: bytes = bytes(self._vk)
        self.private_key_bytes: bytes = bytes(signing_key)
        self.device_id: str = hashlib.sha256(self.public_key_bytes).hexdigest()
        self.public_key_b64: str = _b64url_encode(self.public_key_bytes)
        self.private_key_b64: str = _b64url_encode(self.private_key_bytes)

    def sign(self, message: str) -> str:
        """Sign a UTF-8 message, return base64url-encoded signature."""
        signed = self._sk.sign(message.encode())
        return _b64url_encode(signed.signature)

    def build_connect_device(
        self,
        *,
        client_id: str,
        client_mode: str,
        role: str,
        scopes: list[str],
        signed_at_ms: int,
        token: str | None,
        nonce: str | None,
    ) -> dict:
        """Build the `device` field for the connect request, with signature."""
        # Signing string format: v2|deviceId|clientId|clientMode|role|scopes|signedAtMs|token|nonce
        parts = [
            "v2",
            self.device_id,
            client_id,
            client_mode,
            role,
            ",".join(scopes),
            str(signed_at_ms),
            token or "",
        ]
        if nonce:
            parts.append(nonce)
        signing_string = "|".join(parts)
        signature = self.sign(signing_string)

        device = {
            "id": self.device_id,
            "publicKey": self.public_key_b64,
            "signature": signature,
            "signedAt": signed_at_ms,
        }
        if nonce:
            device["nonce"] = nonce
        return device

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "version": 1,
            "deviceId": self.device_id,
            "publicKey": self.public_key_b64,
            "privateKey": self.private_key_b64,
        }
        DEVICE_FILE.write_text(json.dumps(data, indent=2) + "\n")

    @classmethod
    def load_or_create(cls) -> DeviceIdentity:
        """Load existing device identity from disk, or generate a new one."""
        if DEVICE_FILE.exists():
            try:
                data = json.loads(DEVICE_FILE.read_text())
                sk_bytes = _b64url_decode(data["privateKey"])
                identity = cls(SigningKey(sk_bytes))
                if identity.device_id == data.get("deviceId"):
                    return identity
            except Exception:
                logging.getLogger(__name__).warning(
                    "Corrupt device identity at %s — generating new keypair", DEVICE_FILE
                )

        identity = cls(SigningKey.generate())
        identity.save()
        return identity
