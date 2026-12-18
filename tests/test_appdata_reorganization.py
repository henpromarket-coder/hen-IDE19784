#ao; test_appdata_reorganization.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from CONFIGURA_ import _resolver_pasta_appdata
from COMPARTILHADO_.APPDATA.estrutura import garantir_estrutura
from COMPARTILHADO_.APPDATA.gerenciador import GerenciadorAppData
from _MOTORES_.EXECUTAVEL.build_safety import (
    eh_gerador_chaves,
    filtrar_imports_administrativos,
)


class AppDataReorganizationTests(unittest.TestCase):
    def test_active_installations_keep_sandbox_and_production_separate(self):
        home = Path(tempfile.gettempdir()) / "hen-appdata-path-test"
        sandbox = Path(_resolver_pasta_appdata(str(home), congelado=False))
        production = Path(_resolver_pasta_appdata(str(home), congelado=True))

        self.assertEqual(sandbox.parent, production.parent)
        self.assertEqual(sandbox.name, "hen_basic_sandbox")
        self.assertEqual(production.name, "hen_basic")
        self.assertNotEqual(sandbox, production)

    def test_facade_exposes_canonical_directories_and_files(self):
        manager = GerenciadorAppData()
        root = Path(manager.raiz)

        for name in (
            "estado", "logs", "ia", "sac", "templates", "seguranca",
            "navegador",
        ):
            with self.subTest(directory=name):
                self.assertEqual(Path(getattr(manager, name)), root / name)
        self.assertEqual(
            Path(manager.tarefas_globais), root / "tarefas" / "tarefas.json"
        )
        self.assertEqual(
            Path(manager.github_config),
            root / "seguranca" / "github_config.json",
        )

    def test_migration_copies_legacy_files_and_preserves_all_sources(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-migration-") as tmp:
            roaming = Path(tmp) / "Roaming"
            root = roaming / "hen_basic_sandbox"
            root.mkdir(parents=True)
            old_github = roaming / "hen" / "github_config.json"
            old_github.parent.mkdir()
            old_github.write_text(
                json.dumps({"token": "not-a-real-token"}), encoding="utf-8"
            )

            legacy = {
                "layout.json": {"paineis": {"git": True}},
                "recentes.json": ["C:/projeto"],
                "sessao.json": {"abas": [], "projeto": ""},
                "sac_prompts.json": {"docstring": {"funcao": "prompt"}},
                "templates_projeto.json": {"versao": 2, "templates": []},
                "tarefas.json": [],
                "github_config.json": {"token": "root-source"},
                "configurar.json": {"ui": {"tema": "claro"}},
                "nucleo.json": {"nucleo": True},
            }
            for name, data in legacy.items():
                (root / name).write_text(json.dumps(data), encoding="utf-8")
            for name in ("hen.log", "hen_workers.log"):
                (root / name).write_text("diagnóstico antigo\n", encoding="utf-8")

            default_marker = root / "default" / "custom.json"
            default_marker.parent.mkdir()
            default_marker.write_text('{"user_data": true}', encoding="utf-8")
            (root / "scripts").mkdir()
            (root / "scripts" / "meu_script.py").write_text(
                "print('saved')", encoding="utf-8"
            )
            (root / "editor_states").mkdir()
            (root / "editor_states" / "state.json").write_text(
                '{"cursor": 7}', encoding="utf-8"
            )

            garantir_estrutura(str(root), str(Path(tmp) / "no-config-defaults"))

            migrations = {
                "layout.json": root / "estado" / "layout.json",
                "recentes.json": root / "estado" / "recentes.json",
                "sessao.json": root / "estado" / "sessao.json",
                "hen.log": root / "logs" / "hen.log",
                "hen_workers.log": root / "logs" / "hen_workers.log",
                "sac_prompts.json": root / "sac" / "sac_prompts.json",
                "templates_projeto.json": root / "templates" / "templates_projeto.json",
                "tarefas.json": root / "tarefas" / "tarefas.json",
                "github_config.json": root / "seguranca" / "github_config.json",
                "configurar.json": root / "configuracoes" / "configurar.json",
                "nucleo.json": root / "configuracoes" / "nucleo.json",
            }
            for source_name, destination in migrations.items():
                with self.subTest(source=source_name):
                    self.assertTrue(destination.is_file(), str(destination))
                    self.assertTrue((root / source_name).is_file())
                    self.assertEqual(
                        destination.read_bytes(), (root / source_name).read_bytes()
                    )

            self.assertTrue((root / "seguranca/github_config.json").is_file())
            self.assertTrue(old_github.is_file())
            self.assertTrue(default_marker.is_file())
            self.assertEqual(
                (root / "tarefas/meu_script.py").read_text(encoding="utf-8"),
                "print('saved')",
            )
            self.assertTrue((root / "scripts/meu_script.py").is_file())
            self.assertTrue((root / "estado_editor/state.json").is_file())
            self.assertTrue((root / "editor_states/state.json").is_file())

            for name in ("estado", "logs", "ia", "sac", "templates", "seguranca"):
                self.assertTrue((root / name).is_dir())

    def test_migration_is_idempotent_and_never_overwrites_conflicts(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-conflict-") as tmp:
            root = Path(tmp) / "hen_basic_sandbox"
            root.mkdir()
            old = root / "layout.json"
            old.write_text('{"legacy": true}', encoding="utf-8")
            destination = root / "estado" / "layout.json"
            destination.parent.mkdir()
            destination.write_text('{"user": "kept"}', encoding="utf-8")

            garantir_estrutura(str(root), str(Path(tmp) / "no-defaults"))
            old.write_text('{"legacy": "updated"}', encoding="utf-8")
            garantir_estrutura(str(root), str(Path(tmp) / "no-defaults"))

            self.assertEqual(
                json.loads(destination.read_text(encoding="utf-8")),
                {"user": "kept"},
            )
            self.assertEqual(
                json.loads(old.read_text(encoding="utf-8")),
                {"legacy": "updated"},
            )

    def test_legacy_nucleo_prompts_are_copied_to_sac_without_removal(self):
        with tempfile.TemporaryDirectory(prefix="hen-sac-migration-") as tmp:
            root = Path(tmp) / "hen_basic_sandbox"
            root.mkdir()
            old = root / "nucleo_prompts.json"
            old.write_text('{"docstring": {"funcao": "prompt"}}', encoding="utf-8")

            garantir_estrutura(str(root), str(Path(tmp) / "no-defaults"))

            destination = root / "sac" / "sac_prompts.json"
            self.assertTrue(destination.is_file())
            self.assertTrue(old.is_file())
            self.assertEqual(destination.read_bytes(), old.read_bytes())

    def test_invalid_destination_falls_back_to_valid_legacy_json(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-fallback-") as tmp:
            canonical = Path(tmp) / "estado" / "layout.json"
            canonical.parent.mkdir()
            canonical.write_text("{invalid", encoding="utf-8")
            legacy = Path(tmp) / "layout.json"
            legacy.write_text('{"saved": true}', encoding="utf-8")

            path = GerenciadorAppData().caminho_leitura(
                str(canonical), str(legacy), validar_json=True
            )
            self.assertEqual(Path(path), legacy)

    def test_facade_copies_external_legacy_file_without_overwriting_or_deleting(self):
        with tempfile.TemporaryDirectory(prefix="hein-appdata-copy-") as tmp:
            source = Path(tmp) / "legacy.json"
            destination = Path(tmp) / "ia" / "providers.json"
            source.write_text('{"providers": []}', encoding="utf-8")

            manager = GerenciadorAppData()
            result = manager.copiar_arquivo_legado(
                str(destination), str(source), validar_json=True
            )
            self.assertEqual(Path(result), destination)
            self.assertTrue(source.is_file())
            self.assertEqual(destination.read_bytes(), source.read_bytes())

            source.write_text('{"providers": ["new"]}', encoding="utf-8")
            result = manager.copiar_arquivo_legado(
                str(destination), str(source), validar_json=True
            )
            self.assertEqual(Path(result), destination)
            self.assertEqual(
                json.loads(destination.read_text(encoding="utf-8")),
                {"providers": []},
            )
            self.assertTrue(source.is_file())

    def test_default_cleanup_is_non_destructive(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-default-") as tmp:
            root = Path(tmp) / "appdata"
            marker = root / "default" / "user-note.txt"
            marker.parent.mkdir(parents=True)
            marker.write_text("keep", encoding="utf-8")

            garantir_estrutura(str(root), str(Path(tmp) / "no-defaults"))

            self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_profile_migration_writes_only_the_profile_file(self):
        from CONFIGURA_ import gerenciador_perfil

        with tempfile.TemporaryDirectory(prefix="hen-profile-migration-") as tmp:
            config_path = Path(tmp) / "configurar.json"
            profile_path = Path(tmp) / "perfil.json"
            original = json.dumps({
                "perfil": {"nome": "Example User", "email": "user@example.invalid"},
                "caminho_projetos": str(Path(tmp) / "projetos"),
                "ui": {"tema": "escuro"},
            }, ensure_ascii=False)
            config_path.write_text(original, encoding="utf-8")

            with (
                patch.object(gerenciador_perfil, "ARQUIVO_CONFIG", str(config_path)),
                patch.object(gerenciador_perfil, "ARQUIVO_PERFIL", str(profile_path)),
            ):
                profile = gerenciador_perfil.ler_perfil()

            self.assertEqual(config_path.read_text(encoding="utf-8"), original)
            self.assertTrue(profile_path.is_file())
            self.assertEqual(profile["nome"], "Example User")
            self.assertEqual(profile["email"], "user@example.invalid")

    def test_executable_builder_excludes_administrative_key_generator(self):
        self.assertTrue(eh_gerador_chaves(r"tools\gerador_chaves.py"))
        self.assertFalse(eh_gerador_chaves("src/gerador_chaves.pyc"))
        self.assertEqual(
            filtrar_imports_administrativos(
                ["safe_module", "gerador_chaves", "pkg.gerador_chaves"]
            ),
            ["safe_module"],
        )

        source = (
            Path(__file__).resolve().parents[1]
            / "_MOTORES_"
            / "EXECUTAVEL"
            / "exec_local"
            / "gerador_spec.py"
        ).read_text(encoding="utf-8")
        self.assertIn("excludes=['gerador_chaves']", source)
        self.assertIn("if not eh_gerador_chaves(arquivo)", source)
        self.assertIn("_data_cfg = [item for item in _data_cfg", source)
        self.assertIn("hiddenimports = [item for item in hiddenimports", source)


if __name__ == "__main__":
    unittest.main()
