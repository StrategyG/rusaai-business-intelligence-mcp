"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Validator JWT RS256 berbasis stdlib untuk OAuth 2.1 Resource Server (MCP).

Modul ini menyediakan verifikasi tanda tangan RSA PKCS#1 v1.5 SHA-256 (RS256)
secara murni menggunakan pustaka standar Python 3.11+ tanpa dependensi eksternal,
validasi klaim JWT standar OAuth 2.1, serta ekstraksi identitas tenant/aktor.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import math
import re
import time
from collections.abc import Callable
from typing import Any

DIGEST_INFO_SHA256: bytes = bytes.fromhex(
    "3031300d060960864801650304020105000420"
)
_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]*={0,2}$")

__all__ = [
    "DIGEST_INFO_SHA256",
    "JwtValidator",
    "OAuthError",
    "b64url_decode",
    "identity_from_claims",
    "verify_rs256",
]


class OAuthError(Exception):
    """Pengecualian terstruktur untuk kegagalan validasi OAuth 2.1 / JWT.

    Atribut:
        code: Kode galat mesin (misalnya ``invalid_signature`` atau
            ``token_expired``).
        message: Pesan deskriptif galat.
    """

    def __init__(self, code: str, message: str = "") -> None:
        """Inisialisasi OAuthError dengan kode galat dan pesan opsional."""
        self.code: str = code
        self.message: str = message or code
        super().__init__(self.message)


def b64url_decode(s: str) -> bytes:
    """Mendekode string Base64URL (dengan atau tanpa padding '=') ke bytes.

    Args:
        s: String berkode Base64URL (alfabet ``A-Z``, ``a-z``, ``0-9``, ``-``, ``_``).

    Returns:
        Data biner hasil dekode.

    Raises:
        ValueError: Jika input bukan ``str``, panjang tidak valid, atau
            mengandung karakter di luar alfabet Base64URL.
    """
    if not isinstance(s, str):
        raise ValueError("Input Base64URL harus berupa str.")

    if "=" in s:
        if len(s) % 4 != 0:
            raise ValueError("Padding Base64URL tidak valid.")
        padded = s
    else:
        rem = len(s) % 4
        if rem == 1:
            raise ValueError("Panjang string Base64URL tidak valid.")
        padded = s + ("=" * ((4 - rem) % 4))

    if not _B64URL_RE.fullmatch(padded):
        raise ValueError("Karakter Base64URL tidak valid.")

    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, UnicodeEncodeError) as exc:
        raise ValueError("Gagal mendekode Base64URL.") from exc


MIN_RSA_BITS = 2048
MAX_TOKEN_CHARS = 8192


def verify_rs256(
    signing_input: bytes,
    signature: bytes,
    jwk: dict[str, Any],
    *,
    min_bits: int = MIN_RSA_BITS,
) -> bool:
    """Memverifikasi tanda tangan JWT RS256 (PKCS#1 v1.5 SHA-256) murni Python.

    Melakukan dekripsi blok tanda tangan ``m = pow(sig_int, e, n)``, lalu
    membandingkannya secara constant-time terhadap struktur EMSA-PKCS1-v1_5:
    ``0x00 || 0x01 || 0xFF..0xFF (>= 8 byte) || 0x00 || DigestInfo(SHA-256) || sha256(signing_input)``.

    Args:
        signing_input: Byte ASCII ``<header_b64>.<payload_b64>``.
        signature: Byte mentah tanda tangan RSA.
        jwk: Kamus JWK kunci publik RSA berisi ``kty="RSA"``, ``n``, dan ``e``
            dalam format Base64URL.

    Returns:
        ``True`` jika tanda tangan sah secara kriptografis, ``False`` selainnya.
    """
    if (
        not isinstance(signing_input, (bytes, bytearray))
        or not isinstance(signature, (bytes, bytearray))
        or not isinstance(jwk, dict)
    ):
        return False

    if jwk.get("kty") != "RSA":
        return False
    if jwk.get("alg") not in (None, "RS256"):
        return False
    if jwk.get("use") not in (None, "sig"):
        return False

    n_b64 = jwk.get("n")
    e_b64 = jwk.get("e")
    if not isinstance(n_b64, str) or not isinstance(e_b64, str):
        return False

    try:
        n_bytes = b64url_decode(n_b64)
        e_bytes = b64url_decode(e_b64)
    except ValueError:
        return False

    if not n_bytes or not e_bytes:
        return False

    n = int.from_bytes(n_bytes, "big")
    e = int.from_bytes(e_bytes, "big")
    if n <= 1 or e < 3 or (e % 2 == 0) or e >= n:
        return False
    if n.bit_length() < min_bits:
        return False  # modulus kecil mudah difaktorkan; tolak <2048 bit

    modulus_len = (n.bit_length() + 7) // 8
    if len(signature) != modulus_len:
        return False

    digest = hashlib.sha256(signing_input).digest()
    digest_info = DIGEST_INFO_SHA256 + digest
    ps_len = modulus_len - len(digest_info) - 3
    if ps_len < 8:
        return False

    sig_int = int.from_bytes(signature, "big")
    if sig_int >= n:
        return False

    expected_em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + digest_info
    m = pow(sig_int, e, n)
    encoded_msg = m.to_bytes(modulus_len, "big")
    return hmac.compare_digest(encoded_msg, expected_em)


def _reject_json_constant(value: str) -> Any:
    """Menolak konstanta non-standar JSON seperti NaN atau Infinity."""
    raise ValueError(f"Konstanta JSON tidak diizinkan: {value}")


def _reject_duplicate_keys(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"Kunci JSON duplikat: {k}")
        obj[k] = v
    return obj


def _decode_json_object(segment_b64: str) -> dict[str, Any]:
    """Mendekode segmen Base64URL JWT menjadi objek JSON (dict)."""
    if not segment_b64:
        raise OAuthError("malformed_token", "Segmen JWT tidak boleh kosong.")
    try:
        raw = b64url_decode(segment_b64)
        obj = json.loads(
            raw.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise OAuthError(
            "malformed_token",
            "Header atau payload JWT tidak valid.",
        ) from exc

    if not isinstance(obj, dict):
        raise OAuthError(
            "malformed_token",
            "Header dan payload JWT harus berupa objek JSON.",
        )
    return obj


def _is_valid_timestamp(value: Any) -> bool:
    """Memeriksa apakah nilai klaim waktu adalah angka berhingga (bukan bool)."""
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
    )


class JwtValidator:
    """Validator token akses JWT RS256 untuk OAuth 2.1 Resource Server.

    Memverifikasi struktur token, algoritma RS256, keberadaan ``kid`` pada JWKS,
    tanda tangan RSA, kecocokan ``iss`` dan ``aud``, serta masa berlaku ``exp``
    (wajib) dan ``nbf`` (opsional).
    """

    def __init__(
        self,
        issuer: str,
        audience: str,
        jwks: dict[str, Any],
        clock: Callable[[], float] = time.time,
        min_rsa_bits: int = MIN_RSA_BITS,
    ) -> None:
        """Inisialisasi validator JWT.

        Args:
            issuer: Nilai ``iss`` yang diharapkan (pencocokan persis).
            audience: Nilai ``aud`` resource server yang harus terkandung.
            jwks: Kamus JWKS dengan daftar kunci pada kunci ``"keys"``.
            clock: Fungsi pemanggil waktu epoch saat ini (default ``time.time``).
        """
        self.issuer: str = issuer
        self.audience: str = audience
        self._clock: Callable[[], float] = clock
        self._min_rsa_bits = min_rsa_bits
        self._keys_by_kid: dict[str, dict[str, Any]] = {}
        self._revoked_jtis: set[str] = set()
        self._load_keys(jwks)

    def _load_keys(self, jwks):
        self._keys_by_kid = {}

        if isinstance(jwks, dict):
            raw_keys = jwks.get("keys")
            if isinstance(raw_keys, list):
                for entry in raw_keys:
                    if isinstance(entry, dict):
                        kid = entry.get("kid")
                        if isinstance(kid, str) and kid:
                            self._keys_by_kid[kid] = entry

    def rotate_keys(self, jwks) -> int:
        """Rotasi JWKS: ganti himpunan kunci aktif, kembalikan jumlahnya.

        Kunci lama yang tidak ada di JWKS baru langsung tidak diterima
        (fail-closed); overlap dilakukan pemanggil dengan menyertakan
        kunci lama+baru selama masa transisi.
        """
        self._load_keys(jwks)
        return len(self._keys_by_kid)

    def revoke(self, jti: str) -> None:
        """Cabut token berdasarkan jti (denylist dalam proses)."""
        if isinstance(jti, str) and jti:
            self._revoked_jtis.add(jti)

    def validate(self, token: str) -> dict[str, Any]:
        """Memvalidasi string JWT kompak dan mengembalikan kamus klaim.

        Args:
            token: String JWT dalam format ``<header>.<payload>.<signature>``.

        Returns:
            Kamus klaim payload JWT yang telah terverifikasi.

        Raises:
            OAuthError: Dengan salah satu kode ``malformed_token``,
                ``unsupported_alg``, ``unknown_kid``, ``invalid_signature``,
                ``invalid_issuer``, ``invalid_audience``, ``token_expired``,
                atau ``token_not_yet_valid``.
        """
        if not isinstance(token, str) or len(token) > MAX_TOKEN_CHARS:
            raise OAuthError("malformed_token", "Token harus string <=8192 karakter.")

        parts = token.split(".")
        if len(parts) != 3:
            raise OAuthError(
                "malformed_token",
                "Token JWT harus terdiri dari tepat 3 segmen.",
            )

        header_b64, payload_b64, signature_b64 = parts
        header = _decode_json_object(header_b64)
        claims = _decode_json_object(payload_b64)

        try:
            signature = b64url_decode(signature_b64)
        except ValueError as exc:
            raise OAuthError(
                "malformed_token",
                "Segmen tanda tangan Base64URL rusak.",
            ) from exc

        if "crit" in header:
            raise OAuthError("malformed_token", "Header crit tidak didukung.")
        typ = header.get("typ")
        if typ is not None and not (isinstance(typ, str) and typ.lower() in ("jwt", "at+jwt")):
            raise OAuthError("malformed_token", "Header typ tidak dikenal.")
        alg = header.get("alg")
        if alg != "RS256":
            raise OAuthError(
                "unsupported_alg",
                "Hanya algoritma RS256 yang diizinkan.",
            )

        kid = header.get("kid")
        if not isinstance(kid, str) or kid not in self._keys_by_kid:
            raise OAuthError(
                "unknown_kid",
                "Key ID (kid) tidak ditemukan dalam JWKS.",
            )

        jwk = self._keys_by_kid[kid]
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        if not verify_rs256(signing_input, signature, jwk, min_bits=self._min_rsa_bits):
            raise OAuthError(
                "invalid_signature",
                "Verifikasi tanda tangan RS256 gagal.",
            )

        iss = claims.get("iss")
        if not isinstance(iss, str) or iss != self.issuer:
            raise OAuthError(
                "invalid_issuer",
                "Klaim iss tidak cocok dengan issuer yang diharapkan.",
            )

        aud = claims.get("aud")
        aud_valid = False
        if isinstance(aud, str):
            aud_valid = aud == self.audience
        elif isinstance(aud, list):
            aud_valid = all(isinstance(item, str) for item in aud) and (
                self.audience in aud
            )
        if not aud_valid:
            raise OAuthError(
                "invalid_audience",
                "Klaim aud tidak mengandung audience resource server.",
            )

        now = float(self._clock())

        if "exp" not in claims or not _is_valid_timestamp(claims["exp"]):
            raise OAuthError(
                "token_expired",
                "Klaim exp wajib ada dan harus berupa angka waktu valid.",
            )
        if now >= float(claims["exp"]):
            raise OAuthError("token_expired", "Token telah kedaluwarsa.")

        if "nbf" in claims:
            if not _is_valid_timestamp(claims["nbf"]):
                raise OAuthError(
                    "token_not_yet_valid",
                    "Klaim nbf harus berupa angka waktu valid.",
                )
            if now < float(claims["nbf"]):
                raise OAuthError(
                    "token_not_yet_valid",
                    "Token belum memasuki waktu berlaku (nbf).",
                )

        if "iat" in claims:
            if not _is_valid_timestamp(claims["iat"]) or float(claims["iat"]) > now + 300:
                raise OAuthError("token_not_yet_valid", "Klaim iat di masa depan.")
            if float(claims["exp"]) - float(claims["iat"]) > 86400:
                raise OAuthError("token_expired", "Masa berlaku token >24 jam ditolak.")
        jti = claims.get("jti")
        if isinstance(jti, str) and jti in self._revoked_jtis:
            raise OAuthError("token_revoked", "Token telah dicabut.")

        return claims


def identity_from_claims(
    claims: dict[str, Any],
    tenant_claim: str = "tenant_id",
) -> dict[str, Any]:
    """Mengekstrak konteks identitas tenant, aktor, dan daftar scope dari klaim JWT.

    Args:
        claims: Kamus klaim JWT hasil validasi.
        tenant_claim: Nama klaim yang menyimpan pengenal tenant
            (default ``"tenant_id"``).

    Returns:
        Kamus ``{"tenant_id": str, "actor_id": str, "scopes": list[str]}``.

    Raises:
        OAuthError: Dengan kode ``missing_tenant`` jika klaim tenant kosong/hilang,
            atau ``missing_subject`` jika klaim ``sub`` kosong/hilang.
    """
    if not isinstance(claims, dict):
        raise OAuthError("missing_tenant", "Klaim harus berupa kamus.")

    tenant_id = claims.get(tenant_claim)
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise OAuthError(
            "missing_tenant",
            f"Klaim tenant '{tenant_claim}' tidak ditemukan atau kosong.",
        )

    actor_id = claims.get("sub")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise OAuthError(
            "missing_subject",
            "Klaim subject 'sub' tidak ditemukan atau kosong.",
        )

    collected_scopes: list[str] = []

    raw_scope = claims.get("scope")
    if isinstance(raw_scope, str):
        collected_scopes.extend(token for token in raw_scope.split() if token)

    raw_scp = claims.get("scp")
    if isinstance(raw_scp, list):
        for item in raw_scp:
            if isinstance(item, str) and item.strip():
                collected_scopes.append(item.strip())
    elif isinstance(raw_scp, str):
        collected_scopes.extend(token for token in raw_scp.split() if token)

    scopes = [x for x in dict.fromkeys(collected_scopes) if x != "*"]  # wildcard tidak pernah dari JWT
    return {
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "scopes": scopes,
    }