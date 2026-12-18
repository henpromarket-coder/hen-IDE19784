#ao; test_ia_buscar.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import pathlib
import tempfile
import unittest

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias._regexes import _RE_FERR_BUSCAR
from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.ferramentas.ias_ferramentas import buscar_texto


class TestBuscarTexto(unittest.TestCase):
    def test_encontra_linha_com_caminho_relativo(self):
        with tempfile.TemporaryDirectory() as diretorio:
            raiz = pathlib.Path(diretorio)
            arquivo = raiz / "src" / "main.py"
            arquivo.parent.mkdir(parents=True)
            arquivo.write_text(
                "valor = 1\nprint(valor)\n",
                encoding="utf-8",
            )

            resultado = buscar_texto(raiz, "print(valor)")

        self.assertTrue(resultado["ok"])
        self.assertEqual(resultado["result_count"], 1)
        self.assertIn("src/main.py:2:", resultado["detail"])

    def test_ignora_venv_git_e_arquivo_binario(self):
        with tempfile.TemporaryDirectory() as diretorio:
            raiz = pathlib.Path(diretorio)
            (raiz / ".git").mkdir()
            (raiz / ".venv").mkdir()
            (raiz / ".git" / "registro.txt").write_text(
                "termo_unico",
                encoding="utf-8",
            )
            (raiz / ".venv" / "registro.txt").write_text(
                "termo_unico",
                encoding="utf-8",
            )
            (raiz / "codigo.py").write_text(
                "termo_unico\n",
                encoding="utf-8",
            )

            resultado = buscar_texto(raiz, "termo_unico")

        self.assertTrue(resultado["ok"])
        self.assertEqual(resultado["result_count"], 1)
        self.assertIn("codigo.py:1:", resultado["detail"])

    def test_consulta_vazia_retorna_falha(self):
        with tempfile.TemporaryDirectory() as diretorio:
            resultado = buscar_texto(pathlib.Path(diretorio), "  ")

        self.assertFalse(resultado["ok"])
        self.assertIn("Consulta vazia", resultado["summary"])

    def test_regex_reconhece_protocolo(self):
        coincidencia = _RE_FERR_BUSCAR.search(
            "Vou localizar agora.\nHEN-BUSCAR: MotorCalculo"
        )
        self.assertIsNotNone(coincidencia)
        self.assertEqual(coincidencia.group(1), "MotorCalculo")


if __name__ == "__main__":
    unittest.main()
