#ao; test_layout_preferencias.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import os
import tempfile
import unittest

from _NUCLEO_.APP.layout_preferencias import resolver_tema_json


class TestResolverTemaJson(unittest.TestCase):
    def test_prefere_tema_salvo_existente(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tema:
            caminho_tema = tema.name
        self.addCleanup(os.remove, caminho_tema)

        self.assertEqual(
            resolver_tema_json({"tema_json": caminho_tema}, "/tema/padrao.json"),
            caminho_tema,
        )

    def test_usa_tema_padrao_quando_tema_salvo_nao_existe(self):
        self.assertEqual(
            resolver_tema_json({"tema_json": "/tema/inexistente.json"}, "/tema/padrao.json"),
            "/tema/padrao.json",
        )
