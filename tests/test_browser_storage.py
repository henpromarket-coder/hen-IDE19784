#ao; test_browser_storage.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path

from _MOTORES_.NAVEGADOR.storage import (
    NavegadorStorage,
    carregar_buscador_padrao,
    resolver_caminho_banco,
)


class NavegadorStorageTests(unittest.TestCase):
    def test_legacy_database_is_copied_to_canonical_name_without_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            legado = raiz / "navegador.sqlite3"
            legado.write_bytes(b"legacy database")

            atual = resolver_caminho_banco(raiz)

            self.assertEqual(atual.name, "hen-nave.sqlite3")
            self.assertEqual(atual.read_bytes(), b"legacy database")
            self.assertTrue(legado.is_file())

    def test_favorites_are_persistent_and_http_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "navegador.sqlite3"
            storage = NavegadorStorage(db)
            self.assertTrue(
                storage.add_favorite("https://example.com", "Example")
            )
            self.assertFalse(storage.add_favorite("javascript:alert(1)"))
            storage.close()

            reopened = NavegadorStorage(db)
            self.assertTrue(reopened.is_favorite("https://example.com"))
            self.assertEqual(reopened.get_favorites()[0]["title"], "Example")
            reopened.close()

    def test_history_and_session_keep_only_valid_http_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = NavegadorStorage(Path(tmp) / "browser.sqlite3")
            self.assertTrue(storage.record_visit("https://example.com", "Example"))
            self.assertFalse(storage.record_visit("file:///secret"))
            storage.save_session(
                ["https://example.com", "javascript:alert(1)", "https://example.com"]
            )

            self.assertEqual(
                [entry["url"] for entry in storage.recent_unique()],
                ["https://example.com"],
            )
            self.assertEqual(storage.load_session(), ["https://example.com"])
            storage.close()

    def test_private_navigation_can_skip_history_while_favorites_remain_shared(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = NavegadorStorage(Path(tmp) / "browser.sqlite3")
            storage.add_favorite("https://example.com", "Example")
            # A private view deliberately does not call record_visit/save_session.
            self.assertTrue(storage.get_favorites())
            self.assertEqual(storage.recent_unique(), [])
            self.assertEqual(storage.load_session(), [])
            storage.close()

    def test_default_search_engine_is_persistent_and_rejects_unknown_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = resolver_caminho_banco(tmp)
            storage = NavegadorStorage(db)
            self.assertEqual(storage.get_default_search_engine(), "Google")
            self.assertTrue(storage.set_default_search_engine("Brave"))
            self.assertFalse(storage.set_default_search_engine("Unknown"))
            storage.close()

            reopened = NavegadorStorage(db)
            self.assertEqual(reopened.get_default_search_engine(), "Brave")
            self.assertEqual(carregar_buscador_padrao(tmp), "Brave")
            reopened.close()


if __name__ == "__main__":
    unittest.main()
