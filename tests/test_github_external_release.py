#ao; test_github_external_release.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import base64
import importlib
import json
import sys
import unittest
from types import SimpleNamespace
from pathlib import Path
import types
from unittest.mock import patch
from unittest.mock import MagicMock

try:
    from nacl.public import PrivateKey, SealedBox
except ImportError:
    PrivateKey = SealedBox = None

_PACOTE_GITS = "_MOTORES_.GITS"
if _PACOTE_GITS not in sys.modules:
    pacote = types.ModuleType(_PACOTE_GITS)
    pacote.__path__ = [
        str(Path(__file__).resolve().parents[1] / "_MOTORES_" / "GITS")
    ]
    sys.modules[_PACOTE_GITS] = pacote

git_api = importlib.import_module(f"{_PACOTE_GITS}.git_api")
GitHubAPI = git_api.GitHubAPI


class GitHubExternalReleaseApiTests(unittest.TestCase):
    def test_missing_public_repository_is_created_without_normalizing_its_name(self):
        api = GitHubAPI()
        api.ultimo_status_http = 404
        created = {
            "name": "Public-App",
            "private": False,
            "owner": {"login": "hen"},
            "clone_url": "https://github.com/hen/Public-App.git",
        }
        with (
            patch.object(
                git_api,
                "config_github",
                return_value=SimpleNamespace(login="hen", token="test-token"),
            ),
            patch.object(api, "_get", return_value=None) as get,
            patch.object(api, "_post", return_value=created) as post,
        ):
            api.ultimo_status_http = 404
            resultado = api.garantir_repositorio_publico("Public-App")

        self.assertEqual(resultado, created)
        get.assert_called_once_with("/repos/hen/Public-App")
        post.assert_called_once_with(
            "/user/repos",
            {
                "name": "Public-App",
                "description": "",
                "private": False,
                "auto_init": False,
            },
        )

    def test_existing_private_repository_is_rejected(self):
        api = GitHubAPI()
        private = {
            "name": "app",
            "private": True,
            "owner": {"login": "hen"},
        }
        with (
            patch(
                f"{git_api.__name__}.config_github",
                return_value=SimpleNamespace(login="hen", token="test-token"),
            ),
            patch.object(api, "_get", return_value=private),
            patch.object(api, "_post") as post,
        ):
            with self.assertRaisesRegex(RuntimeError, "privado"):
                api.garantir_repositorio_publico("app")
        post.assert_not_called()

    @unittest.skipUnless(PrivateKey is not None, "PyNaCl indisponível")
    def test_secret_is_encrypted_with_the_repository_public_key(self):
        api = GitHubAPI()
        private_key = PrivateKey.generate()
        public_key = base64.b64encode(bytes(private_key.public_key)).decode("ascii")
        payloads = []

        def guardar_secret(endpoint, payload):
            payloads.append((endpoint, payload))
            return {}

        with (
            patch(
                f"{git_api.__name__}.config_github",
                return_value=SimpleNamespace(
                    login="hen",
                    token="token-value-that-must-not-leak",
                ),
            ),
            patch.object(
                api,
                "_get",
                return_value={"key": public_key, "key_id": "key-id"},
            ) as get,
            patch.object(api, "_put", side_effect=guardar_secret),
        ):
            self.assertTrue(
                api.configurar_secret_release_externo("hen", "private-code")
            )

        endpoint, payload = payloads[0]
        self.assertEqual(
            endpoint,
            "/repos/hen/private-code/actions/secrets/RELEASE_EXTERN_TOKEN",
        )
        self.assertEqual(payload["key_id"], "key-id")
        self.assertNotIn("token-value-that-must-not-leak", repr(payload))
        decifrado = SealedBox(private_key).decrypt(
            base64.b64decode(payload["encrypted_value"])
        )
        self.assertEqual(decifrado, b"token-value-that-must-not-leak")
        get.assert_called_once_with(
            "/repos/hen/private-code/actions/secrets/public-key"
        )

    def test_scope_validation_requires_repo_and_workflow(self):
        api = GitHubAPI()

        def buscar_usuario(_endpoint):
            api.ultimo_scopes = {"repo"}
            api.ultimo_status_http = 200
            return {"login": "hen"}

        with patch.object(api, "_get", side_effect=buscar_usuario):
            with self.assertRaisesRegex(RuntimeError, "workflow"):
                api.validar_scopes({"repo", "workflow"})

    def test_scope_validation_reads_github_oauth_scope_header(self):
        api = GitHubAPI()
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.headers = {"X-OAuth-Scopes": "repo, workflow"}
        response.read.return_value = json.dumps({"login": "hen"}).encode()
        with (
            patch(
                f"{git_api.__name__}.config_github",
                return_value=SimpleNamespace(login="hen", token="test-token"),
            ),
            patch.object(git_api.urllib.request, "urlopen", return_value=response),
        ):
            self.assertTrue(api.validar_scopes({"repo", "workflow"}))

    def test_scope_preflight_returns_the_exact_missing_permissions(self):
        api = GitHubAPI()

        def buscar_usuario(_endpoint):
            api.ultimo_scopes = {"repo", "read:user"}
            api.ultimo_status_http = 200
            return {"login": "hen"}

        with patch.object(api, "_get", side_effect=buscar_usuario):
            self.assertEqual(
                api.escopos_ausentes(["repo", "workflow"]),
                ["workflow"],
            )

    def test_scope_preflight_reports_all_required_permissions_when_header_is_absent(self):
        api = GitHubAPI()

        def buscar_usuario(_endpoint):
            api.ultimo_scopes = None
            api.ultimo_status_http = 200
            return {"login": "hen"}

        with patch.object(api, "_get", side_effect=buscar_usuario):
            self.assertEqual(
                api.escopos_ausentes(["workflow", "repo"]),
                ["repo", "workflow"],
            )

    def test_invalid_repository_names_are_rejected_before_api_calls(self):
        api = GitHubAPI()
        with (
            patch(
                f"{git_api.__name__}.config_github",
                return_value=SimpleNamespace(login="hen", token="test-token"),
            ),
            patch.object(api, "_get") as get,
        ):
            with self.assertRaises(ValueError):
                api.garantir_repositorio_publico("../private")
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
