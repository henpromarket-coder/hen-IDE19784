#ao; test_executable_config.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path

from _MOTORES_.EXECUTAVEL.config import (
    garantir_config_release,
    ler_config_release_se_existir,
    ler_config_executavel_se_existir,
    nome_repo_externo_valido,
    obter_pasta_repo_externo,
    salvar_config_release,
    salvar_config_executavel,
    slug_repo_externo,
)


class ExecutableConfigVersionTests(unittest.TestCase):
    def test_version_file_prefills_missing_executable_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            (root / "VERSION").write_text("v2.4.6\n", encoding="utf-8")

            config = ler_config_executavel_se_existir(str(root))

            self.assertEqual(config["versao"], "2.4.6")
            self.assertFalse(config["release_externo"])
            self.assertFalse((root / ".hen" / "executavel" / "executavel.json").exists())

    def test_empty_saved_version_uses_root_version_and_computes_sibling_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            (root / "VERSION").write_text("V3.1.0\n", encoding="utf-8")
            config_file = root / ".hen" / "executavel" / "executavel.json"
            config_file.parent.mkdir(parents=True)
            config_file.write_text(
                json.dumps(
                    {
                        "versao": "",
                        "release_externo": True,
                        "repo_externo": "public-app",
                    }
                ),
                encoding="utf-8",
            )

            config = ler_config_executavel_se_existir(str(root))

            self.assertEqual(config["versao"], "3.1.0")
            self.assertEqual(
                config["pasta_repo_externo"],
                str(root.parent / "public-app-release"),
            )
            self.assertFalse((root.parent / "public-app-release").exists())

    def test_version_file_overrides_saved_version_and_invalid_file_uses_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            (root / "VERSION").write_text("v7.8.9\n", encoding="utf-8")
            config_file = root / ".hen" / "executavel" / "executavel.json"
            config_file.parent.mkdir(parents=True)
            config_file.write_text(
                json.dumps({"versao": "1.2.3"}),
                encoding="utf-8",
            )
            self.assertEqual(
                ler_config_executavel_se_existir(str(root))["versao"],
                "7.8.9",
            )

            (root / "VERSION").write_text("not-semver\n", encoding="utf-8")
            self.assertEqual(
                ler_config_executavel_se_existir(str(root))["versao"],
                "0.1.0",
            )

            config_file.write_text(json.dumps({"versao": ""}), encoding="utf-8")
            self.assertEqual(
                ler_config_executavel_se_existir(str(root))["versao"],
                "0.1.0",
            )

    def test_saving_both_modes_always_uses_version_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            (root / "VERSION").write_text("V0.1.6\n", encoding="utf-8")

            salvar_config_executavel(
                str(root),
                {
                    "nome": "Aplicativo",
                    "versao": "0.1.5",
                    "release_externo": True,
                    "repo_externo": "app-publico",
                },
            )
            salvar_config_release(
                str(root),
                {
                    "nome": "Aplicativo",
                    "versao": "0.1.5",
                    "requirements": [],
                    "release_externo": True,
                    "repo_externo": "app-publico",
                },
            )

            local = json.loads(
                (root / ".hen" / "executavel" / "executavel.json").read_text(
                    encoding="utf-8"
                )
            )
            release = json.loads(
                (root / ".hen" / "release" / "release.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(local["versao"], "0.1.6")
            self.assertEqual(release["versao"], "0.1.6")
            self.assertEqual(
                local["pasta_repo_externo"],
                str(root.parent / "app-publico-release"),
            )
            self.assertEqual(
                release["pasta_repo_externo"],
                str(root.parent / "app-publico-release"),
            )

    def test_external_repository_slug_is_valid_and_normalized(self):
        slug = slug_repo_externo("Meu Aplicativo: edição São Paulo")
        self.assertEqual(slug, "meu-aplicativo-edicao-sao-paulo")
        self.assertTrue(nome_repo_externo_valido(slug))
        self.assertEqual(slug_repo_externo("!!!"), "app")

    def test_sibling_path_rejects_path_traversal_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            self.assertEqual(obter_pasta_repo_externo(str(root), "../private"), "")
            self.assertEqual(
                Path(obter_pasta_repo_externo(str(root), "public-app")).name,
                "public-app-release",
            )

    def test_release_initialization_copies_only_lightweight_local_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            local_dir = root / ".hen" / "executavel"
            local_dir.mkdir(parents=True)
            (root / "VERSION").write_text("v2.3.4\n", encoding="utf-8")
            (local_dir / "requirements.txt").write_text(
                "requests==2.32.0\n", encoding="utf-8"
            )
            (local_dir / "executavel.json").write_text(
                json.dumps(
                    {
                        "nome": "Desktop App",
                        "versao": "2.3.4",
                        "ponto_entrada": "src/main.py",
                        "icone": "assets/app.ico",
                        "hidden_imports": ["plugin_runtime"],
                        "requirements_extra": ["dynamic-plugin==1.0"],
                        "add_data": [{"origem": "large-assets", "destino": "assets"}],
                        "arquivos_extra": [
                            {"origem": "large-assets", "destino": "assets"}
                        ],
                        "collect_all": ["large-package"],
                    }
                ),
                encoding="utf-8",
            )

            release = garantir_config_release(str(root))
            release_path = root / ".hen" / "release" / "release.json"
            saved = json.loads(release_path.read_text(encoding="utf-8"))

            self.assertEqual(release["nome"], "Desktop App")
            self.assertEqual(saved["versao"], "2.3.4")
            self.assertEqual(saved["ponto_entrada"], "src/main.py")
            self.assertEqual(saved["icone"], "assets/app.ico")
            self.assertEqual(saved["hidden_imports"], ["plugin_runtime"])
            self.assertEqual(saved["requirements"], ["requests==2.32.0"])
            self.assertEqual(saved["add_data"], [])
            self.assertNotIn("arquivos_extra", saved)
            self.assertNotIn("collect_all", saved)
            self.assertTrue(
                (release_path.parent / "requirements.txt").is_file()
            )
            self.assertEqual(
                json.loads((local_dir / "executavel.json").read_text(encoding="utf-8"))[
                    "add_data"
                ],
                [{"origem": "large-assets", "destino": "assets"}],
            )

    def test_release_reader_never_falls_back_to_local_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            local = root / ".hen" / "executavel" / "executavel.json"
            local.parent.mkdir(parents=True)
            local.write_text(
                json.dumps({"nome": "Local Name", "requirements_extra": ["local-only"]}),
                encoding="utf-8",
            )

            release = ler_config_release_se_existir(str(root))

            self.assertEqual(release["nome"], "project")
            self.assertEqual(release["requirements"], [])
            self.assertFalse(
                (root / ".hen" / "release" / "release.json").exists()
            )

    def test_saving_release_keeps_requirements_in_its_own_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            root.mkdir()
            local_dir = root / ".hen" / "executavel"
            local_dir.mkdir(parents=True)
            (local_dir / "requirements.txt").write_text(
                "local-package==1.0\n", encoding="utf-8"
            )

            saved_path = Path(
                salvar_config_release(
                    str(root),
                    {"nome": "project", "requirements": ["release-package==2.0"]},
                )
            )

            self.assertEqual(
                saved_path,
                root / ".hen" / "release" / "release.json",
            )
            self.assertEqual(
                (saved_path.parent / "requirements.txt").read_text(encoding="utf-8"),
                "release-package==2.0\n",
            )
            self.assertEqual(
                (local_dir / "requirements.txt").read_text(encoding="utf-8"),
                "local-package==1.0\n",
            )


if __name__ == "__main__":
    unittest.main()
