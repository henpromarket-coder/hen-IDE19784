#ao; test_terminais_pty.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressões para PTY, Ctrl+C e escopo de Novo Terminal."""

import os
import re
import sys
import tempfile
import time
import types
import unittest
import importlib.util
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from CONFIGURA_.atalhos_contexto import novo_terminal_deve_estar_habilitado

_BACKEND_PATH = (
    Path(__file__).resolve().parents[1]
    / "_MOTORES_"
    / "TERMINAIS"
    / "pty_backend.py"
)
_BACKEND_SPEC = spec_from_file_location("hen_pty_backend_tests", _BACKEND_PATH)
_BACKEND_MODULE = module_from_spec(_BACKEND_SPEC)
_BACKEND_SPEC.loader.exec_module(_BACKEND_MODULE)
PtyBackend = _BACKEND_MODULE.PtyBackend
novo_decodificador_utf8 = _BACKEND_MODULE.novo_decodificador_utf8
tratar_ctrl_c = _BACKEND_MODULE.tratar_ctrl_c
TerminalOutputParser = _BACKEND_MODULE.TerminalOutputParser
codificar_linha_comando = _BACKEND_MODULE.codificar_linha_comando
codificar_tecla_pty = _BACKEND_MODULE.codificar_tecla_pty

_TEM_QT = importlib.util.find_spec("PySide6") is not None


class _FakeQProcess:
    NotRunning = 0

    def __init__(self, parent=None):
        self.parent = parent
        self.environment = []
        self.directory = ""
        self.command = None
        self.input = []
        self._state = self.NotRunning

    def setEnvironment(self, environment):
        self.environment = environment

    def setWorkingDirectory(self, directory):
        self.directory = directory

    def start(self, program, args):
        self.command = (program, args)
        self._state = 1

    def write(self, data):
        self.input.append(bytes(data))
        return len(data)

    def processId(self):
        return 4321

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def waitForFinished(self, milliseconds):
        return False

    def state(self):
        return self._state


class _FakeWinpty:
    def __init__(self, *, pid=4321):
        self.pid = pid
        self.interrupt_calls = 0
        self.write_calls = []
        self.terminate_calls = 0
        self.kill_calls = 0
        self.close_calls = 0

    def sendintr(self):
        self.interrupt_calls += 1
        raise PermissionError("process already exited")

    def write(self, data):
        self.write_calls.append(data)
        raise PermissionError("console no longer available")

    def isalive(self):
        return True

    def terminate(self, force=False):
        self.terminate_calls += 1
        raise PermissionError("access denied")

    def kill(self):
        self.kill_calls += 1
        raise PermissionError("access denied")

    def close(self):
        self.close_calls += 1


class WinptyError(Exception):
    """Erro simulado do pywinpty para uma referência nativa inválida."""


class _WinptyInvalidHandle:
    def __init__(self):
        self.read_calls = 0

    def isalive(self):
        return True

    def setwinsize(self, _rows, _cols):
        raise WinptyError("Identificador inválido")

    def write(self, _data):
        raise WinptyError("Identificador inválido")

    def read(self, _size=4096):
        self.read_calls += 1
        raise WinptyError("Identificador inválido")


class _WinptyErrorOnShutdown:
    pid = None

    def sendintr(self):
        raise WinptyError("Identificador inválido")

    def isalive(self):
        return True

    def terminate(self, force=False):
        raise WinptyError("Identificador inválido")

    def kill(self):
        raise WinptyError("Identificador inválido")

    def close(self):
        raise WinptyError("Identificador inválido")


class _Widget:
    def __init__(self, name="", parent=None):
        self._name = name
        self._parent = parent

    def objectName(self):
        return self._name

    def parentWidget(self):
        return self._parent


class TerminalPtyTests(unittest.TestCase):
    def test_pty_keys_use_single_enter_and_native_edit_sequences(self):
        self.assertEqual(codificar_tecla_pty("enter"), b"\r")
        self.assertNotEqual(codificar_tecla_pty("enter"), b"\r\n")
        self.assertEqual(codificar_tecla_pty("backspace", windows=True), b"\x08")
        self.assertEqual(codificar_tecla_pty("backspace"), b"\x7f")
        self.assertEqual(codificar_tecla_pty("up"), b"\x1b[A")
        self.assertEqual(codificar_tecla_pty("text", "ação"), "ação".encode())

    def test_line_submission_uses_one_backend_appropriate_newline(self):
        self.assertEqual(codificar_linha_comando("echo ok", tty=True), b"echo ok\r")
        self.assertEqual(
            codificar_linha_comando("echo ok", tty=False), b"echo ok\n"
        )

    def test_output_parser_turns_cr_and_csi_redraw_into_cursor_operations(self):
        parser = TerminalOutputParser()
        eventos = []
        eventos.extend(parser.feed("PS> partial\r"))
        eventos.extend(parser.feed("\x1b[2"))
        eventos.extend(parser.feed("K\x1b[1GPS> complete"))

        self.assertEqual(
            eventos,
            [
                ("text", "PS> partial"),
                ("carriage_return", None),
                ("clear_line", 2),
                ("move_column", 0),
                ("text", "PS> complete"),
            ],
        )

    def test_output_parser_does_not_treat_crlf_as_a_redraw(self):
        parser = TerminalOutputParser()
        self.assertEqual(
            parser.feed("linha 1\r\nlinha 2"),
            [
                ("text", "linha 1"),
                ("newline", None),
                ("text", "linha 2"),
            ],
        )

    def test_windows_sem_pywinpty_usa_qprocess_e_avisa_que_nao_tem_tty(self):
        processo = _FakeQProcess()
        avisos = []
        with patch.dict(sys.modules, {"winpty": None}):
            backend = PtyBackend(
                system="Windows",
                qprocess_factory=lambda parent: processo,
                warning_callback=avisos.append,
            )
            backend.iniciar(
                "powershell.exe",
                ["-NoLogo", "-NoExit"],
                env={"PATH": "C:/Windows"},
            )

        self.assertEqual(backend.mode, "qprocess")
        self.assertFalse(backend.is_tty())
        self.assertEqual(
            processo.command,
            ("powershell.exe", ["-NoLogo", "-NoExit"]),
        )
        self.assertTrue(any("sem TTY interativo" in aviso for aviso in avisos))
        backend.interromper()
        self.assertEqual(processo.input, [b"\x03"])

    def test_executavel_congelado_adiciona_diretorios_winpty_ao_path(self):
        ambientes_winpty = []
        caminho_agente = None

        class ThreadSemExecucao:
            def __init__(self, *args, **kwargs):
                pass

            def start(self):
                pass

        class PtyProcessFake:
            @staticmethod
            def spawn(*args, **kwargs):
                ambientes_winpty.append(kwargs["env"])
                return _FakeWinpty()

        with tempfile.TemporaryDirectory() as temporario:
            bundle = os.path.join(temporario, "bundle")
            pasta_exe = os.path.join(temporario, "app")
            pasta_agente = os.path.join(bundle, "_internal", "winpty")
            pasta_dll = os.path.join(pasta_exe, "winpty")
            os.makedirs(pasta_agente)
            os.makedirs(pasta_dll)
            caminho_agente = os.path.join(pasta_agente, "winpty-agent.exe")
            with open(caminho_agente, "wb") as arquivo:
                arquivo.write(b"")
            with open(os.path.join(pasta_dll, "winpty.dll"), "wb") as arquivo:
                arquivo.write(b"")
            executavel = os.path.join(pasta_exe, "hen.exe")
            caminhos = [
                bundle,
                pasta_exe,
                pasta_agente,
                pasta_dll,
            ]
            with (
                patch.dict(sys.modules, {
                    "winpty": types.SimpleNamespace(PtyProcess=PtyProcessFake)
                }),
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", bundle, create=True),
                patch.object(sys, "executable", executavel),
                patch.dict(os.environ, {"PATH": "BASE"}),
                patch.object(
                    _BACKEND_MODULE.os,
                    "add_dll_directory",
                    side_effect=lambda caminho: caminho,
                    create=True,
                ),
                patch.object(
                    _BACKEND_MODULE.threading, "Thread", ThreadSemExecucao
                ),
            ):
                backend = PtyBackend(system="Windows")
                backend.iniciar("powershell.exe", env={"PATH": "BASE"})

                for caminho in caminhos:
                    self.assertIn(caminho, ambientes_winpty[0]["PATH"])
                    self.assertIn(caminho, os.environ["PATH"])
                self.assertEqual(backend.winpty_agent_path, caminho_agente)

    def test_resolver_powershell_windows_retorna_caminho_absoluto(self):
        resolvido = os.path.join(os.path.abspath(os.sep), "Windows", "powershell.exe")
        with patch.object(
            _BACKEND_MODULE.shutil, "which", return_value=resolvido
        ) as localizar:
            caminho = PtyBackend._resolver_powershell_windows({"PATH": "limpo"})

        self.assertEqual(caminho, os.path.abspath(resolvido))
        localizar.assert_called_once_with("powershell.exe", path="limpo")

    def test_diagnostico_estado_inclui_comando_pid_e_fallback(self):
        processo = _FakeQProcess()
        processo.start("powershell.exe", [])
        backend = PtyBackend(system="Windows")
        backend._mode = "qprocess"
        backend.process = processo
        backend._command = ["powershell.exe"]
        backend.resolved_command = "powershell.exe"
        backend._env = {"PATH": ""}
        backend.fallback_reason = "WinPTY indisponível"

        diagnostico = backend.diagnostico_estado()

        self.assertEqual(diagnostico["mode"], "qprocess")
        self.assertEqual(diagnostico["resolved_command"], "powershell.exe")
        self.assertFalse(diagnostico["command_exists"])
        self.assertEqual(diagnostico["pid"], 4321)
        self.assertTrue(diagnostico["is_alive"])
        self.assertIsNone(diagnostico["winpty_agent_path"])
        self.assertEqual(
            diagnostico["fallback_reason"], "WinPTY indisponível"
        )

    def test_fallback_windows_solicita_encerramento_de_toda_a_arvore(self):
        processo = _FakeQProcess()
        chamadas = []
        with patch.dict(sys.modules, {"winpty": None}):
            backend = PtyBackend(
                system="Windows",
                qprocess_factory=lambda parent: processo,
            )
            backend.iniciar("powershell.exe", env={"PATH": "C:/Windows"})
        with patch.object(
            PtyBackend,
            "_taskkill",
            side_effect=lambda pid, *, force: chamadas.append((pid, force)),
        ):
            backend.encerrar_arvore(timeout=0.01)

        self.assertTrue(processo.terminated)
        self.assertTrue(processo.killed)
        self.assertEqual(chamadas, [(4321, False), (4321, True)])

    def test_winpty_permission_error_na_interrupcao_nao_escapa_para_a_ui(self):
        backend = PtyBackend(system="Windows")
        backend._mode = "winpty"
        backend._winpty = _FakeWinpty()

        self.assertFalse(backend.interromper())
        self.assertEqual(backend._winpty.interrupt_calls, 1)
        self.assertEqual(backend._winpty.write_calls, ["\x03"])

    def test_winpty_permission_error_ao_encerrar_nao_escapa_para_a_ui(self):
        backend = PtyBackend(system="Windows")
        backend._mode = "winpty"
        backend._winpty = _FakeWinpty()
        with patch.object(PtyBackend, "_taskkill", return_value=False), patch.object(
            PtyBackend, "_aguardar_windows", return_value=None
        ):
            self.assertTrue(backend.encerrar_arvore(timeout=0))

        self.assertEqual(backend._winpty.terminate_calls, 1)
        self.assertEqual(backend._winpty.kill_calls, 1)
        self.assertEqual(backend._winpty.close_calls, 1)

    def test_winpty_invalid_handle_nao_escapa_de_resize_escrita_ou_leitura(self):
        backend = PtyBackend(system="Windows")
        backend._mode = "winpty"
        backend._winpty = _WinptyInvalidHandle()

        self.assertFalse(backend.redimensionar(25, 80))
        self.assertEqual(backend.escrever("comando"), 0)
        self.assertFalse(backend.redimensionar(0, 80))

        backend._reader_stop.clear()
        backend._ler_winpty()
        self.assertEqual(backend._winpty.read_calls, 1)

    def test_winpty_error_nao_escapa_do_encerramento(self):
        backend = PtyBackend(system="Windows")
        backend._mode = "winpty"
        backend._winpty = _WinptyErrorOnShutdown()

        with patch.object(PtyBackend, "_aguardar_windows", return_value=None):
            self.assertTrue(backend.encerrar_arvore(timeout=0))

        self.assertTrue(backend._closed)

    def test_taskkill_no_windows_suprime_janela_de_console(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        resultado = SimpleNamespace(returncode=0)
        executar = Mock(return_value=resultado)
        modulo_subprocess = _BACKEND_MODULE.subprocess
        startupinfo = SimpleNamespace(dwFlags=0, wShowWindow=None)
        with (
            patch.object(
                _BACKEND_MODULE,
                "os",
                SimpleNamespace(name="nt"),
            ),
            patch.object(modulo_subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True),
            patch.object(modulo_subprocess, "STARTUPINFO", return_value=startupinfo, create=True),
            patch.object(modulo_subprocess, "STARTF_USESHOWWINDOW", 1, create=True),
            patch.object(modulo_subprocess, "SW_HIDE", 0, create=True),
            patch.object(sys, "platform", "win32"),
            patch.object(modulo_subprocess, "run", executar),
        ):
            self.assertTrue(PtyBackend._taskkill(4321, force=True))

        self.assertIs(executar.call_args.kwargs["stdin"], modulo_subprocess.DEVNULL)
        self.assertIs(executar.call_args.kwargs["stdout"], modulo_subprocess.DEVNULL)
        self.assertIs(executar.call_args.kwargs["stderr"], modulo_subprocess.DEVNULL)
        self.assertEqual(
            executar.call_args.kwargs["creationflags"],
            0x08000000,
        )
        self.assertIn("/F", executar.call_args.args[0])

    @unittest.skipUnless(os.name == "posix", "PTY nativo requer sistema POSIX.")
    def test_pty_posix_entrega_tty_real_ao_processo(self):
        backend = PtyBackend()
        backend.iniciar(
            sys.executable,
            [
                "-c",
                "import os; print('TTY', int(os.isatty(0))); print('ação')",
            ],
            env=os.environ.copy(),
        )
        self.assertTrue(backend.is_tty())

        saida = bytearray()
        limite = time.monotonic() + 3
        while time.monotonic() < limite and (
            b"TTY 1" not in saida or "ação".encode("utf-8") not in saida
        ):
            saida.extend(backend.read_available())
            time.sleep(0.01)
        texto = bytes(saida).decode("utf-8", errors="replace")

        try:
            self.assertIn("TTY 1", texto)
            self.assertIn("ação", texto)
        finally:
            backend.encerrar_arvore(timeout=0.1)

    def test_decodificador_utf8_preserva_caractere_dividido_entre_blocos(self):
        decodificador = novo_decodificador_utf8()
        bytes_texto = "ação".encode("utf-8")
        saida = "".join(
            decodificador.decode(bytes([byte])) for byte in bytes_texto
        )
        saida += decodificador.decode(b"", final=True)
        self.assertEqual(saida, "ação")

    def test_ctrl_c_copia_quando_ha_selecao(self):
        chamadas = []
        resultado = tratar_ctrl_c(
            True,
            lambda: chamadas.append("copiar"),
            lambda: chamadas.append("interromper"),
        )
        self.assertEqual(resultado, "copiado")
        self.assertEqual(chamadas, ["copiar"])

    def test_ctrl_c_interrompe_quando_nao_ha_selecao(self):
        chamadas = []
        resultado = tratar_ctrl_c(
            False,
            lambda: chamadas.append("copiar"),
            lambda: chamadas.append("interromper"),
        )
        self.assertEqual(resultado, "interrompido")
        self.assertEqual(chamadas, ["interromper"])

    @unittest.skipUnless(
        os.name == "posix" and Path("/bin/bash").exists(),
        "O teste requer Bash e grupos de processos POSIX.",
    )
    def test_interrupcao_sigint_para_comando_sem_encerrar_shell(self):
        backend = PtyBackend()
        env = {**os.environ, "TERM": "xterm", "PS1": "PTY_TEST> "}
        backend.iniciar(
            "/bin/bash",
            ["--noprofile", "--norc"],
            env=env,
        )
        try:
            saida = bytearray()
            limite = time.monotonic() + 3
            while time.monotonic() < limite:
                saida.extend(backend.read_available())
                if b"PTY_TEST> " in saida:
                    break
                time.sleep(0.01)
            self.assertIn(b"PTY_TEST> ", saida)

            backend.escrever(b"sleep 30\n")
            limite = time.monotonic() + 2
            grupo_shell = backend.process.pid
            while time.monotonic() < limite:
                if os.tcgetpgrp(backend._master_fd) != grupo_shell:
                    break
                time.sleep(0.01)
            self.assertNotEqual(os.tcgetpgrp(backend._master_fd), grupo_shell)
            self.assertTrue(backend.interromper())

            limite = time.monotonic() + 2
            while (
                time.monotonic() < limite
                and os.tcgetpgrp(backend._master_fd) != grupo_shell
            ):
                time.sleep(0.01)
            self.assertEqual(os.tcgetpgrp(backend._master_fd), grupo_shell)
            self.assertTrue(backend.esta_ativo())

            backend.escrever(b"echo PTY_SHELL_ALIVE\n")
            saida.clear()
            limite = time.monotonic() + 2
            while time.monotonic() < limite and b"PTY_SHELL_ALIVE" not in saida:
                saida.extend(backend.read_available())
                time.sleep(0.01)
            self.assertIn(b"PTY_SHELL_ALIVE", saida)
        finally:
            backend.encerrar_arvore(timeout=0.1)

    @unittest.skipUnless(os.name == "posix", "Grupos de processos requerem POSIX.")
    def test_encerramento_termina_processos_descendentes_da_sessao(self):
        backend = PtyBackend()
        codigo_filho = "import time; time.sleep(30)"
        codigo_pai = (
            "import subprocess,sys,time; "
            f"filho=subprocess.Popen([sys.executable, '-c', {codigo_filho!r}], "
            "preexec_fn=__import__('os').setpgrp); "
            "print('CHILD', filho.pid, flush=True); time.sleep(30)"
        )
        backend.iniciar(
            sys.executable,
            ["-c", codigo_pai],
            env=os.environ.copy(),
        )

        saida = bytearray()
        limite = time.monotonic() + 3
        while time.monotonic() < limite:
            saida.extend(backend.read_available())
            match = re.search(rb"CHILD\s+(\d+)", saida)
            if match:
                break
            time.sleep(0.01)
        self.assertIsNotNone(match, "o processo filho não informou seu PID")
        pid_filho = int(match.group(1))
        self.assertEqual(os.getsid(pid_filho), backend.process.pid)
        self.assertNotEqual(os.getpgid(pid_filho), backend.process.pid)

        backend.encerrar_arvore(timeout=0.15)
        self.assertIsNotNone(backend.process.poll())

        status_proc = Path(f"/proc/{pid_filho}/stat")
        if status_proc.exists():
            def estado_filho():
                try:
                    return status_proc.read_text(encoding="utf-8").split()[2]
                except (FileNotFoundError, ProcessLookupError, OSError):
                    return None

            limite = time.monotonic() + 1
            estado = estado_filho()
            while time.monotonic() < limite and estado not in (None, "Z"):
                estado = estado_filho()
                if estado in (None, "Z"):
                    break
                time.sleep(0.02)
            self.assertTrue(
                estado in (None, "Z"),
                "o processo descendente continuou ativo após fechar a sessão",
            )

    def test_ctrl_t_fica_global_na_janela_exceto_no_navegador(self):
        janela = _Widget("mainwindow")
        navegador = _Widget("painel_navegador", janela)
        campo_endereco = _Widget("navegador_endereco", navegador)
        editor = _Widget("editor", janela)
        painel_lateral = _Widget("painel_lateral", janela)

        self.assertTrue(novo_terminal_deve_estar_habilitado("Ctrl+T", editor))
        self.assertTrue(
            novo_terminal_deve_estar_habilitado("Ctrl+T", painel_lateral)
        )
        self.assertFalse(
            novo_terminal_deve_estar_habilitado("Ctrl+T", campo_endereco)
        )
        self.assertTrue(
            novo_terminal_deve_estar_habilitado("Ctrl+N", campo_endereco)
        )

    def test_manager_preserva_foco_terminal_para_fechar_e_limpar(self):
        manager = (
            Path(__file__).resolve().parents[1]
            / "CONFIGURA_"
            / "gerenciador_atalhos.py"
        ).read_text(encoding="utf-8")
        self.assertIn('contextos_foco = {"editor", "terminal"}', manager)
        self.assertIn('if acao == "terminal::NovoTerminal":', manager)
        self.assertIn('self._shortcuts_contextuais[sc] = "terminal_novo"', manager)
        self.assertIn("sc.setContext(Qt.WidgetWithChildrenShortcut)", manager)

    def test_limpar_nao_encerra_e_fechar_aba_encaminha_encerramento(self):
        root = Path(__file__).resolve().parents[1]
        terminal = (
            root / "_MOTORES_" / "TERMINAIS" / "terminal_powershell.py"
        ).read_text(encoding="utf-8")
        limpar = terminal.split("    def limpar(self):", 1)[1].split(
            "    def set_project_path", 1
        )[0]
        self.assertIn("self.console.clear()", limpar)
        self.assertNotIn("encerrar_sessao", limpar)
        self.assertNotIn("process.kill", limpar)
        self.assertIn("tratar_ctrl_c(", terminal)
        self.assertIn("self.console.textCursor().hasSelection()", terminal)

        abas = (root / "_NUCLEO_" / "APP" / "terminal_tab_widget.py").read_text(
            encoding="utf-8"
        )
        fechar = abas.split("    def fechar_aba(self, indice: int):", 1)[1].split(
            "    def _reindexar", 1
        )[0]
        self.assertIn("encerrar_sessao()", fechar)
        self.assertIn("widget.deleteLater()", fechar)


class _FakeKeyEvent:
    def __init__(self, key, text="", modifiers=None):
        self._key = key
        self._text = text
        self._modifiers = modifiers

    def key(self):
        return self._key

    def text(self):
        return self._text

    def modifiers(self):
        if self._modifiers is None:
            from PySide6.QtCore import Qt
            return Qt.NoModifier
        return self._modifiers


class _FakeInputBackend:
    def __init__(self, tty):
        self.tty = tty
        self.mode = "winpty" if tty else "qprocess"
        self.writes = []

    def is_tty(self):
        return self.tty

    def escrever(self, data):
        self.writes.append(bytes(data))

    def interromper(self):
        return True

    def encerrar_arvore(self):
        return True

    def diagnostico_estado(self):
        return {
            "mode": self.mode,
            "resolved_command": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
            "command_exists": True,
            "pid": 4321,
            "is_alive": True,
            "winpty_agent_path": r"C:\app\_internal\winpty-agent.exe",
            "fallback_reason": "teste",
        }


@unittest.skipUnless(_TEM_QT, "PySide6 não está instalado neste ambiente")
class TerminalWidgetInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])
        from _MOTORES_.TERMINAIS.terminal_powershell import (
            PowerShellTerminalWidget,
        )
        from PySide6.QtWidgets import QTextEdit, QWidget
        from PySide6.QtGui import QTextCursor

        cls.PowerShellTerminalWidget = PowerShellTerminalWidget
        cls.QTextEdit = QTextEdit
        cls.QWidget = QWidget
        cls.QTextCursor = QTextCursor

    def _widget(self, tty):
        widget = self.PowerShellTerminalWidget.__new__(
            self.PowerShellTerminalWidget
        )
        self.QWidget.__init__(widget)
        widget.console = self.QTextEdit(widget)
        widget.console.setPlainText("PS> ")
        cursor = widget.console.textCursor()
        cursor.movePosition(self.QTextCursor.End)
        widget.console.setTextCursor(cursor)
        widget._pty_backend = _FakeInputBackend(tty)
        widget._stderr_decoder = novo_decodificador_utf8()
        widget._suprimindo_setup = False
        widget._suprimindo_proximo_prompt = False
        widget._input_start = 4
        widget._pty_input_buffer = ""
        widget._pty_input_cursor = 0
        widget._qprocess_prompt_marker = None
        widget._qprocess_prompt_buffer = ""
        widget._terminal_output_parser = TerminalOutputParser()
        widget._terminal_output_line_start = 0
        widget._terminal_output_column = 4
        widget._cor_brilhante = "#ffffff"
        widget._cor_cursor = "#26d3ed"
        widget._cor_texto = "#ffffff"
        widget._cor_fundo = "#000000"
        widget._cores_ansi = {}
        widget._links_erro = []
        widget._links_url = []
        widget._links_caminho = []
        widget._historico = []
        widget._hist_idx = -1
        widget._ultimo_comando = ""
        widget._ultimo_cmd_executado = ""
        widget._tab_ciclando = False
        widget._tab_matches = []
        widget._tab_idx = -1
        widget._cwd = None
        widget.project_path = None
        widget._venv_ativo = False
        widget._atualizar_dica_autocomplete = lambda: None
        widget._atualizar_cwd_por_comando = lambda _cmd: None
        widget._encontrar_arquivo_projeto = lambda _name: ""
        widget._toggle_busca = lambda: None
        return widget

    def _widget_com_setup_pendente(self):
        widget = self._widget(tty=True)
        widget._suprimindo_setup = True
        widget._buffer_setup = ""
        widget._aguardando_prompt_natural = False
        widget._suprimindo_proximo_prompt = False
        from unittest.mock import Mock
        widget._setup_watchdog = Mock()
        widget._pty_backend.mode = "winpty"
        widget._setup_concluido = False
        widget._projeto_para_mostrar = ""
        widget._venv_ativo = False
        return widget

    def test_real_pty_sends_keys_without_writing_them_into_the_widget(self):
        from PySide6.QtCore import Qt

        widget = self._widget(tty=True)
        try:
            for char in "echo":
                widget._tratar_tecla(
                    _FakeKeyEvent(getattr(Qt, f"Key_{char.upper()}"), char)
                )
            widget._tratar_tecla(
                _FakeKeyEvent(Qt.Key_Return, "\r")
            )

            self.assertEqual(widget.console.toPlainText(), "PS> ")
            self.assertEqual(
                widget._pty_backend.writes,
                [b"e", b"c", b"h", b"o", b"\r"],
            )
        finally:
            widget.close()

    def test_qprocess_fallback_edits_locally_and_sends_one_complete_line(self):
        from PySide6.QtCore import Qt

        widget = self._widget(tty=False)
        try:
            for char in "echo":
                widget._tratar_tecla(
                    _FakeKeyEvent(getattr(Qt, f"Key_{char.upper()}"), char)
                )

            self.assertEqual(widget._pty_backend.writes, [])
            self.assertEqual(widget.console.toPlainText(), "PS> echo")
            widget._tratar_tecla(_FakeKeyEvent(Qt.Key_Return, "\r"))

            self.assertEqual(len(widget._pty_backend.writes), 1)
            payload = widget._pty_backend.writes[0].decode("utf-8")
            self.assertIn("echo\nWrite-Output ('__HEN_CMD_DONE_", payload)
            self.assertIn("(Get-Location).Path)", payload)
            self.assertEqual(widget.console.toPlainText(), "PS> echo\n")
        finally:
            widget.close()

    def test_conpty_redraw_replaces_the_current_line(self):
        widget = self._widget(tty=True)
        try:
            widget.console.clear()
            widget._resetar_saida_terminal()
            widget._inserir_ansi(
                ">> python manage.py runserver 127.0\r"
                "\x1b[2K\x1b[1G>> python manage.py runserver 127.0.0.1"
            )

            self.assertEqual(
                widget.console.toPlainText(),
                ">> python manage.py runserver 127.0.0.1",
            )
        finally:
            widget.close()

    def test_resize_ignora_winpty_error_sem_propagalo_para_a_janela(self):
        from unittest.mock import Mock

        widget = self._widget(tty=True)
        widget._pty_backend.redimensionar = Mock(
            side_effect=WinptyError("Identificador inválido")
        )
        try:
            widget._redimensionar_pty()
            widget._pty_backend.redimensionar.assert_called_once()
        finally:
            widget.close()

    def test_watchdog_libera_suprimir_e_exibe_diagnostico_de_modo(self):
        from unittest.mock import Mock

        widget = self._widget_com_setup_pendente()
        widget._buffer_setup = "saída parcial do setup"
        widget._inserir_ansi = Mock()
        widget._write_colored = Mock()
        widget._mark_input_start = Mock()
        try:
            widget._liberar_setup_por_timeout()

            self.assertFalse(widget._suprimindo_setup)
            self.assertIn(
                "saída parcial do setup",
                widget._inserir_ansi.call_args.args[0],
            )
            diagnostico = "".join(
                chamada.args[0]
                for chamada in widget._write_colored.call_args_list
            )
            self.assertIn("WinPTY", diagnostico)
        finally:
            widget.close()

    def test_watchdog_mostra_campos_diagnosticos_do_backend(self):
        from unittest.mock import Mock

        widget = self._widget_com_setup_pendente()
        widget._inserir_ansi = Mock()
        widget._write_colored = Mock()
        widget._mark_input_start = Mock()
        try:
            widget._ao_timeout_setup()
            diagnostico = "".join(
                chamada.args[0]
                for chamada in widget._write_colored.call_args_list
            )
            for valor in (
                "executável=",
                "existe=sim",
                "pid=4321",
                "vivo=sim",
                "agente_winpty=C:\\app\\_internal\\winpty-agent.exe",
                "motivo_fallback=teste",
            ):
                self.assertIn(valor, diagnostico)
        finally:
            widget.close()

    def test_qprocess_prompt_mostra_venv_e_cwd_apos_marcador(self):
        from unittest.mock import Mock

        widget = self._widget(tty=False)
        widget._venv_ativo = True
        widget.console.setPlainText("echo ok\n")
        widget._write_colored = Mock()
        widget._mark_input_start = Mock()
        widget._inserir_ansi = Mock()
        widget._detectar_pip_instalado = Mock()
        widget._detectar_servidor = Mock()
        cwd = os.path.abspath("projeto")
        try:
            widget.enviar_comando("echo ok")
            marcador = re.search(
                rb"(__HEN_CMD_DONE_[a-f0-9]+__)",
                widget._pty_backend.writes[-1],
            ).group(1).decode("ascii")

            widget._processar_saida(f"{marcador}{cwd}\r\n")

            texto_prompt = "".join(
                chamada.args[0]
                for chamada in widget._write_colored.call_args_list
            )
            self.assertIn(f"(.venv) PS {cwd}> ", texto_prompt)
        finally:
            widget.close()

    def test_sentinela_setup_dividida_em_chunks_e_reconhecida(self):
        from unittest.mock import Mock

        widget = self._widget_com_setup_pendente()
        widget._mostrar_header_limpo = Mock()
        try:
            widget._processar_saida("HEN_SETUP_")
            widget._mostrar_header_limpo.assert_not_called()

            widget._processar_saida("OK\r\nPS C:\\projeto> ")

            widget._mostrar_header_limpo.assert_called_once_with(
                prompt_natural="PS C:\\projeto>"
            )
            widget._setup_watchdog.stop.assert_called_once()
        finally:
            widget.close()

    def test_stderr_e_exibido_enquanto_setup_esta_sendo_suprimido(self):
        from unittest.mock import Mock
        from types import SimpleNamespace

        widget = self._widget_com_setup_pendente()
        widget.process = SimpleNamespace(
            readAllStandardError=lambda: SimpleNamespace(
                data=lambda: b"erro durante setup"
            )
        )
        widget._inserir_ansi = Mock()
        widget._mark_input_start = Mock()
        widget._detectar_pip_instalado = Mock()
        widget._detectar_servidor = Mock()
        try:
            widget._ler_erro()
            self.assertIn(
                "erro durante setup",
                widget._inserir_ansi.call_args.args[0],
            )
        finally:
            widget.close()

if __name__ == "__main__":
    unittest.main()
