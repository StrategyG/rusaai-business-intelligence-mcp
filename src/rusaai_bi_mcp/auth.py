"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul autentikasi berbasis Bearer token ter-hash untuk RusaAi Business Intelligence MCP.

Modul ini hanya menyimpan representasi hash SHA-256 dari token, tidak pernah
menyimpan, mencetak, atau melog token mentah.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import hmac
import time

__all__ = ["AuthIdentity", "TokenStore", "hash_token", "require_scope"]

_HEX_LOWER_CHARS: frozenset[str] = frozenset("0123456789abcdef")


def _is_valid_sha256_hex(value: object) -> bool:
    """Memeriksa apakah nilai berupa string 64 karakter heksadesimal huruf kecil."""
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(ch in _HEX_LOWER_CHARS for ch in value)
    )


def hash_token(token: str) -> str:
    """Menghasilkan hash SHA-256 heksadesimal huruf kecil dari token UTF-8.

    Args:
        token: Token mentah bertipe string non-kosong.

    Returns:
        Representasi heksadesimal SHA-256 sepanjang 64 karakter huruf kecil.

    Raises:
        ValueError: Jika token bukan ``str`` atau kosong/hanya berisi spasi.
    """
    if not isinstance(token, str) or not token.strip():
        raise ValueError("token_required")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuthIdentity:
    """Identitas autentikasi tak-terubah yang melekat pada sebuah token.

    Attributes:
        tenant_id: Pengenal unik tenant.
        actor_id: Pengenal aktor (pengguna atau layanan).
        scopes: Tuple cakupan izin yang dimiliki aktor.
    """

    tenant_id: str
    actor_id: str
    scopes: tuple[str, ...] = ()
    expires_at: float | None = None  # epoch detik; None = tanpa expiry (tidak disarankan produksi)


class TokenStore:
    """Penyimpanan token berbasis hash SHA-256 dengan pencocokan waktu konstan.

    Hanya hash token yang disimpan di dalam memori. Proses autentikasi
    memeriksa seluruh entri memakai ``hmac.compare_digest`` tanpa early-exit
    agar posisi kecocokan tidak bocor melalui perbedaan waktu eksekusi.
    """

    def __init__(self, token_hashes: Mapping[str, AuthIdentity], clock=time.time) -> None:
        """Menginisialisasi penyimpanan dari pemetaan hash token ke identitas.

        Args:
            token_hashes: Pemetaan ``hash_sha256_hex -> AuthIdentity``.

        Raises:
            TypeError: Jika ``token_hashes`` bukan ``Mapping`` atau nilai bukan
                ``AuthIdentity`` yang valid.
            ValueError: Jika ada hash bukan 64 heksadesimal huruf kecil atau
                ``tenant_id`` kosong.
        """
        if not isinstance(token_hashes, Mapping):
            raise TypeError("token_hashes harus berupa Mapping")

        entries: list[tuple[str, AuthIdentity]] = []
        for token_hash, identity in token_hashes.items():
            if not _is_valid_sha256_hex(token_hash):
                raise ValueError("invalid_token_hash")
            if not isinstance(identity, AuthIdentity):
                raise TypeError("identity harus berupa AuthIdentity")
            if not isinstance(identity.tenant_id, str) or not identity.tenant_id.strip():
                raise ValueError("tenant_id_required")
            if not isinstance(identity.actor_id, str) or not identity.actor_id.strip():
                raise ValueError("actor_id_required")
            if identity.expires_at is not None and (
                isinstance(identity.expires_at, bool)
                or not isinstance(identity.expires_at, (int, float))
                or not 0 < identity.expires_at < float("inf")
            ):
                raise TypeError("expires_at harus angka epoch atau None")
            if not isinstance(identity.scopes, tuple) or not all(
                isinstance(scope, str) for scope in identity.scopes
            ):
                raise TypeError("scopes harus berupa tuple[str, ...]")
            entries.append((token_hash, identity))

        self._entries: tuple[tuple[str, AuthIdentity], ...] = tuple(entries)
        self._clock = clock

    def __repr__(self) -> str:
        """Mengembalikan representasi aman tanpa mengekspos token atau hash."""
        return f"TokenStore(count={len(self._entries)})"

    @classmethod
    def from_plain_tokens(cls, mapping: Mapping[str, AuthIdentity]) -> TokenStore:
        """Membuat ``TokenStore`` dari pemetaan token mentah lalu membuang mentahnya.

        Args:
            mapping: Pemetaan ``token_mentah -> AuthIdentity``.

        Returns:
            Instans ``TokenStore`` yang hanya menyimpan hash SHA-256.

        Raises:
            TypeError: Jika ``mapping`` bukan ``Mapping``.
            ValueError: Jika ada token kosong/tidak valid atau ``tenant_id`` kosong.
        """
        if not isinstance(mapping, Mapping):
            raise TypeError("mapping harus berupa Mapping")

        hashed_mapping: dict[str, AuthIdentity] = {
            hash_token(raw_token): identity
            for raw_token, identity in mapping.items()
        }
        return cls(hashed_mapping)

    def authenticate(self, authorization_header: str | None) -> AuthIdentity | None:
        """Memvalidasi header Authorization dan mengembalikan identitas jika cocok.

        Header wajib berformat persis ``"Bearer <token>"`` dengan skema
        case-insensitive, tepat satu spasi ASCII, dan token tanpa karakter spasi.

        Args:
            authorization_header: Nilai header ``Authorization`` atau ``None``.

        Returns:
            ``AuthIdentity`` jika token valid dan ditemukan, selain itu ``None``.
        """
        if not isinstance(authorization_header, str):
            return None

        scheme, separator, token = authorization_header.partition(" ")
        if separator != " " or scheme.lower() != "bearer":
            return None
        if not token or any(ch.isspace() for ch in token):
            return None

        candidate_hash = hash_token(token)
        matched_identity: AuthIdentity | None = None
        for stored_hash, identity in self._entries:
            if hmac.compare_digest(candidate_hash, stored_hash):
                matched_identity = identity
        if matched_identity is not None and matched_identity.expires_at is not None:
            if self._clock() >= matched_identity.expires_at:
                return None
        return matched_identity


def require_scope(identity: AuthIdentity, scope: str) -> None:
    """Memastikan identitas memiliki scope yang diminta atau wildcard ``"*"``.

    Args:
        identity: Identitas terautentikasi.
        scope: Nama scope yang diwajibkan.

    Raises:
        PermissionError: Dengan pesan ``"scope_denied"`` jika scope tidak terpenuhi.
    """
    if not isinstance(identity, AuthIdentity):
        raise PermissionError("scope_denied")
    if not isinstance(scope, str) or not scope:
        raise PermissionError("scope_denied")
    if "*" in identity.scopes or scope in identity.scopes:
        return
    raise PermissionError("scope_denied")