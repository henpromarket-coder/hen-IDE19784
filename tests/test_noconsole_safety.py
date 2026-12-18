#ao; test_noconsole_safety.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressões para inicialização sem console e processos Windows ocultos."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from COMPARTILHADO_.processos import processo_sem_console
from COMPARTILHADO_.processos.streams_seguras import (
    garantir_streams_seguros,
    habilitar_faulthandler_seguro,
)


_TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1]
    / "_NUCLEO_"
    / "APP"
    / "Boas_Vindas"
    / "template_pyside6.py"
)
_TEMPLATE_SPEC = importlib.util.spec_from_file_location(
    "hen_template_pyside6_tests", _TEMPLATE_PATH
)
_TEMPLATE_MODULE = importlib.util.module_from_spec(_TEMPLATE_SPEC)
_TEMPLATE_SPEC.loader.exec_module(_TEMPLATE_MODULE)


class SafeStdioTests(unittest.TestCase):
    def test_streams_ausentes_sao_substituidos_por_streams_utf8_nao_tty(self):
        streams = SimpleNamespace(
            frozen=True, stdout=None, stderr=None, stdin=None
        )

        ausentes = garantir_streams_seguros(streams)

        self.assertTrue(streams.frozen)
        self.assertEqual(ausentes, (True, True, True))
        for nome in ("stdout", "stderr", "stdin"):
            stream = getattr(streams, nome)
            self.assertEqual(stream.encoding.lower(), "utf-8")
            self.assertFalse(stream.isatty())
        streams.stdout.write("ok\n")
        streams.stderr.write("ok\n")
        streams.stdout.flush()
        streams.stderr.flush()
        streams.stdout.close()
        streams.stderr.close()
        streams.stdin.close()

    def test_bootstrap_roda_antes_de_importar_configuracao(self):
        main_path = Path(__file__).resolve().parents[1] / "main.py"
        source = main_path.read_text(encoding="utf-8")
        self.assertLess(
            source.index("garantir_streams_seguros("),
            source.index("from CONFIGURA_ import"),
        )

    def test_streams_existentes_sao_preservados(self):
        streams = SimpleNamespace(
            stdout=Mock(),
            stderr=Mock(),
            stdin=Mock(),
        )
        originais = (streams.stdout, streams.stderr, streams.stdin)

        self.assertEqual(garantir_streams_seguros(streams), (False, False, False))
        self.assertEqual(
            (streams.stdout, streams.stderr, streams.stdin), originais
        )

    def test_faulthandler_recebe_apenas_handle_valido(self):
        faulthandler = SimpleNamespace(enable=Mock())
        with tempfile.TemporaryFile(mode="w+") as arquivo:
            self.assertTrue(
                habilitar_faulthandler_seguro(faulthandler, arquivo)
            )
            faulthandler.enable.assert_called_once_with(
                file=arquivo, all_threads=True
            )

        faulthandler.enable.reset_mock()
        self.assertFalse(habilitar_faulthandler_seguro(faulthandler, None))
        faulthandler.enable.assert_not_called()

    def test_opcoes_windows_definem_handles_e_create_no_window(self):
        startupinfo = SimpleNamespace(dwFlags=0, wShowWindow=None)
        with (
            patch.object(processo_sem_console.sys, "platform", "win32"),
            patch.object(
                processo_sem_console.subprocess,
                "STARTUPINFO",
                return_value=startupinfo,
                create=True,
            ),
            patch.object(
                processo_sem_console.subprocess,
                "STARTF_USESHOWWINDOW",
                1,
                create=True,
            ),
            patch.object(
                processo_sem_console.subprocess, "SW_HIDE", 0, create=True
            ),
            patch.object(
                processo_sem_console.subprocess,
                "CREATE_NO_WINDOW",
                0x08000000,
                create=True,
            ),
        ):
            opcoes = processo_sem_console.opcoes_processo_sem_console()

        self.assertIs(opcoes["stdin"], subprocess.DEVNULL)
        self.assertIs(opcoes["stdout"], subprocess.DEVNULL)
        self.assertIs(opcoes["stderr"], subprocess.DEVNULL)
        self.assertEqual(opcoes["creationflags"], 0x08000000)
        self.assertIs(opcoes["startupinfo"], startupinfo)
        self.assertEqual(startupinfo.dwFlags, 1)

    def test_execucao_real_com_stdio_seguro_e_captura_de_saida(self):
        resultado = subprocess.run(
            [sys.executable, "-c", "print('ok')"],
            capture_output=True,
            text=True,
            timeout=5,
            **processo_sem_console.opcoes_processo_sem_console(
                capturar_saida=True
            ),
        )
        self.assertEqual(resultado.returncode, 0)
        self.assertEqual(resultado.stdout.strip(), "ok")


class FrozenResourcePathTests(unittest.TestCase):
    def test_template_usa_meipass_quando_esta_empacotado(self):
        with tempfile.TemporaryDirectory() as temporary:
            raiz = Path(temporary) / "bundle"
            modelo = raiz / "_template_pyside6"
            modelo.mkdir(parents=True)
            executavel = Path(temporary) / "henIDE.exe"
            executavel.touch()
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", str(raiz), create=True),
                patch.object(sys, "executable", str(executavel)),
            ):
                self.assertEqual(
                    _TEMPLATE_MODULE.caminho_template(), modelo
                )

    def test_template_empacotado_tem_fallback_ao_lado_do_executavel(self):
        with tempfile.TemporaryDirectory() as temporary:
            pasta_exe = Path(temporary)
            modelo = pasta_exe / "_template_pyside6"
            modelo.mkdir()
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", str(pasta_exe / "bundle"), create=True),
                patch.object(sys, "executable", str(pasta_exe / "henIDE.exe")),
            ):
                self.assertEqual(
                    _TEMPLATE_MODULE.caminho_template(), modelo
                )


if __name__ == "__main__":
    unittest.main()
