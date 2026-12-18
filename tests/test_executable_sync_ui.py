#ao; test_executable_sync_ui.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import tempfile
import unittest
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest.mock import Mock

try:
    from _MOTORES_.EXECUTAVEL import executavel_explorer, painel_executavel
except ImportError:
    executavel_explorer = None
    painel_executavel = None


class _LineEdit:
    def __init__(self, text=""):
        self._text = text
        self._signals_blocked = False
        self.read_only = False
        self.tooltip = ""
        self.minimum_height = 0

    def text(self):
        return self._text

    def setText(self, text):
        self._text = str(text)

    def blockSignals(self, blocked):
        previous = self._signals_blocked
        self._signals_blocked = blocked
        return previous

    def setReadOnly(self, value):
        self.read_only = value

    def setToolTip(self, text):
        self.tooltip = text

    def setMinimumHeight(self, height):
        self.minimum_height = height


class _CheckBox:
    def __init__(self, checked):
        self._checked = checked

    def isChecked(self):
        return self._checked


class ExecutableSyncUiTests(unittest.TestCase):
    def setUp(self):
        if painel_executavel is None or executavel_explorer is None:
            self.skipTest("PySide6 indisponível")

    def test_version_field_is_read_only_with_required_tooltip_and_height(self):
        field = _LineEdit()

        painel_executavel.configurar_campo_versao(field)

        self.assertTrue(field.read_only)
        self.assertEqual(
            field.tooltip,
            "Sincronizado automaticamente com o arquivo VERSION do projeto",
        )
        self.assertEqual(field.minimum_height, 30)

    def test_update_saves_name_version_external_slug_and_sibling_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "private-code"
            root.mkdir()
            (root / "VERSION").write_text("v0.1.6\n", encoding="utf-8")
            release_path = root / ".hen" / "release" / "release.json"
            release_path.parent.mkdir(parents=True)
            release_path.write_text(
                json.dumps(
                    {
                        "nome": "Antigo",
                        "versao": "0.1.5",
                        "ponto_entrada": "main.py",
                        "requirements": ["requests==2.0"],
                        "release_externo": True,
                        "repo_externo": "antigo",
                    }
                ),
                encoding="utf-8",
            )

            painel = SimpleNamespace(
                _projeto=str(root),
                _modo="release",
                _nome=_LineEdit("Meu Aplicativo"),
                _versao=_LineEdit("0.1.5"),
                _entrada=_LineEdit("main.py"),
                _icone=_LineEdit(""),
                _chk_release_externo=_CheckBox(True),
                _repo_externo=_LineEdit("antigo"),
                _pasta_repo_externo=SimpleNamespace(setText=Mock()),
                _repo_externo_automatico=True,
                _status=SimpleNamespace(setText=Mock()),
                _atualizar_campos_release_externo=Mock(),
                _atualizar_status_gitignore=Mock(),
            )
            painel._definir_repo_externo_automatico = MethodType(
                painel_executavel.PainelExecutavel
                ._definir_repo_externo_automatico,
                painel,
            )
            painel._atualizar_caminho_release_externo = MethodType(
                painel_executavel.PainelExecutavel
                ._atualizar_caminho_release_externo,
                painel,
            )

            self.assertTrue(
                painel_executavel.PainelExecutavel.sincronizar_configuracao(
                    painel
                )
            )

            saved = json.loads(release_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["nome"], "Meu Aplicativo")
            self.assertEqual(saved["versao"], "0.1.6")
            self.assertEqual(saved["repo_externo"], "meu-aplicativo")
            self.assertEqual(
                saved["pasta_repo_externo"],
                str(root.parent / "meu-aplicativo-release"),
            )
            self.assertEqual(saved["requirements"], ["requests==2.0"])

    def test_update_reloads_project_tree_and_requirements(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            painel = SimpleNamespace(
                _modo="executavel",
                sincronizar_configuracao=Mock(return_value=True),
            )
            explorer = SimpleNamespace(
                _project_path=str(root),
                _modo="executavel",
                _caminho=str(root / ".hen" / "executavel" / "executavel.json"),
                _painel_executavel=painel,
                _atualizar_watcher_config=Mock(),
                _popular_paineis_esquerda=Mock(),
                _notificar=Mock(),
                _ultimo_mtime=0.0,
            )
            explorer._sincronizar_versao_config = MethodType(
                executavel_explorer.ExecutavelExplorer
                ._sincronizar_versao_config,
                explorer,
            )

            executavel_explorer.ExecutavelExplorer._atualizar_configuracao(
                explorer
            )

            explorer._popular_paineis_esquerda.assert_called_once_with(
                recalcular_arvore=True
            )
            explorer._atualizar_watcher_config.assert_called_once_with()
            painel.sincronizar_configuracao.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
