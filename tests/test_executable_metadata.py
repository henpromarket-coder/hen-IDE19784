#ao; test_executable_metadata.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import contextlib
import io
import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

try:
    import yaml
except ImportError:
    yaml = None

from _MOTORES_.EXECUTAVEL.release.gerador_workflow import gerar_workflow_release
from _MOTORES_.EXECUTAVEL.requirements import nomes_distribuicao_requisitos


class ExecutableMetadataTests(unittest.TestCase):
    @staticmethod
    def _salvar_release(raiz: Path, config: dict) -> Path:
        arquivo = raiz / ".hen" / "release" / "release.json"
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps(config), encoding="utf-8")
        return arquivo

    def _validar_etapa_publicar_release(
        self,
        workflow: str,
        token: str,
        repositorio: str | None = None,
    ) -> None:
        esperado = [
            "        with:",
            f"          token: {token}",
        ]
        if repositorio:
            esperado.append(f"          repository: \"{repositorio}\"")
        esperado.append('          files: "dist/app-teste.exe"')
        self.assertIn("\n".join(esperado), workflow)

        if yaml is None:
            return

        dados = yaml.safe_load(workflow)
        etapas = dados["jobs"]["build-windows"]["steps"]
        publicar = next(
            etapa for etapa in etapas if etapa["name"] == "Publicar release"
        )
        self.assertEqual(publicar["uses"], "softprops/action-gh-release@v2")
        esperado_with = {
            "token": token,
            "files": "dist/app-teste.exe",
        }
        if repositorio:
            esperado_with["repository"] = repositorio
        self.assertEqual(publicar["with"], esperado_with)
        self.assertNotIn("repository", publicar)

    def test_external_workflow_targets_public_repository_and_uses_secret(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            self._salvar_release(raiz, {"nome": "app-teste"})
            caminho = gerar_workflow_release(
                str(raiz),
                repositorio_externo="hen/public-app",
            )
            workflow = Path(caminho).read_text(encoding="utf-8")

        self.assertIn("repository: \"hen/public-app\"", workflow)
        self.assertIn("token: ${{ secrets.RELEASE_EXTERN_TOKEN }}", workflow)
        self.assertNotIn("token: ${{ secrets.GITHUB_TOKEN }}", workflow)
        self._validar_etapa_publicar_release(
            workflow,
            "${{ secrets.RELEASE_EXTERN_TOKEN }}",
            "hen/public-app",
        )

    def test_external_workflow_updates_public_readme_after_publishing_release(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            self._salvar_release(raiz, {"nome": "Meu Aplicativo"})
            caminho = gerar_workflow_release(
                str(raiz),
                repositorio_externo="hen/public-app",
            )
            workflow = Path(caminho).read_text(encoding="utf-8")
            updater = raiz / ".hen" / "release" / "atualizar_readme.py"
            codigo_updater = updater.read_text(encoding="utf-8")
            codigo_build = (
                raiz / ".hen" / "release" / "build_ci.py"
            ).read_text(encoding="utf-8")

        compile(codigo_updater, str(updater), "exec")
        self.assertIn('files: "dist/Meu-Aplicativo.exe"', workflow)
        self.assertIn(
            're.sub(r"[^A-Za-z0-9_.-]+", "-", nome_original)',
            codigo_build,
        )
        self.assertIn("HEN_RELEASE_TAG: ${{ github.ref_name }}", workflow)
        self.assertIn(
            'HEN_RELEASE_REPOSITORY: "hen/public-app"',
            workflow,
        )
        self.assertIn(
            'HEN_RELEASE_EXECUTABLE: "Meu-Aplicativo.exe"',
            workflow,
        )
        self.assertIn("secrets.RELEASE_EXTERN_TOKEN", workflow)
        self.assertIn("git -C .release-public commit", workflow)
        self.assertIn('git -C .release-public push origin "HEAD:$branch"', workflow)
        self.assertLess(
            workflow.index("- name: Publicar release"),
            workflow.index("- name: Checkout do README público"),
        )
        self.assertLess(
            workflow.index("- name: Checkout do README público"),
            workflow.index("- name: Atualizar e publicar links no README público"),
        )

        if yaml is not None:
            dados = yaml.safe_load(workflow)
            etapas = dados["jobs"]["build-windows"]["steps"]
            nomes = [etapa.get("name") for etapa in etapas]
            publicar = nomes.index("Publicar release")
            checkout = nomes.index("Checkout do README público")
            atualizar = nomes.index(
                "Atualizar e publicar links no README público"
            )
            self.assertLess(publicar, checkout)
            self.assertLess(checkout, atualizar)
            self.assertEqual(
                etapas[checkout]["with"]["repository"],
                "hen/public-app",
            )
            self.assertEqual(
                etapas[checkout]["with"]["token"],
                "${{ secrets.RELEASE_EXTERN_TOKEN }}",
            )
            self.assertEqual(
                etapas[atualizar]["env"]["HEN_RELEASE_EXECUTABLE"],
                "Meu-Aplicativo.exe",
            )

    def test_default_workflow_keeps_private_repository_release_behavior(self):
        with tempfile.TemporaryDirectory() as temporario:
            self._salvar_release(Path(temporario), {"nome": "app-teste"})
            caminho = gerar_workflow_release(
                temporario,
            )
            workflow = Path(caminho).read_text(encoding="utf-8")
            self.assertFalse(
                (Path(temporario) / ".hen" / "release" / "atualizar_readme.py").exists()
            )

        self.assertIn("token: ${{ secrets.GITHUB_TOKEN }}", workflow)
        self.assertNotIn("repository:", workflow)
        self.assertNotIn("Checkout do README público", workflow)
        self.assertNotIn("RELEASE_EXTERN_TOKEN", workflow)
        self._validar_etapa_publicar_release(
            workflow,
            "${{ secrets.GITHUB_TOKEN }}",
        )

    def test_external_workflow_rejects_invalid_repository_identifier(self):
        with tempfile.TemporaryDirectory() as temporario:
            self._salvar_release(Path(temporario), {"nome": "app-teste"})
            with self.assertRaises(ValueError):
                gerar_workflow_release(
                    temporario,
                    repositorio_externo="../private",
                )

    def test_extracts_distribution_names_from_pip_requirements(self):
        nomes = nomes_distribuicao_requisitos(
            [
                "PyMatting==1.1.15",
                "my-package[images]==2.0",
                "url-package @ https://example.invalid/pkg.whl",
                "-e git+https://example.invalid/repo.git#egg=editable-package",
                "--extra-index-url https://packages.invalid/simple",
                "# comentário",
                "pymatting==1.1.15",
            ]
        )

        self.assertEqual(
            nomes,
            ["editable-package", "my-package", "PyMatting", "url-package"],
        )

    def test_generated_ci_build_bundles_project_version_file(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            self._salvar_release(raiz, {"nome": "app-teste", "versao": "1.2.3"})
            (raiz / "VERSION").write_text("v1.2.3\n", encoding="utf-8")

            gerar_workflow_release(str(raiz))
            codigo_build = (
                raiz / ".hen" / "release" / "build_ci.py"
            ).read_text(encoding="utf-8")

        self.assertIn('version_file = ROOT / "VERSION"', codigo_build)
        self.assertIn('comando += ["--add-data", f"{version_file};."]', codigo_build)

    def test_release_script_copies_metadata_for_declared_dependencies(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            local_requisitos = raiz / ".hen" / "executavel" / "requirements.txt"
            local_requisitos.parent.mkdir(parents=True)
            local_requisitos.write_text("local-only-package==9.9\n", encoding="utf-8")
            self._salvar_release(
                raiz,
                {
                    "nome": "app-teste",
                    "requirements": ["PyMatting==1.1.15"],
                },
            )

            gerar_workflow_release(
                str(raiz),
            )

            arquivo_build = raiz / ".hen" / "release" / "build_ci.py"
            codigo = arquivo_build.read_text(encoding="utf-8")
            compile(codigo, str(arquivo_build), "exec")

            self.assertIn(
                "COPY_METADATA_PACKAGES = ['PyMatting']",
                codigo,
            )
            self.assertIn(
                'comando += ["--copy-metadata", pacote]',
                codigo,
            )
            self.assertIn(
                'CONFIG_PATH = ROOT / ".hen" / "release" / "release.json"',
                codigo,
            )
            self.assertNotIn(
                'CONFIG_PATH = ROOT / ".hen" / "executavel"',
                codigo,
            )
            self.assertIn(
                "PyMatting==1.1.15",
                (raiz / ".hen" / "release" / "requirements.txt").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertNotIn(
                "local-only-package",
                (raiz / ".hen" / "release" / "requirements.txt").read_text(
                    encoding="utf-8"
                ),
            )

    def test_ci_release_filters_key_generator_and_always_builds_standalone_exe(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            pasta_config = raiz / ".hen" / "release"
            pasta_config.mkdir(parents=True)
            (raiz / "main.py").write_text("print('app')\n", encoding="utf-8")
            (raiz / "gerador_chaves.py").write_text(
                "print('administrativo')\n", encoding="utf-8"
            )
            (raiz / "assets" / "nested").mkdir(parents=True)
            (raiz / "assets" / "ok.txt").write_text("ok", encoding="utf-8")
            (raiz / "assets" / "nested" / "gerador_chaves.py").write_text(
                "print('administrativo')\n", encoding="utf-8"
            )
            config = {
                "nome": "app-teste",
                "versao": "1.2.3",
                "ponto_entrada": "main.py",
                "onefile": False,
                "console": True,
                "add_data": [{"origem": "assets", "destino": "resources"}],
                "arquivos_extra": [
                    {"origem": "gerador_chaves.py", "destino": "."}
                ],
                "hidden_imports": [
                    "gerador_chaves",
                    "pacote.gerador_chaves",
                    "modulo_seguro",
                ],
                "collect_submodules": ["gerador_chaves", "pacote_seguro"],
                "collect_all": ["pacote.gerador_chaves", "recursos_seguros"],
            }
            (pasta_config / "release.json").write_text(
                json.dumps(config), encoding="utf-8"
            )
            workflow = gerar_workflow_release(str(raiz))
            script = pasta_config / "build_ci.py"
            comandos = []

            def executar_falso(comando, **_kwargs):
                comandos.append(comando)
                if "PyInstaller" in comando:
                    pasta_dist = Path(comando[comando.index("--distpath") + 1])
                    nome = comando[comando.index("--name") + 1]
                    pasta_dist.mkdir(parents=True, exist_ok=True)
                    (pasta_dist / f"{nome}.exe").write_bytes(b"fake exe")
                    return SimpleNamespace(returncode=0)
                return SimpleNamespace(returncode=1)

            with patch("subprocess.run", side_effect=executar_falso):
                runpy.run_path(str(script), run_name="__main__")

            comando_build = next(cmd for cmd in comandos if "PyInstaller" in cmd)
            self.assertIn("--onefile", comando_build)
            self.assertNotIn("--onedir", comando_build)
            self.assertIn(
                ["--exclude-module", "gerador_chaves"],
                [
                    comando_build[indice:indice + 2]
                    for indice, item in enumerate(comando_build[:-1])
                    if item == "--exclude-module"
                ],
            )
            self.assertEqual(
                [
                    comando_build[indice + 1]
                    for indice, item in enumerate(comando_build[:-1])
                    if item == "--hidden-import"
                ],
                ["modulo_seguro"],
            )
            self.assertEqual(
                [
                    comando_build[indice + 1]
                    for indice, item in enumerate(comando_build[:-1])
                    if item == "--collect-submodules"
                ],
                ["pacote_seguro"],
            )
            self.assertEqual(
                [
                    comando_build[indice + 1]
                    for indice, item in enumerate(comando_build[:-1])
                    if item == "--collect-all"
                ],
                ["recursos_seguros"],
            )
            dados = [
                comando_build[indice + 1]
                for indice, item in enumerate(comando_build[:-1])
                if item == "--add-data"
            ]
            self.assertEqual(len(dados), 1)
            self.assertIn("ok.txt", dados[0])
            self.assertNotIn("gerador_chaves.py", "\n".join(dados))
            self.assertTrue((raiz / "dist" / "app-teste.exe").is_file())
            self.assertIn('"dist/app-teste.exe"', Path(workflow).read_text(
                encoding="utf-8"
            ))

    def test_ci_release_rejects_key_generator_as_entry_point_before_pyinstaller(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            pasta_config = raiz / ".hen" / "release"
            pasta_config.mkdir(parents=True)
            entrada = raiz / "tools" / "gerador_chaves.py"
            entrada.parent.mkdir()
            entrada.write_text("print('administrativo')\n", encoding="utf-8")
            config = {
                "nome": "app-teste",
                "ponto_entrada": "tools/gerador_chaves.py",
                "onefile": True,
            }
            (pasta_config / "release.json").write_text(
                json.dumps(config), encoding="utf-8"
            )
            gerar_workflow_release(str(raiz))
            script = pasta_config / "build_ci.py"

            with patch("subprocess.run") as executar, contextlib.redirect_stderr(
                io.StringIO()
            ):
                with self.assertRaises(SystemExit):
                    runpy.run_path(str(script), run_name="__main__")

            executar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
