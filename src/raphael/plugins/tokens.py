"""Capability tokens (JWT RS256) for plugin security boundary (AGENTS.md v2.0 §3.2).

Core issues a short-lived, signed JWT to each plugin per capability. The plugin
presents it on every JSON-RPC call; core verifies signature, expiry, capability
match, and nonce before dispatching.

Requires `cryptography` (added to pyproject.toml dependencies for M0).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.backends import default_backend

from raphael.brain.contracts import CapabilityToken

# ---------------------------------------------------------------------------
# Key management
# ---------------------------------------------------------------------------


@dataclass
class SigningKeys:
    """RSA key pair for capability token signing/verification.

    In production these are loaded from disk (or generated once at first run).
    For now they are generated in-memory per daemon process.
    """

    private_key: rsa.RSAPrivateKey
    public_key: rsa.RSAPublicKey

    @classmethod
    def generate(cls) -> "SigningKeys":
        private = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend(),
        )
        public = private.public_key()
        return cls(private_key=private, public_key=public)

    def private_pem(self) -> bytes:
        return self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

    def public_pem(self) -> bytes:
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )


# ---------------------------------------------------------------------------
# Token issuer / verifier
# ---------------------------------------------------------------------------


class CapabilityTokenManager:
    """Issues and verifies CapabilityToken JWTs."""

    def __init__(self, keys: SigningKeys, ttl_seconds: int = 3600) -> None:
        self.keys = keys
        self.ttl_seconds = ttl_seconds

    def issue(
        self,
        *,
        plugin_name: str,
        capability: str,
        capability_name: str,
        permissions: dict[str, list[str]],
        resources: dict[str, Any],
        vault_path: str | Path,
        db_path: str | Path,
        nonce: str | None = None,
    ) -> CapabilityToken:
        now = int(time.time())
        token = CapabilityToken(
            plugin_name=plugin_name,
            capability=capability,
            capability_name=capability_name,
            permissions=permissions,
            resources=resources,
            vault_path=str(vault_path),
            db_path=str(db_path),
            iat=now,
            exp=now + self.ttl_seconds,
            nonce=nonce or str(uuid.uuid4()),
        )
        return token

    def sign(self, token: CapabilityToken) -> str:
        """Serialize token to a compact JWT-like string (header.payload.signature)."""

        def b64url(data: bytes) -> str:
            import base64

            return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

        header = b64url(
            b'{"alg":"RS256","typ":"JWT"}'
        )
        payload = b64url(
            token.model_dump_json().encode("utf-8")
        )
        signing_input = f"{header}.{payload}".encode("ascii")
        signature = self.keys.private_key.sign(
            signing_input,
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return f"{signing_input.decode('ascii')}.{b64url(signature)}"

    def verify(self, signed_token: str) -> CapabilityToken:
        """Verify signature and return the decoded CapabilityToken."""
        parts = signed_token.split(".")
        if len(parts) != 3:
            raise ValueError("malformed capability token: expected 3 parts")

        import base64

        def b64url_decode(s: str) -> bytes:
            padding_needed = 4 - len(s) % 4
            if padding_needed != 4:
                s += "=" * padding_needed
            return base64.urlsafe_b64decode(s.encode("ascii"))

        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
        signature = b64url_decode(parts[2])

        try:
            self.keys.public_key.verify(
                signature,
                signing_input,
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
        except Exception as exc:  # noqa: BLE001
            raise ValueError("capability token signature invalid") from exc

        try:
            payload = b64url_decode(parts[1])
            token = CapabilityToken.model_validate_json(payload)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("capability token payload invalid") from exc

        now = int(time.time())
        if token.exp <= now:
            raise ValueError("capability token expired")

        return token