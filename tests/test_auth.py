"""Unit test untuk modul auth.py."""

from __future__ import annotations

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "src"))

from dataclasses import FrozenInstanceError
import hashlib
import unittest
from unittest.mock import patch

from rusaai_bi_mcp import auth
from rusaai_bi_mcp.auth import AuthIdentity, TokenStore, hash_token, require_scope


def _extract_strings(obj: object, _seen: set[int] | None = None) -> list[str]:
    """Mengumpulkan semua nilai string di dalam objek secara rekursif untuk inspeksi."""
    if _seen is None:
        _seen = set()
    obj_id = id(obj)
    if obj_id in _seen:
        return []
    _seen.add(obj_id)

    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        result: list[str] = []
        for k, v in obj.items():
            result.extend(_extract_strings(k, _seen))
            result.extend(_extract_strings(v, _seen))
        return result
    if isinstance(obj, (tuple, list, set, frozenset)):
        result = []
        for item in obj:
            result.extend(_extract_strings(item, _seen))
        return result
    if hasattr(obj, "__dict__"):
        return _extract_strings(vars(obj), _seen)
    return []


class TestHashToken(unittest.TestCase):
    """Pengujian fungsi hash_token."""

    def test_hash_token_sha256_hex_valid(self) -> None:
        """Token valid menghasilkan SHA-256 hex 64 karakter huruf kecil."""
        sample = "rusa-secret-token-2026"
        expected = hashlib.sha256(sample.encode("utf-8")).hexdigest()
        actual = hash_token(sample)
        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 64)
        self.assertEqual(actual, actual.lower())

    def test_hash_token_rejects_empty_and_non_str(self) -> None:
        """Token kosong, spasi saja, atau bukan str memicu ValueError('token_required')."""
        invalid_inputs: list[object] = ["", "   ", "\t\n", None, 12345, b"bytes-token"]
        for invalid in invalid_inputs:
            with self.subTest(invalid_type=type(invalid).__name__):
                with self.assertRaisesRegex(ValueError, "^token_required$"):
                    hash_token(invalid)  # type: ignore[arg-type]


class TestAuthIdentityAndTokenStore(unittest.TestCase):
    """Pengujian AuthIdentity dan TokenStore."""

    def setUp(self) -> None:
        """Menyiapkan identitas dan penyimpanan token untuk pengujian."""
        self.raw_token_admin = "tok_admin_9f8e7d6c"
        self.raw_token_reader = "tok_reader_1a2b3c4d"
        self.raw_token_analyst = "tok_analyst_5e6f7a8b"

        self.identity_admin = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-admin",
            scopes=("*",),
        )
        self.identity_reader = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-reader",
            scopes=("bi:read", "kpi:view"),
        )
        self.identity_analyst = AuthIdentity(
            tenant_id="tenant-02",
            actor_id="actor-analyst",
            scopes=("bi:read", "bi:export"),
        )
        self.store = TokenStore.from_plain_tokens(
            {
                self.raw_token_admin: self.identity_admin,
                self.raw_token_reader: self.identity_reader,
                self.raw_token_analyst: self.identity_analyst,
            }
        )

    def test_auth_identity_is_frozen(self) -> None:
        """AuthIdentity tidak dapat dimodifikasi setelah dibuat."""
        with self.assertRaises(FrozenInstanceError):
            self.identity_reader.tenant_id = "tenant-lain"  # type: ignore[misc]

    def test_authenticate_valid_bearer_token(self) -> None:
        """Header Bearer dengan token valid mengembalikan identitas yang sesuai."""
        result = self.store.authenticate(f"Bearer {self.raw_token_reader}")
        self.assertEqual(result, self.identity_reader)

    def test_authenticate_case_insensitive_bearer_scheme(self) -> None:
        """Skema bearer huruf kecil maupun campuran tetap lolos."""
        self.assertEqual(
            self.store.authenticate(f"bearer {self.raw_token_reader}"),
            self.identity_reader,
        )
        self.assertEqual(
            self.store.authenticate(f"BEARER {self.raw_token_reader}"),
            self.identity_reader,
        )
        self.assertEqual(
            self.store.authenticate(f"BeArEr {self.raw_token_reader}"),
            self.identity_reader,
        )

    def test_authenticate_rejects_wrong_token_and_malformed_headers(self) -> None:
        """Token salah, None, atau format header rusak mengembalikan None."""
        bad_headers: list[str | None] = [
            None,
            "",
            "Bearer",
            "Bearer ",
            f"Bearer  {self.raw_token_reader}",
            f" Bearer {self.raw_token_reader}",
            f"Bearer {self.raw_token_reader} ",
            f"Bearer {self.raw_token_reader} extra",
            f"Bearer\t{self.raw_token_reader}",
            f"Bearer {self.raw_token_reader}\n",
            f"Basic {self.raw_token_reader}",
            "Bearer token_tidak_dikenal_sama_sekali",
        ]
        for header in bad_headers:
            with self.subTest(header_case=header is None):
                self.assertIsNone(self.store.authenticate(header))

    def test_authenticate_checks_all_entries_without_early_exit(self) -> None:
        """Pencocokan hash memeriksa seluruh entri tanpa berhenti lebih awal."""
        calls = 0
        real_compare = auth.hmac.compare_digest

        def counting_compare(a: str, b: str) -> bool:
            nonlocal calls
            calls += 1
            return real_compare(a, b)

        with patch.object(auth.hmac, "compare_digest", side_effect=counting_compare):
            matched = self.store.authenticate(f"Bearer {self.raw_token_admin}")

        self.assertEqual(matched, self.identity_admin)
        self.assertEqual(calls, 3)

    def test_raw_token_not_stored_in_repr_or_attributes(self) -> None:
        """Token mentah tidak pernah tersimpan di repr maupun atribut internal store."""
        raw_tokens = (
            self.raw_token_admin,
            self.raw_token_reader,
            self.raw_token_analyst,
        )
        store_repr = repr(self.store)
        all_strings = _extract_strings(self.store)

        for raw in raw_tokens:
            self.assertNotIn(raw, store_repr)
            for value in all_strings:
                self.assertNotIn(raw, value)

    def test_constructor_rejects_invalid_hash_and_empty_tenant(self) -> None:
        """Konstruktor menolak hash bukan 64 hex huruf kecil dan tenant_id kosong."""
        valid_hash = hash_token("valid-secret")

        invalid_hashes = [
            "",
            "a" * 63,
            "a" * 65,
            "A" * 64,
            "g" * 64,
            "0" * 63 + " ",
        ]
        for bad_hash in invalid_hashes:
            with self.subTest(bad_hash_len=len(bad_hash)):
                with self.assertRaises(ValueError):
                    TokenStore({bad_hash: self.identity_reader})

        for bad_tenant in ("", "   "):
            with self.subTest(bad_tenant=repr(bad_tenant)):
                bad_identity = AuthIdentity(
                    tenant_id=bad_tenant,
                    actor_id="actor-x",
                    scopes=("bi:read",),
                )
                with self.assertRaises(ValueError):
                    TokenStore({valid_hash: bad_identity})


class TestRequireScope(unittest.TestCase):
    """Pengujian fungsi require_scope."""

    def test_require_scope_allows_exact_match(self) -> None:
        """Scope yang ada secara persis pada identitas diizinkan."""
        identity = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-1",
            scopes=("bi:read", "kpi:view"),
        )
        self.assertIsNone(require_scope(identity, "bi:read"))
        self.assertIsNone(require_scope(identity, "kpi:view"))

    def test_require_scope_allows_wildcard(self) -> None:
        """Identitas dengan scope wildcard '*' lolos untuk scope apa pun."""
        identity = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-admin",
            scopes=("*",),
        )
        self.assertIsNone(require_scope(identity, "bi:write"))
        self.assertIsNone(require_scope(identity, "billing:manage"))

    def test_require_scope_denies_missing_scope(self) -> None:
        """Scope yang tidak dimiliki tanpa wildcard memicu PermissionError('scope_denied')."""
        identity = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-1",
            scopes=("bi:read",),
        )
        with self.assertRaisesRegex(PermissionError, "^scope_denied$"):
            require_scope(identity, "bi:write")

        empty_identity = AuthIdentity(
            tenant_id="tenant-01",
            actor_id="actor-2",
            scopes=(),
        )
        with self.assertRaisesRegex(PermissionError, "^scope_denied$"):
            require_scope(empty_identity, "bi:read")


if __name__ == "__main__":
    unittest.main()