"""Unit test untuk modul oauth_resource menggunakan unittest (stdlib saja)."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

import base64
import hashlib
import json
import unittest
from typing import Any

from rusaai_bi_mcp.oauth_resource import (
    DIGEST_INFO_SHA256,
    JwtValidator,
    OAuthError,
    b64url_decode,
    identity_from_claims,
    verify_rs256,
)

# Dua bilangan prima tetap yang sudah terbukti secara matematis (~255-256 bit),
# menghasilkan modulus 511 bit (64 byte): ukuran kecil deterministik tanpa
# pembangkitan kunci acak yang lambat, namun memenuhi batas minimum PKCS#1 v1.5
# SHA-256 (62 byte = 3 + 8 byte 0xFF + 19 byte DigestInfo + 32 byte SHA-256).
_PRIME_P = (1 << 255) - 19
_PRIME_Q = (1 << 256) - (1 << 32) - 977
_MODULUS_N = _PRIME_P * _PRIME_Q
_PHI_N = (_PRIME_P - 1) * (_PRIME_Q - 1)

_PUBLIC_E = 65537
_PRIVATE_D = pow(_PUBLIC_E, -1, _PHI_N)

# Pasangan eksponen kedua pada modulus yang sama untuk menguji tanda tangan
# dari kunci privat berbeda.
_OTHER_E = 17
_OTHER_D = pow(_OTHER_E, -1, _PHI_N)


def _b64url_encode(data: bytes) -> str:
    """Mengenkode bytes ke string Base64URL tanpa padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _int_to_b64url(value: int) -> str:
    """Mengonversi bilangan bulat positif ke Base64URL big-endian."""
    byte_len = max(1, (value.bit_length() + 7) // 8)
    return _b64url_encode(value.to_bytes(byte_len, "big"))


def _sign_rs256(signing_input: bytes, n: int, d: int) -> bytes:
    """Membuat tanda tangan PKCS#1 v1.5 SHA-256 manual menggunakan eksponen privat d."""
    modulus_len = (n.bit_length() + 7) // 8
    digest = hashlib.sha256(signing_input).digest()
    digest_info = DIGEST_INFO_SHA256 + digest
    ps_len = modulus_len - len(digest_info) - 3
    if ps_len < 8:
        raise ValueError("Modulus terlalu kecil untuk PKCS#1 v1.5 SHA-256.")
    em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + digest_info
    em_int = int.from_bytes(em, "big")
    sig_int = pow(em_int, d, n)
    return sig_int.to_bytes(modulus_len, "big")


def _make_jwt(
    header: dict[str, Any],
    payload: dict[str, Any],
    *,
    n: int = _MODULUS_N,
    d: int | None = _PRIVATE_D,
    raw_signature: bytes | None = None,
) -> str:
    """Membangun token JWT kompak untuk keperluan pengujian."""
    header_b64 = _b64url_encode(
        json.dumps(header, separators=(",", ":")).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    if raw_signature is not None:
        signature = raw_signature
    elif d is not None:
        signature = _sign_rs256(signing_input, n, d)
    else:
        signature = b""
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


class TestB64UrlDecode(unittest.TestCase):
    """Pengujian fungsi dekode Base64URL."""

    def test_decode_without_padding_and_url_chars(self) -> None:
        """Memastikan string tanpa padding serta karakter '-' dan '_' terdekode benar."""
        raw = b"\xfb\xff\xfe\x00hello-mcp"
        encoded = _b64url_encode(raw)
        self.assertIn("-", encoded)
        self.assertIn("_", encoded)
        self.assertNotIn("=", encoded)
        self.assertEqual(b64url_decode(encoded), raw)

    def test_decode_with_valid_padding(self) -> None:
        """Memastikan string Base64URL dengan padding valid tetap diterima."""
        self.assertEqual(b64url_decode("YWJj"), b"abc")
        self.assertEqual(b64url_decode("YQ=="), b"a")
        self.assertEqual(b64url_decode("YWI="), b"ab")

    def test_decode_invalid_inputs_raise_value_error(self) -> None:
        """Menolak panjang ilegal, karakter non-Base64URL, dan padding rusak."""
        for bad in ("a", "abc+def=", "abc/def=", "abc!def", "YQ=", "===="):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    b64url_decode(bad)


class TestVerifyRS256(unittest.TestCase):
    """Pengujian verifikasi tanda tangan RS256 murni Python."""

    def setUp(self) -> None:
        """Menyiapkan JWK RSA publik dari pasangan prima uji."""
        self.jwk: dict[str, Any] = {
            "kty": "RSA",
            "kid": "key-1",
            "n": _int_to_b64url(_MODULUS_N),
            "e": _int_to_b64url(_PUBLIC_E),
        }

    def test_valid_signature_verified(self) -> None:
        """Tanda tangan sah dari eksponen privat d harus terverifikasi True."""
        signing_input = b"eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1MSJ9"
        signature = _sign_rs256(signing_input, _MODULUS_N, _PRIVATE_D)
        self.assertTrue(verify_rs256(signing_input, signature, self.jwk, min_bits=511))

    def test_tampered_payload_or_signature_rejected(self) -> None:
        """Payload diubah, bit tanda tangan diubah, atau kunci privat berbeda ditolak."""
        signing_input = b"header.payload-asli"
        signature = _sign_rs256(signing_input, _MODULUS_N, _PRIVATE_D)

        self.assertFalse(verify_rs256(b"header.payload-ubah", signature, self.jwk))

        tampered_sig = bytes([signature[0] ^ 0x01]) + signature[1:]
        self.assertFalse(verify_rs256(signing_input, tampered_sig, self.jwk))

        wrong_key_sig = _sign_rs256(signing_input, _MODULUS_N, _OTHER_D)
        self.assertFalse(verify_rs256(signing_input, wrong_key_sig, self.jwk))

    def test_signature_length_and_invalid_jwk_rejected(self) -> None:
        """Menolak panjang tanda tangan tidak sama modulus dan JWK cacat."""
        signing_input = b"header.payload"
        signature = _sign_rs256(signing_input, _MODULUS_N, _PRIVATE_D)

        self.assertFalse(verify_rs256(signing_input, signature[:-1], self.jwk))
        self.assertFalse(verify_rs256(signing_input, signature + b"\x00", self.jwk))

        ec_jwk = {"kty": "EC", "n": self.jwk["n"], "e": self.jwk["e"]}
        self.assertFalse(verify_rs256(signing_input, signature, ec_jwk))

        tiny_jwk = {
            "kty": "RSA",
            "n": _int_to_b64url(61 * 53),
            "e": _int_to_b64url(17),
        }
        self.assertFalse(verify_rs256(signing_input, b"\x00\x01", tiny_jwk))


class TestJwtValidator(unittest.TestCase):
    """Pengujian penuh alur validasi JwtValidator."""

    def setUp(self) -> None:
        """Menyiapkan JWKS, jam deterministik, dan validator dasar."""
        self.now = 1_700_000_000.0
        self.issuer = "https://auth.example.test"
        self.audience = "https://mcp.example.test/api"
        self.jwks: dict[str, Any] = {
            "keys": [
                {
                    "kty": "RSA",
                    "kid": "k1",
                    "use": "sig",
                    "alg": "RS256",
                    "n": _int_to_b64url(_MODULUS_N),
                    "e": _int_to_b64url(_PUBLIC_E),
                }
            ]
        }
        self.validator = JwtValidator(
            issuer=self.issuer,
            audience=self.audience,
            jwks=self.jwks,
            clock=lambda: self.now,
            min_rsa_bits=511,  # fixture 511-bit; produksi default 2048
        )

    def _base_claims(self, **overrides: Any) -> dict[str, Any]:
        """Menghasilkan klaim JWT valid yang dapat ditimpa untuk skenario uji."""
        claims: dict[str, Any] = {
            "iss": self.issuer,
            "aud": self.audience,
            "sub": "user-42",
            "tenant_id": "tenant-alpha",
            "scope": "mcp:read mcp:write",
            "exp": int(self.now) + 300,
            "nbf": int(self.now) - 10,
        }
        claims.update(overrides)
        return claims

    def test_valid_token_with_string_and_list_audience(self) -> None:
        """Token RS256 valid dengan aud string maupun list harus lolos."""
        token_str_aud = _make_jwt(
            {"alg": "RS256", "typ": "JWT", "kid": "k1"},
            self._base_claims(),
        )
        claims = self.validator.validate(token_str_aud)
        self.assertEqual(claims["sub"], "user-42")
        self.assertEqual(claims["tenant_id"], "tenant-alpha")

        token_list_aud = _make_jwt(
            {"alg": "RS256", "kid": "k1"},
            self._base_claims(aud=["https://other.test", self.audience]),
        )
        claims_list = self.validator.validate(token_list_aud)
        self.assertIn(self.audience, claims_list["aud"])

    def test_malformed_tokens_rejected(self) -> None:
        """Token bukan 3 bagian, base64 rusak, atau JSON rusak -> malformed_token."""
        bad_tokens = [
            "",
            "hanya.dua",
            "satu.dua.tiga.empat",
            "!!!.eyJzdWIiOiIxIn0.AAAA",
            f"{_b64url_encode(b'not-json')}.{_b64url_encode(b'{}')}.AAAA",
            f"{_b64url_encode(b'[]')}.{_b64url_encode(b'{}')}.AAAA",
        ]
        for token in bad_tokens:
            with self.subTest(token=token):
                with self.assertRaises(OAuthError) as ctx:
                    self.validator.validate(token)
                self.assertEqual(ctx.exception.code, "malformed_token")

    def test_unsupported_alg_none_and_hs256_rejected(self) -> None:
        """Algoritma none, HS256, atau tanpa alg harus ditolak unsupported_alg."""
        for header, raw_sig in [
            ({"alg": "none", "kid": "k1"}, b""),
            ({"alg": "HS256", "kid": "k1"}, b"fake-hmac-signature"),
            ({"kid": "k1"}, b"sig"),
        ]:
            with self.subTest(header=header):
                token = _make_jwt(
                    header,
                    self._base_claims(),
                    raw_signature=raw_sig,
                )
                with self.assertRaises(OAuthError) as ctx:
                    self.validator.validate(token)
                self.assertEqual(ctx.exception.code, "unsupported_alg")

    def test_unknown_kid_rejected(self) -> None:
        """Token dengan kid tidak dikenal atau tanpa kid ditolak unknown_kid."""
        for header in (
            {"alg": "RS256", "kid": "tidak-ada"},
            {"alg": "RS256"},
        ):
            with self.subTest(header=header):
                token = _make_jwt(header, self._base_claims())
                with self.assertRaises(OAuthError) as ctx:
                    self.validator.validate(token)
                self.assertEqual(ctx.exception.code, "unknown_kid")

    def test_invalid_signature_rejected(self) -> None:
        """Token dengan tanda tangan diubah atau kunci berbeda ditolak invalid_signature."""
        token = _make_jwt(
            {"alg": "RS256", "kid": "k1"},
            self._base_claims(),
            d=_OTHER_D,
        )
        with self.assertRaises(OAuthError) as ctx:
            self.validator.validate(token)
        self.assertEqual(ctx.exception.code, "invalid_signature")

    def test_invalid_issuer_and_audience_rejected(self) -> None:
        """Issuer tidak persis dan audience tidak cocok ditolak dengan kode tepat."""
        bad_iss_token = _make_jwt(
            {"alg": "RS256", "kid": "k1"},
            self._base_claims(iss=self.issuer + "/extra"),
        )
        with self.assertRaises(OAuthError) as ctx_iss:
            self.validator.validate(bad_iss_token)
        self.assertEqual(ctx_iss.exception.code, "invalid_issuer")

        for bad_aud in ("https://wrong.test", ["https://a.test", "https://b.test"], 123):
            with self.subTest(bad_aud=bad_aud):
                bad_aud_token = _make_jwt(
                    {"alg": "RS256", "kid": "k1"},
                    self._base_claims(aud=bad_aud),
                )
                with self.assertRaises(OAuthError) as ctx_aud:
                    self.validator.validate(bad_aud_token)
                self.assertEqual(ctx_aud.exception.code, "invalid_audience")

    def test_expired_missing_exp_and_not_yet_valid_rejected(self) -> None:
        """Klaim exp lewat/hilang -> token_expired; nbf masa depan -> token_not_yet_valid."""
        expired_token = _make_jwt(
            {"alg": "RS256", "kid": "k1"},
            self._base_claims(exp=int(self.now)),
        )
        with self.assertRaises(OAuthError) as ctx_exp:
            self.validator.validate(expired_token)
        self.assertEqual(ctx_exp.exception.code, "token_expired")

        claims_no_exp = self._base_claims()
        del claims_no_exp["exp"]
        no_exp_token = _make_jwt({"alg": "RS256", "kid": "k1"}, claims_no_exp)
        with self.assertRaises(OAuthError) as ctx_no_exp:
            self.validator.validate(no_exp_token)
        self.assertEqual(ctx_no_exp.exception.code, "token_expired")

        future_nbf_token = _make_jwt(
            {"alg": "RS256", "kid": "k1"},
            self._base_claims(nbf=int(self.now) + 60),
        )
        with self.assertRaises(OAuthError) as ctx_nbf:
            self.validator.validate(future_nbf_token)
        self.assertEqual(ctx_nbf.exception.code, "token_not_yet_valid")


class TestIdentityFromClaims(unittest.TestCase):
    """Pengujian ekstraksi identitas tenant, subjek, dan scope."""

    def test_extracts_scope_string_and_scp_list(self) -> None:
        """Mendukung klaim scope berbasis spasi, scp berbasis list, dan custom tenant_claim."""
        ident_scope = identity_from_claims(
            {
                "tenant_id": "t-01",
                "sub": "u-01",
                "scope": "read:sales write:sales read:sales",
            }
        )
        self.assertEqual(
            ident_scope,
            {
                "tenant_id": "t-01",
                "actor_id": "u-01",
                "scopes": ["read:sales", "write:sales"],
            },
        )

        ident_scp = identity_from_claims(
            {
                "org_id": "org-99",
                "sub": "svc-worker",
                "scp": ["mcp:tools", "mcp:resources"],
            },
            tenant_claim="org_id",
        )
        self.assertEqual(
            ident_scp,
            {
                "tenant_id": "org-99",
                "actor_id": "svc-worker",
                "scopes": ["mcp:tools", "mcp:resources"],
            },
        )

    def test_missing_tenant_or_subject_raises_oauth_error(self) -> None:
        """Menolak klaim tanpa tenant_id atau sub dengan kode galat masing-masing."""
        with self.assertRaises(OAuthError) as ctx_tenant:
            identity_from_claims({"sub": "u-01", "scope": "read"})
        self.assertEqual(ctx_tenant.exception.code, "missing_tenant")

        with self.assertRaises(OAuthError) as ctx_sub:
            identity_from_claims({"tenant_id": "t-01", "scope": "read"})
        self.assertEqual(ctx_sub.exception.code, "missing_subject")


if __name__ == "__main__":
    unittest.main()

class TestCryptoHardening20261227(unittest.TestCase):
    """Regresi audit kripto internal 27 Des 2026."""
    def setUp(self):
        self.now = 1_700_000_000.0
        self.jwks = {"keys": [{"kty": "RSA", "kid": "k1", "n": _int_to_b64url(_MODULUS_N), "e": _int_to_b64url(_PUBLIC_E)}]}
        self.claims = {"iss": "https://auth.example.test", "aud": "https://mcp.example.test/api",
                       "sub": "u1", "tenant_id": "t1", "exp": self.now + 3600, "iat": self.now}
    def _v(self, **kw):
        return JwtValidator("https://auth.example.test", "https://mcp.example.test/api",
                            self.jwks, clock=lambda: self.now, **kw)
    def test_small_modulus_rejected_by_default(self):
        tok = _make_jwt({"alg": "RS256", "kid": "k1"}, self.claims)
        with self.assertRaises(OAuthError):
            self._v().validate(tok)  # default 2048 menolak fixture 511-bit
    def test_crit_typ_oversize_and_lifetime_rejected(self):
        v = self._v(min_rsa_bits=511)
        for hdr, cl in [({"alg":"RS256","kid":"k1","crit":["exp"]}, self.claims),
                        ({"alg":"RS256","kid":"k1","typ":"refresh"}, self.claims),
                        ({"alg":"RS256","kid":"k1"}, {**self.claims, "exp": self.now + 90000}),
                        ({"alg":"RS256","kid":"k1"}, {**self.claims, "iat": self.now + 9999})]:
            with self.assertRaises(OAuthError):
                v.validate(_make_jwt(hdr, cl))
        with self.assertRaises(OAuthError):
            v.validate("a" * 9000)
    def test_wildcard_scope_stripped(self):
        ident = identity_from_claims({**self.claims, "scope": "* bi.read"})
        self.assertEqual(ident["scopes"], ["bi.read"])
