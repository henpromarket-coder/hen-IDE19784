#ao; test_github_auth.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib
import json
import sys
import unittest
import types
from pathlib import Path
from unittest.mock import MagicMock, patch


_PACOTE_GITS = "_MOTORES_.GITS"
if _PACOTE_GITS not in sys.modules:
    pacote = types.ModuleType(_PACOTE_GITS)
    pacote.__path__ = [
        str(Path(__file__).resolve().parents[1] / "_MOTORES_" / "GITS")
    ]
    sys.modules[_PACOTE_GITS] = pacote

git_autentica = importlib.import_module(f"{_PACOTE_GITS}.git_autentica")


class _ConfigFalsa:
    login = "hen"
    nome = "Hen"

    def __init__(self):
        self.sessoes = []

    def registrar_sessao(self, token, login, nome):
        self.sessoes.append((token, login, nome))


class GithubAuthTests(unittest.TestCase):
    def _auth(self):
        auth = git_autentica.GerenciadorAuth()
        auth._device_code = "device-code-de-teste"
        return auth

    def test_post_form_does_not_log_device_code(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps({"ok": True}).encode()
        with (
            patch.object(git_autentica.urllib.request, "urlopen", return_value=response),
            patch.object(git_autentica, "log") as log_mock,
        ):
            resultado = git_autentica._post_form(
                "https://example.invalid/token",
                {"client_id": "client-id", "device_code": "nao-logar-este-codigo"},
            )

        chamadas_log = repr(log_mock.info.call_args_list)
        self.assertEqual(resultado, {"ok": True})
        self.assertNotIn("nao-logar-este-codigo", chamadas_log)
        self.assertIn("campos_enviados", chamadas_log)

    def test_failed_user_lookup_is_not_reported_as_connected(self):
        auth = self._auth()
        config = _ConfigFalsa()
        with (
            patch.object(
                git_autentica, "_post_form", return_value={"access_token": "token"}
            ),
            patch.object(git_autentica.GerenciadorAuth, "_buscar_usuario", return_value=None),
            patch.object(git_autentica, "config_github", return_value=config),
        ):
            resultado = auth.verificar_autenticacao()

        self.assertFalse(resultado)
        self.assertTrue(auth.erro_verificacao)
        self.assertEqual(config.sessoes, [])

    def test_confirmed_user_is_registered_and_connected(self):
        auth = self._auth()
        config = _ConfigFalsa()
        with (
            patch.object(
                git_autentica, "_post_form", return_value={"access_token": "token"}
            ),
            patch.object(
                git_autentica.GerenciadorAuth,
                "_buscar_usuario",
                return_value={"login": "hen", "name": "Hen"},
            ),
            patch.object(git_autentica, "config_github", return_value=config),
        ):
            resultado = auth.verificar_autenticacao()

        self.assertTrue(resultado)
        self.assertEqual(config.sessoes, [("token", "hen", "Hen")])

    def test_device_flow_requests_workflow_permission_for_release_files(self):
        self.assertIn("repo", git_autentica._ESCOPO.split(","))
        self.assertIn("workflow", git_autentica._ESCOPO.split(","))


if __name__ == "__main__":
    unittest.main()
