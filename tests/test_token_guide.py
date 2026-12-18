#ao; test_token_guide.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from unittest.mock import Mock, patch

try:
    from PySide6.QtGui import QDesktopServices
except ImportError:
    QDesktopServices = None


@unittest.skipUnless(QDesktopServices is not None, "PySide6 indisponível")
class TokenGuideTests(unittest.TestCase):
    class _Dialog:
        def __init__(self, resultado, eventos):
            self.resultado = resultado
            self._eventos = eventos

        def exec(self):
            self._eventos.append("dialog")

    def test_github_token_page_opens_only_after_guide_confirmation(self):
        from COMPARTILHADO_.UTILITARIOS.guia_token_github import (
            mostrar_guia_token_github,
        )

        eventos = []
        dialog = self._Dialog("abrir", eventos)
        with (
            patch(
                "COMPARTILHADO_.UTILITARIOS.hen_pou_pap.henPopup",
                return_value=dialog,
            ) as popup,
            patch.object(
                QDesktopServices,
                "openUrl",
                side_effect=lambda _url: eventos.append("browser"),
            ),
        ):
            resultado = mostrar_guia_token_github(
                escopos_ausentes=["workflow", "repo"]
            )

        texto = popup.call_args.args[1]
        self.assertEqual(resultado, "abrir")
        self.assertEqual(eventos, ["dialog", "browser"])
        self.assertIn("workflow", texto)
        self.assertIn("repo", texto)

    def test_cancel_does_not_open_github_token_page(self):
        from COMPARTILHADO_.UTILITARIOS.guia_token_github import (
            mostrar_guia_token_github,
        )

        eventos = []
        dialog = self._Dialog(None, eventos)
        with (
            patch(
                "COMPARTILHADO_.UTILITARIOS.hen_pou_pap.henPopup",
                return_value=dialog,
            ),
            patch.object(
                QDesktopServices,
                "openUrl",
                side_effect=lambda _url: eventos.append("browser"),
            ),
        ):
            resultado = mostrar_guia_token_github()

        self.assertIsNone(resultado)
        self.assertEqual(eventos, ["dialog"])

    def test_account_shortcut_runs_only_when_selected(self):
        from COMPARTILHADO_.UTILITARIOS.guia_token_github import (
            mostrar_guia_token_github,
        )

        dialog = self._Dialog("conta", [])
        abrir_conta = Mock()
        with patch(
            "COMPARTILHADO_.UTILITARIOS.hen_pou_pap.henPopup",
            return_value=dialog,
        ) as popup:
            mostrar_guia_token_github(abrir_conta=abrir_conta)

        self.assertIn(
            ("Ir para Git → Conta", "conta"),
            popup.call_args.kwargs["botoes"],
        )
        abrir_conta.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
