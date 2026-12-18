#ao; test_file_tree_icones_temas.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Regressions for async folder tooltips and headless File Tree behavior."""

import importlib.util
import os
import shutil
import sys
import unittest
from pathlib import Path
from uuid import uuid4

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HELPER_PATH = Path(__file__).parents[1] / "_NUCLEO_" / "FILE_TREE" / "_tooltip_pastas.py"
_SPEC = importlib.util.spec_from_file_location("_file_tree_tooltip_pastas", _HELPER_PATH)
_HELPER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_HELPER)
CacheTooltipPastas = _HELPER.CacheTooltipPastas
contar_conteudo_pasta = _HELPER.contar_conteudo_pasta
formatar_resumo_pasta = _HELPER.formatar_resumo_pasta


class FileTreeFolderTooltipTests(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(__file__).parent / f".file_tree_tooltip_{uuid4().hex}"
        self.pasta.mkdir()

    def tearDown(self):
        shutil.rmtree(self.pasta, ignore_errors=True)

    def test_conta_subpastas_arquivos_e_bytes_recursivamente(self):
        subpasta = self.pasta / "subpasta"
        subpasta.mkdir()
        (self.pasta / "a.txt").write_bytes(b"abc")
        (subpasta / "b.bin").write_bytes(b"12345")

        self.assertEqual(
            contar_conteudo_pasta(str(self.pasta)),
            {"pastas": 1, "arquivos": 2, "bytes": 8, "truncado": False},
        )

    def test_pasta_vazia_tem_contagens_zero(self):
        resultado = contar_conteudo_pasta(str(self.pasta))
        self.assertEqual(
            resultado,
            {"pastas": 0, "arquivos": 0, "bytes": 0, "truncado": False},
        )
        self.assertEqual(
            formatar_resumo_pasta(resultado, lambda tamanho: f"{tamanho} B"),
            "Pasta vazia • 0 B",
        )

    def test_ignora_link_simbolico_quebrado(self):
        link = self.pasta / "link-quebrado"
        try:
            os.symlink(self.pasta / "inexistente", link)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink não disponível neste sistema: {exc}")

        self.assertEqual(
            contar_conteudo_pasta(str(self.pasta)),
            {"pastas": 0, "arquivos": 0, "bytes": 0, "truncado": False},
        )

    def test_limite_de_entradas_marca_resultado_truncado(self):
        for nome in ("a.txt", "b.txt", "c.txt"):
            (self.pasta / nome).write_text(nome, encoding="utf-8")

        resultado = contar_conteudo_pasta(str(self.pasta), limite=2)

        self.assertEqual(resultado["arquivos"], 2)
        self.assertTrue(resultado["truncado"])
        resumo = formatar_resumo_pasta(
            resultado,
            lambda tamanho: f"{tamanho} B",
        )
        self.assertIn("Contagem e tamanho parciais", resumo)
        self.assertIn("≥ 2 arquivos", resumo)

    def test_cache_acerta_ate_ttl_e_expira_depois(self):
        agora = [100.0]
        cache = CacheTooltipPastas(ttl=20.0, relogio=lambda: agora[0])
        texto = "3 arquivos<br>12 B"
        cache.guardar(str(self.pasta), texto)

        self.assertEqual(cache.obter(str(self.pasta)), texto)
        agora[0] = 119.9
        self.assertEqual(cache.obter(str(self.pasta)), texto)
        agora[0] = 120.0
        self.assertIsNone(cache.obter(str(self.pasta)))

    def test_invalida_caminho_e_pastas_ancestrais_relacionadas(self):
        subpasta = self.pasta / "subpasta"
        subpasta.mkdir()
        cache = CacheTooltipPastas()
        cache.guardar(str(self.pasta), "resumo pai")
        cache.guardar(str(subpasta), "resumo filho")

        cache.invalidar(str(subpasta))

        self.assertIsNone(cache.obter(str(self.pasta)))
        self.assertIsNone(cache.obter(str(subpasta)))

    def test_calculo_headless_nao_importa_o_stack_grafico_qt(self):
        resultado = contar_conteudo_pasta(str(self.pasta))

        self.assertEqual(resultado["bytes"], 0)
        self.assertNotIn("PySide6.QtWidgets", sys.modules)


if __name__ == "__main__":
    unittest.main()
