#ao; test_ambiente_python_projeto.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import tempfile
import unittest
from pathlib import Path

from COMPARTILHADO_.processos.ambiente_python_projeto import (
    limpar_ambiente_python_herdado,
    preparar_ambiente_python_projeto,
)


class AmbientePythonProjetoTests(unittest.TestCase):
    def test_remove_variaveis_python_da_ide_e_prioriza_venv_do_projeto(self):
        with tempfile.TemporaryDirectory() as tmp:
            python_exe = Path(tmp) / "projeto" / ".venv" / "Scripts" / "python.exe"
            venv_ide = Path(tmp) / "ide_venv"
            bin_ide = venv_ide / ("Scripts" if os.name == "nt" else "bin")
            path_base = os.pathsep.join((str(bin_ide), "SYSTEM_PATH"))
            ambiente_base = {
                "PATH": path_base,
                "PYTHONPATH": "C:\\IDE\\venv\\Lib\\site-packages",
                "PYTHONHOME": "C:\\IDE\\venv",
                "PYTHONUSERBASE": "C:\\Users\\user\\Python",
                "VIRTUAL_ENV": str(venv_ide),
                "APPDATA": "C:\\Users\\user\\AppData\\Roaming",
            }

            ambiente = preparar_ambiente_python_projeto(
                str(python_exe), ambiente_base
            )

            self.assertEqual(
                ambiente["VIRTUAL_ENV"],
                str(python_exe.parent.parent),
            )
            self.assertEqual(
                ambiente["PATH"].split(os.pathsep)[0],
                str(python_exe.parent),
            )
            self.assertEqual(
                ambiente["PATH"].split(os.pathsep)[1],
                "SYSTEM_PATH",
            )
            for chave in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE"):
                self.assertNotIn(chave, ambiente)
            self.assertEqual(ambiente["APPDATA"], ambiente_base["APPDATA"])
            self.assertIn("PYTHONPATH", ambiente_base)

    def test_terminal_sem_projeto_nao_herda_venv_da_ide(self):
        with tempfile.TemporaryDirectory() as tmp:
            venv_ide = Path(tmp) / "ide_venv"
            bin_ide = venv_ide / ("Scripts" if os.name == "nt" else "bin")
            ambiente = limpar_ambiente_python_herdado({
                "PATH": os.pathsep.join((str(bin_ide), "SYSTEM_PATH")),
                "VIRTUAL_ENV": str(venv_ide),
                "PYTHONPATH": "IDE_SITE_PACKAGES",
            })

            self.assertEqual(ambiente["PATH"], "SYSTEM_PATH")
            self.assertNotIn("VIRTUAL_ENV", ambiente)
            self.assertNotIn("PYTHONPATH", ambiente)

    def test_rejeita_executavel_vazio(self):
        with self.assertRaises(ValueError):
            preparar_ambiente_python_projeto("")


if __name__ == "__main__":
    unittest.main()
