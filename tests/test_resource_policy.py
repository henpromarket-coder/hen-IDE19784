#ao; test_resource_policy.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from _MOTORES_.EXECUTAVEL.resource_policy import confirmar_inclusao_manual


class ManualResourcePolicyTests(unittest.TestCase):
    def test_small_unignored_item_does_not_require_confirmation(self):
        with tempfile.TemporaryDirectory() as temporary:
            item = Path(temporary) / "asset.txt"
            item.write_text("small", encoding="utf-8")
            confirmar = Mock(return_value=False)

            incluir, tamanho = confirmar_inclusao_manual(
                item,
                ignorado=False,
                confirmar=confirmar,
                limite=20,
            )

        self.assertTrue(incluir)
        self.assertEqual(tamanho, 5)
        confirmar.assert_not_called()

    def test_ignored_item_can_be_included_only_after_confirmation(self):
        with tempfile.TemporaryDirectory() as temporary:
            item = Path(temporary) / "ignored.txt"
            item.write_text("x", encoding="utf-8")
            confirmar = Mock(return_value=True)

            incluir, _ = confirmar_inclusao_manual(
                item,
                ignorado=True,
                confirmar=confirmar,
            )

        self.assertTrue(incluir)
        self.assertEqual(confirmar.call_args.args[0], ["coberto por uma regra de ignore"])

    def test_large_item_can_be_cancelled_without_being_included(self):
        with tempfile.TemporaryDirectory() as temporary:
            item = Path(temporary) / "large.bin"
            limite = 1024 * 1024
            with item.open("wb") as arquivo:
                arquivo.truncate(limite + 1)
            confirmar = Mock(return_value=False)

            incluir, tamanho = confirmar_inclusao_manual(
                item,
                ignorado=False,
                confirmar=confirmar,
                limite=limite,
            )

        self.assertFalse(incluir)
        self.assertEqual(tamanho, 1024 * 1024 + 1)
        self.assertEqual(confirmar.call_args.args[0], ["maior que 1 MB"])


if __name__ == "__main__":
    unittest.main()
