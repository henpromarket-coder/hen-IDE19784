#ao; test_appdata_defaults.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import PropertyMock, patch

from CONFIGURA_ import PASTA_VENV_HEN
from COMPARTILHADO_.APPDATA.estrutura import garantir_estrutura
from COMPARTILHADO_.APPDATA.gerenciador import GerenciadorAppData


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_ROOT = PROJECT_ROOT / "CONFIGURA_"


class AppDataDefaultsTests(unittest.TestCase):
    def test_bundled_themes_and_dictionaries_seed_user_data(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-test-") as tmp:
            appdata = Path(tmp)
            garantir_estrutura(str(appdata), str(CONFIG_ROOT))

            for relative in (
                Path("temas/tema_padrao.json"),
                Path("temas/acai.json"),
                Path("dicionarios/pt_BR_basico.txt"),
                Path("dicionarios/tech_whitelist.txt"),
            ):
                with self.subTest(relative=relative):
                    user_file = appdata / relative
                    self.assertTrue(user_file.is_file(), str(user_file))

            self.assertEqual(
                (appdata / "temas/tema_padrao.json").read_bytes(),
                (CONFIG_ROOT / "defaults/temas/tema_padrao.json").read_bytes(),
            )

    def test_restore_theme_uses_bundled_defaults_path(self):
        gerenciador = GerenciadorAppData()
        gerenciador._pasta_configura = str(CONFIG_ROOT)

        origem = Path(gerenciador._resolver_origem_restore("tema"))
        self.assertEqual(
            origem,
            CONFIG_ROOT / "defaults/temas/tema_padrao.json",
        )
        self.assertTrue(origem.is_file())

    def test_restore_config_uses_and_copies_bundled_default(self):
        from COMPARTILHADO_.APPDATA import gerenciador as modulo_gerenciador

        gerenciador = GerenciadorAppData()
        gerenciador._pasta_configura = str(CONFIG_ROOT)
        origem = Path(gerenciador._resolver_origem_restore("configurar"))
        self.assertEqual(origem, CONFIG_ROOT / "defaults" / "configurar.json")
        self.assertTrue(origem.is_file())

        with tempfile.TemporaryDirectory(prefix="hen-config-restore-") as tmp:
            with patch.object(modulo_gerenciador, "PASTA_APPDATA", tmp):
                self.assertTrue(gerenciador.restaurar_padrao("configurar"))
            destino = Path(tmp) / "configuracoes" / "configurar.json"
            dados = json.loads(destino.read_text(encoding="utf-8"))
            self.assertNotIn("traducao_ativa", dados)

    def test_shared_venv_path_uses_configured_path(self):
        self.assertEqual(GerenciadorAppData().venv_compartilhada, PASTA_VENV_HEN)

    def test_navigator_directory_is_created_and_exposed(self):
        with tempfile.TemporaryDirectory(prefix="hen-appdata-browser-") as tmp:
            garantir_estrutura(tmp, str(CONFIG_ROOT))
            self.assertTrue((Path(tmp) / "navegador").is_dir())

        from CONFIGURA_ import PASTA_NAVEGADOR

        self.assertEqual(GerenciadorAppData().navegador, PASTA_NAVEGADOR)
        self.assertEqual(
            Path(GerenciadorAppData().navegador),
            Path(GerenciadorAppData().raiz) / "navegador",
        )

    def test_shared_venv_inventory_reads_distribution_names(self):
        with tempfile.TemporaryDirectory(prefix="hen-shared-venv-test-") as tmp:
            metadata = (
                Path(tmp)
                / "Lib"
                / "site-packages"
                / "sounddevice-0.5.5.dist-info"
                / "METADATA"
            )
            metadata.parent.mkdir(parents=True)
            metadata.write_text(
                "Metadata-Version: 2.1\nName: sounddevice\nVersion: 0.5.5\n",
                encoding="utf-8",
            )

            with patch.object(
                GerenciadorAppData,
                "venv_compartilhada",
                new_callable=PropertyMock,
                return_value=tmp,
            ):
                instalados = GerenciadorAppData().pacotes_venv_instalados()

        self.assertIn("sounddevice", instalados)

    def test_shared_venv_command_checks_all_packages_and_skips_pip_options(self):
        gerenciador = GerenciadorAppData()
        self.assertTrue(
            gerenciador.comando_venv_instalado(
                "numpy==2.4.6 sounddevice==0.5.5",
                {"numpy", "sounddevice"},
            )
        )
        self.assertFalse(
            gerenciador.comando_venv_instalado(
                "numpy sounddevice",
                {"numpy"},
            )
        )
        self.assertTrue(
            gerenciador.comando_venv_instalado(
                "torch --index-url https://download.pytorch.org/whl/cpu",
                {"torch"},
            )
        )


if __name__ == "__main__":
    unittest.main()
