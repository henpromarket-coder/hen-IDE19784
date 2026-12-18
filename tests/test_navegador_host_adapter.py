#ao; test_navegador_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from _NUCLEO_.APP.navegador_host_adapter import LegacyMainWindowNavegadorHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _Loader:
    def __init__(self, active=True, module=None, error=None):
        self.active = active
        self.module = module
        self.error = error
        self.imports = []

    def motor_ativo(self, name):
        return name == "NAVEGADOR" and self.active

    def carregar_modulo(self, name, submodule):
        self.imports.append((name, submodule))
        if self.error:
            raise self.error
        return self.module


class _Panel:
    def __init__(self, **kwargs):
        self.destroyed = SimpleNamespace(connect=lambda _callback: None)
        self.opened = []
        self.object_name = ""
        self.initial_url = kwargs.get("initial_url", "")
        self.current_url = self.initial_url

    def setObjectName(self, value):
        self.object_name = value

    def objectName(self):
        return self.object_name

    def abrir_url(self, url, nova_aba=False):
        self.opened.append((url, nova_aba))
        self.current_url = url
        return None

    def url_atual(self):
        return self.current_url

    def focar_pagina_ativa(self):
        pass

    def view_atual(self):
        return None

    def favorito_atual(self):
        return False

    def executar_acao(self, _acao):
        pass

    def obter_favoritos(self):
        return []

    def obter_contexto_pagina_ativa(self):
        return {
            "url": "https://example.com",
            "titulo": "Example",
            "conteudo_texto": "Conteúdo visível",
        }


class _Tabs:
    def __init__(self):
        self.panels = []
        self.active = None
        self.aba_fechada = SimpleNamespace(
            connect=lambda _callback: None
        )

    def abrir_aba_navegador(self, panel):
        if panel not in self.panels:
            self.panels.append(panel)
        self.active = panel

    def currentWidget(self):
        return self.active


class _BarraCentral:
    def __init__(self):
        self.modo_atual = "arquivo"
        self.hidden = False

    def hide(self):
        self.hidden = True

    def show(self):
        self.hidden = False


class _TerminalPanel:
    def __init__(self, navegador):
        self.navegador = navegador
        self.secao_atual = "devtools"
        self.pages = []
        self.atualizacoes_favoritos = 0

    def selecionar_secao(self, secao):
        self.secao_atual = secao

    def vincular_pagina(self, view):
        self.pages.append(view)

    def atualizar_favoritos(self):
        self.atualizacoes_favoritos += 1

    def focar_favoritos(self):
        self.secao_atual = "favoritos"


class _TerminalTabs:
    def __init__(self):
        self.panel = None
        self.open_calls = []
        self.visible = False

    def abrir_aba_navegador(self, navegador, *, secao="devtools"):
        if self.panel is None:
            self.panel = _TerminalPanel(navegador)
        self.panel.selecionar_secao(secao)
        self.open_calls.append(secao)
        return self.panel

    def fechar_aba_navegador(self):
        self.panel = None

    def show(self):
        self.visible = True


class NavegadorHostAdapterTests(unittest.TestCase):
    def _window(self, loader):
        status = []
        tabs = _Tabs()
        terminal_tabs = _TerminalTabs()
        window = SimpleNamespace(
            _motor_loader=loader,
            tabs=tabs,
            terminal_tabs=terminal_tabs,
            _barra_central=_BarraCentral(),
            statusBar=lambda: SimpleNamespace(
                showMessage=lambda message, timeout: status.append((message, timeout))
            ),
        )
        return window, tabs, terminal_tabs, status

    def test_disabled_motor_returns_capability_without_importing(self):
        loader = _Loader(active=False)
        window, _, _, _ = self._window(loader)

        result = LegacyMainWindowNavegadorHost(window).abrir_url(
            "https://example.com"
        )

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(loader.imports, [])

    def test_open_url_lazily_loads_and_reuses_embedded_panel(self):
        loader = _Loader(
            module=SimpleNamespace(PainelNavegador=_Panel)
        )
        window, tabs, terminal_tabs, _ = self._window(loader)
        host = LegacyMainWindowNavegadorHost(window)

        self.assertIsNone(host.abrir_url("example.com"))
        self.assertIsNone(host.abrir_url("https://example.org", nova_aba=True))

        self.assertEqual(loader.imports, [("NAVEGADOR", "painel_navegador")])
        self.assertEqual(len(tabs.panels), 1)
        self.assertIs(tabs.currentWidget(), tabs.panels[0])
        self.assertTrue(window._barra_central.hidden)
        self.assertEqual(tabs.panels[0].initial_url, "https://example.com")
        self.assertIsNotNone(terminal_tabs.panel)
        self.assertEqual(terminal_tabs.open_calls, ["devtools"])
        self.assertTrue(terminal_tabs.visible)
        self.assertEqual(
            tabs.panels[0].opened,
            [("https://example.org", True)],
        )

    def test_missing_webengine_returns_capability_and_status_message(self):
        loader = _Loader(
            error=ModuleNotFoundError("No module named 'PySide6.QtWebEngine'")
        )
        window, _, _, status = self._window(loader)

        result = LegacyMainWindowNavegadorHost(window).abrir_url(
            "https://example.com"
        )

        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertIn("não pôde ser aberto", result.message)
        self.assertTrue(status)

    def test_page_context_is_available_only_after_panel_is_open(self):
        loader = _Loader(module=SimpleNamespace(PainelNavegador=_Panel))
        window, _, _, _ = self._window(loader)
        host = LegacyMainWindowNavegadorHost(window)

        self.assertIsInstance(
            host.obter_contexto_pagina_ativa(),
            CapabilityUnavailable,
        )
        host.abrir_url("https://example.com")
        self.assertEqual(
            host.obter_contexto_pagina_ativa()["url"],
            "https://example.com",
        )
        self.assertEqual(
            host.obter_contexto_pagina_ativa()["conteudo_texto"],
            "Conteúdo visível",
        )

    def test_browser_tab_hides_and_restores_the_ide_search_bar(self):
        loader = _Loader(module=SimpleNamespace(PainelNavegador=_Panel))
        window, tabs, _, _ = self._window(loader)
        host = LegacyMainWindowNavegadorHost(window)
        host.abrir_url("https://example.com")

        self.assertTrue(window._barra_central.hidden)

        tabs.active = object()
        host.sincronizar_aba_ativa()
        self.assertFalse(window._barra_central.hidden)

    def test_double_slash_term_uses_saved_search_provider(self):
        loader = _Loader(module=SimpleNamespace(PainelNavegador=_Panel))
        window, tabs, _, _ = self._window(loader)
        host = LegacyMainWindowNavegadorHost(window)
        with patch(
            "_MOTORES_.NAVEGADOR.storage.carregar_buscador_padrao",
            return_value="Brave",
        ):
            self.assertIsNone(host.abrir_url("//python pyqt6"))

        self.assertEqual(
            tabs.panels[0].opened,
            [],
        )
        self.assertEqual(
            tabs.panels[0].initial_url,
            "https://search.brave.com/search?q=python+pyqt6",
        )

    def test_saved_favorites_refresh_the_lower_navigator_panel(self):
        loader = _Loader(module=SimpleNamespace(PainelNavegador=_Panel))
        window, _, terminal_tabs, _ = self._window(loader)
        host = LegacyMainWindowNavegadorHost(window)
        host.abrir_url("https://example.com")

        host.atualizar_favoritos(focar=True)

        self.assertEqual(terminal_tabs.panel.secao_atual, "favoritos")
        self.assertGreaterEqual(
            terminal_tabs.panel.atualizacoes_favoritos, 1
        )
        self.assertTrue(terminal_tabs.visible)

    def test_browser_panel_has_its_own_expandable_address_input(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "_MOTORES_"
            / "NAVEGADOR"
            / "painel_navegador.py"
        ).read_text(encoding="utf-8")

        self.assertIn("QLineEdit", source)
        self.assertIn("QSizePolicy.Policy.Expanding", source)
        self.assertIn("navegador_endereco", source)

    def test_terminal_navigator_panel_contains_devtools_favorites_and_settings(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "_MOTORES_"
            / "NAVEGADOR"
            / "terminal_navegador.py"
        ).read_text(encoding="utf-8")

        self.assertIn("class TerminalNavegador", source)
        self.assertIn('"DevTools"', source)
        self.assertIn('"Favoritos"', source)
        self.assertIn('"Preferências"', source)
        self.assertIn('"Buscador padrão"', source)
        self.assertIn("_salvar_buscador_padrao", source)
        self.assertIn("atualizar_tema", source)

    def test_browser_navigation_bar_uses_config_and_has_no_duplicate_devtools(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "_MOTORES_"
            / "NAVEGADOR"
            / "painel_navegador.py"
        ).read_text(encoding="utf-8")

        self.assertIn("tema_global", source)
        self.assertIn("navegador_tamanho_botao", source)
        self.assertNotIn('("devtools", "DevTools"', source)
        host_source = (
            Path(__file__).resolve().parents[1]
            / "_NUCLEO_"
            / "APP"
            / "navegador_host_adapter.py"
        ).read_text(encoding="utf-8")
        self.assertIn('"BROWSER_OPEN_START"', host_source)
        self.assertIn('"BROWSER_OPEN_FAILED"', host_source)
        configurar_source = (
            Path(__file__).resolve().parents[1]
            / "_MOTORES_"
            / "TERMINAIS"
            / "configurar_explorer.py"
        ).read_text(encoding="utf-8")
        for key in (
            "navegador_altura_barra",
            "navegador_tamanho_botao",
            "navegador_tamanho_fonte_botao",
            "navegador_espacamento",
        ):
            self.assertIn(f'"{key}"', configurar_source)


if __name__ == "__main__":
    unittest.main()
