import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from _MOTORES_.SAC.configuracao import ConfiguracaoSAC
from _MOTORES_.SAC.formatar_codigo import (
    aplicar_cabecalho_arquivo,
    atualizar_cabecalhos,
)


_CFG = {
    "nome": True,
    "marcador": "ao:",
    "texto": "Texto do usuário\nSegunda linha",
    "extensoes": [".py", ".md"],
}


class CabecalhosTests(unittest.TestCase):
    def test_atualiza_bloco_apos_conteudo_sem_duplicar(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "main.py"
            arquivo.write_text(
                "from os import name\n"
                "# main.py\n"
                "#: ─────/─────\n"
                "#: texto antigo\n"
                "#: ─────/─────\n"
                "print(name)\n",
                encoding="utf-8",
            )
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                total, atualizados, erros = atualizar_cabecalhos(raiz)
                conteudo = arquivo.read_text(encoding="utf-8")
                total2, atualizados2, erros2 = atualizar_cabecalhos(raiz)

            self.assertEqual((total, atualizados, erros), (1, 1, []))
            self.assertEqual((total2, atualizados2, erros2), (1, 0, []))
            self.assertEqual(conteudo.count("#ao: main.py"), 1)
            self.assertIn("#: Texto do usuário\n#: Segunda linha", conteudo)
            self.assertLess(conteudo.index("#ao: main.py"), conteudo.index("from os import name"))
            self.assertLess(conteudo.index("#ao: main.py"), conteudo.index("#: ─"))
            self.assertIn("from os import name\n", conteudo)
            self.assertIn("print(name)\n", conteudo)
            self.assertNotIn("texto antigo", conteudo)

    def test_markdown_uses_html_comments(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "README.md"
            arquivo.write_text("# conteúdo\n", encoding="utf-8")
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                self.assertTrue(aplicar_cabecalho_arquivo(arquivo, raiz))
            conteudo = arquivo.read_text(encoding="utf-8")
            self.assertIn("<!-- README.md -->", conteudo)
            self.assertIn("<!-- Texto do usuário -->", conteudo)
            self.assertTrue(conteudo.endswith("# conteúdo\n"))

    def test_javascript_usa_comentarios_slash_e_marcador(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "app.js"
            arquivo.write_text("console.log('ok')\n", encoding="utf-8")
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value={**_CFG, "extensoes": [".js"]},
            ):
                self.assertTrue(aplicar_cabecalho_arquivo(arquivo, raiz))
            conteudo = arquivo.read_text(encoding="utf-8")
            self.assertTrue(conteudo.startswith("// app.js\n"))
            self.assertIn("// ─", conteudo)
            self.assertIn("// Texto do usuário", conteudo)
            self.assertTrue(conteudo.endswith("\n\nconsole.log('ok')\n"))

    def test_txt_e_js_geram_marcador_fonte(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            txt = raiz / "requirements.txt"
            js = raiz / "app.js"
            txt.write_text("flask\n", encoding="utf-8")
            js.write_text("const app = true;\n", encoding="utf-8")
            config = {
                **_CFG,
                "marcador": "ao;",
                "texto": "Texto",
                "extensoes": [".txt", ".js"],
            }
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=config,
            ):
                atualizar_cabecalhos(raiz)
            texto = txt.read_text(encoding="utf-8")
            javascript = js.read_text(encoding="utf-8")
            self.assertTrue(texto.startswith("# requirements.txt\n"))
            self.assertIn("# Texto\n", texto)
            self.assertNotIn("#ao;", texto)
            self.assertNotIn("#:", texto)
            self.assertTrue(javascript.startswith("// app.js\n"))
            self.assertIn("// Texto\n", javascript)
            self.assertNotIn("//ao;", javascript)
            self.assertNotIn("//:", javascript)

    def test_preserva_caracteres_marker_no_texto_configurado(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "notes.txt"
            arquivo.write_text("corpo\n", encoding="utf-8")
            config = {
                **_CFG,
                "marcador": "ao;",
                "texto": "Use ao; ou : dentro do texto",
                "extensoes": [".txt"],
            }
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=config,
            ):
                aplicar_cabecalho_arquivo(arquivo, raiz)
            conteudo = arquivo.read_text(encoding="utf-8")
            self.assertIn("# Use ao; ou : dentro do texto\n", conteudo)
            self.assertNotIn("#:", conteudo)

    def test_preserva_e_reporta_candidato_ambiguo(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "main.py"
            original = "# notas.py\nprint('não apagar')\n"
            arquivo.write_text(original, encoding="utf-8")
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                total, atualizados, erros = atualizar_cabecalhos(raiz)
            self.assertEqual((total, atualizados), (1, 0))
            self.assertEqual(len(erros), 1)
            self.assertIn("conteúdo foi preservado", erros[0])
            self.assertEqual(arquivo.read_text(encoding="utf-8"), original)

    def test_preserva_shebang_e_cookie_de_codificacao(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "main.py"
            arquivo.write_text(
                "#!/usr/bin/env python\n# coding: utf-8\nprint('ok')\n",
                encoding="utf-8",
            )
            config = {**_CFG, "texto": "", "marcador": False}
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=config,
            ):
                atualizar_cabecalhos(raiz)
            linhas = arquivo.read_text(encoding="utf-8").splitlines()
            self.assertEqual(linhas[:3], [
                "#!/usr/bin/env python",
                "# coding: utf-8",
                "# main.py",
            ])

    def test_migra_cabecalho_legado_com_icone(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            arquivo = raiz / "main.py"
            arquivo.write_text("# 📁 main.py\n\nprint('ok')\n", encoding="utf-8")
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                atualizar_cabecalhos(raiz)
            conteudo = arquivo.read_text(encoding="utf-8")
            self.assertNotIn("📁", conteudo)
            self.assertEqual(conteudo.count("#ao: main.py"), 1)

    def test_migra_cabecalho_legado_com_caminho_relativo(self):
        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            pasta = raiz / "_MOTORES_" / "EDITORES"
            pasta.mkdir(parents=True)
            arquivo = pasta / "painel.py"
            arquivo.write_text(
                "# 📁 _MOTORES_/EDITORES/painel.py\n"
                "import os\n",
                encoding="utf-8",
            )
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                total, atualizados, erros = atualizar_cabecalhos(raiz)
            conteudo = arquivo.read_text(encoding="utf-8")
            self.assertEqual((total, atualizados, erros), (1, 1, []))
            self.assertTrue(conteudo.startswith("#ao: painel.py\n"))
            self.assertIn("import os\n", conteudo)

    def test_migra_marcador_legado_sem_descartar_extensoes_padrao(self):
        with tempfile.TemporaryDirectory() as temporario:
            arquivo = Path(temporario) / "sac.json"
            arquivo.write_text(
                json.dumps({
                    "cabecalhos": {
                        "nome": True,
                        "nome_marcador": "al:",
                        "texto_marcador": False,
                    }
                }),
                encoding="utf-8",
            )
            config = ConfiguracaoSAC(arquivo)
            self.assertEqual(config.obter("cabecalhos", "marcador"), "al:")
            self.assertEqual(
                config.obter("cabecalhos", "extensoes"),
                [".hen", ".py", ".txt", ".md", ".html", ".js"],
            )

    def test_templates_aplicam_o_mesmo_cabecalho_sac(self):
        from COMPARTILHADO_.projeto_arquivos import criar_arquivos_projeto

        with tempfile.TemporaryDirectory() as temporario:
            raiz = Path(temporario)
            with patch(
                "_MOTORES_.SAC.formatar_codigo._cfg_cabecalhos",
                return_value=_CFG,
            ):
                criar_arquivos_projeto(
                    str(raiz),
                    [{
                        "tipo": "arquivo",
                        "nome": "main",
                        "ext": ".py",
                        "conteudo": "print('template')",
                    }],
                )
            conteudo = (raiz / "main.py").read_text(encoding="utf-8")
            self.assertTrue(conteudo.startswith("#ao: main.py\n"))
            self.assertIn("print('template')", conteudo)


if __name__ == "__main__":
    unittest.main()
