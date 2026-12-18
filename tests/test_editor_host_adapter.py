#ao; test_editor_host_adapter.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest

from _NUCLEO_.APP.editor_host_adapter import LegacyMainWindowEditorHost
from _NUCLEO_.contratos import CapabilityUnavailable


class _FakeStatusBar:
    def __init__(self):
        self.messages = []

    def showMessage(self, message, timeout_ms):
        self.messages.append((message, timeout_ms))


class _FakeQueries:
    def usages_por_arquivo(self, path):
        return {4: 2, 9: 1}


class _FakeIndexer:
    consultas = _FakeQueries()


class _FakeMainWindow:
    current_project_path = r"C:\projetos\exemplo"
    _indexador = _FakeIndexer()

    def __init__(self):
        self.calls = []
        self._status_bar = _FakeStatusBar()

    def abrir_arquivo(self, path):
        self.calls.append(("open", path))

    def executar_codigo(self):
        self.calls.append(("run",))

    def _iniciar_debug(self):
        self.calls.append(("debug",))

    def statusBar(self):
        return self._status_bar


class _FakeMotorLoader:
    def __init__(self, desativados=()):
        self.desativados = set(desativados)

    def motor_ativo(self, nome):
        return nome not in self.desativados


class _FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def disconnect(self, slot):
        self.slots.remove(slot)


class _FakeCheckBox:
    def __init__(self):
        self.stateChanged = _FakeSignal()


class _FakeSearchBar:
    def __init__(self):
        self.proximo = _FakeSignal()
        self.anterior = _FakeSignal()
        self.substituir_um = _FakeSignal()
        self.substituir_tudo = _FakeSignal()
        self._chk_maiuscula = _FakeCheckBox()
        self._chk_regex = _FakeCheckBox()
        self.maiuscula = True
        self.regex = False
        self._texto = "consulta"
        self.contador = ""
        self.oculta = False

    def texto(self):
        return self._texto

    def atualizar_contador(self, texto):
        self.contador = texto

    def hide(self):
        self.oculta = True


class _FakeEditor:
    file_path = "C:/projetos/exemplo/arquivo.py"

    def __init__(self):
        self.linhas = []

    def ir_para_linha(self, linha):
        self.linhas.append(linha)


class _FakeTabs:
    def __init__(self, editor):
        self.editores = {0: editor}
        self.selecionada = None

    def setCurrentIndex(self, indice):
        self.selecionada = indice


class _FakeTerminalTabs:
    terminal_disponivel = True

    def __init__(self):
        self.log_titles = []

    def abrir_aba_pip(self, titulo):
        self.log_titles.append(titulo)
        return object()


class EditorHostAdapterTests(unittest.TestCase):
    def setUp(self):
        self.window = _FakeMainWindow()
        self.host = LegacyMainWindowEditorHost(self.window)

    def test_project_path_is_exposed_without_mainwindow_attribute_name(self):
        self.assertEqual(self.host.project_path, r"C:\projetos\exemplo")

    def test_open_run_and_debug_delegate_to_legacy_methods(self):
        self.assertIsNone(self.host.open_file("C:/projetos/exemplo/main.py"))
        self.assertIsNone(self.host.run_current_file())
        self.assertIsNone(self.host.start_debug())
        self.assertEqual(
            self.window.calls,
            [
                ("open", "C:/projetos/exemplo/main.py"),
                ("run",),
                ("debug",),
            ],
        )

    def test_usages_are_read_through_the_indexer_boundary(self):
        self.assertEqual(
            self.host.usages_for_file("C:/projetos/exemplo/main.py"),
            {4: 2, 9: 1},
        )

    def test_status_message_is_delegated(self):
        self.assertIsNone(self.host.show_status("Pronto", 1200))
        self.assertEqual(self.window._status_bar.messages, [("Pronto", 1200)])

    def test_missing_optional_actions_return_unavailable(self):
        host = LegacyMainWindowEditorHost(object())

        for operation in (
            host.open_file("arquivo.py"),
            host.run_current_file(),
            host.start_debug(),
            host.usages_for_file("arquivo.py"),
            host.show_status("Pronto"),
        ):
            self.assertIsInstance(operation, CapabilityUnavailable)

    def test_missing_action_identifies_the_capability(self):
        result = LegacyMainWindowEditorHost(object()).run_current_file()
        self.assertIsInstance(result, CapabilityUnavailable)
        self.assertEqual(result.capability, "run_current_file")

    def test_missing_project_is_reported_as_no_project(self):
        self.assertIsNone(LegacyMainWindowEditorHost(object()).project_path)

    def test_git_availability_is_read_from_the_motor_profile(self):
        window = _FakeMainWindow()
        window._motor_loader = _FakeMotorLoader({"GITS"})
        self.assertFalse(LegacyMainWindowEditorHost(window).git_available)

        window._motor_loader = _FakeMotorLoader()
        self.assertTrue(LegacyMainWindowEditorHost(window).git_available)

    def test_open_file_can_navigate_to_a_line(self):
        window = _FakeMainWindow()
        editor = _FakeEditor()
        window.tabs = _FakeTabs(editor)
        host = LegacyMainWindowEditorHost(window)

        self.assertIsNone(host.open_file(editor.file_path, line=18))
        self.assertEqual(editor.linhas, [18])
        self.assertEqual(window.tabs.selecionada, 0)

    def test_search_state_and_callbacks_cross_the_host_boundary(self):
        window = _FakeMainWindow()
        window._motor_busca = object()
        window._barra_central = _FakeSearchBar()
        host = LegacyMainWindowEditorHost(window)
        callback = lambda: None

        state = host.get_search_state()
        self.assertEqual(state.text, "consulta")
        self.assertTrue(state.case_sensitive)
        self.assertFalse(state.regex)
        self.assertIsNone(host.connect_search_actions({"next": callback}))
        self.assertEqual(window._barra_central.proximo.slots, [callback])
        self.assertIsNone(host.update_search_counter("2/5"))
        self.assertEqual(window._barra_central.contador, "2/5")
        self.assertIsNone(host.disconnect_search_actions({"next": callback}))
        self.assertEqual(window._barra_central.proximo.slots, [])
        self.assertIsNone(host.close_search())
        self.assertTrue(window._barra_central.oculta)

    def test_optional_engines_return_unavailable_when_disabled(self):
        window = _FakeMainWindow()
        window._motor_loader = _FakeMotorLoader({"BUSCAS", "TERMINAIS"})
        window._motor_busca = object()
        window.terminal_tabs = _FakeTerminalTabs()
        host = LegacyMainWindowEditorHost(window)

        search = host.open_search()
        run = host.run_current_file()
        pip_log = host.open_pip_log("pip: pacote")
        self.assertIsInstance(search, CapabilityUnavailable)
        self.assertIsInstance(run, CapabilityUnavailable)
        self.assertIsInstance(pip_log, CapabilityUnavailable)

    def test_run_file_opens_target_before_running(self):
        window = _FakeMainWindow()
        editor = _FakeEditor()
        window.tabs = _FakeTabs(editor)
        window.terminal_tabs = _FakeTerminalTabs()
        host = LegacyMainWindowEditorHost(window)

        self.assertIsNone(host.run_file(editor.file_path))
        self.assertEqual(
            window.calls,
            [("open", editor.file_path), ("run",)],
        )


if __name__ == "__main__":
    unittest.main()
