#ao; test_sac_configuracao_cabecalhos.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from _MOTORES_.SAC import formatar_codigo
from _MOTORES_.SAC.configuracao import (
    ConfiguracaoSAC,
    normalizar_marcador_cabecalho,
)


class TestConfiguracaoCabecalhos(unittest.TestCase):
    def test_marcador_valido_e_normalizado(self):
        self.assertEqual(normalizar_marcador_cabecalho("al:"), "al:")
        self.assertEqual(normalizar_marcador_cabecalho("al;"), "al;")
        self.assertEqual(normalizar_marcador_cabecalho("x"), "")
        self.assertEqual(normalizar_marcador_cabecalho("zz:"), "")
        self.assertEqual(normalizar_marcador_cabecalho(False), "")
        self.assertEqual(normalizar_marcador_cabecalho(None), "")

    def test_padrao_tem_secao_cabecalhos(self):
        with tempfile.TemporaryDirectory() as diretorio:
            cfg = ConfiguracaoSAC(pathlib.Path(diretorio) / "sac.json")
        self.assertTrue(cfg.obter("cabecalhos", "nome"))
        self.assertEqual(cfg.obter("cabecalhos", "texto"), "")
        self.assertFalse(cfg.obter("cabecalhos", "nome_marcador"))

    def test_le_json_de_sac_com_comentarios(self):
        with tempfile.TemporaryDirectory() as diretorio:
            caminho = pathlib.Path(diretorio) / "sac.json"
            caminho.write_text(
                '// comentario\n{\n  "cabecalhos": {\n    // tag azul\n    "nome_marcador": "al:",\n    "texto": "Olá!"\n  }\n}\n',
                encoding="utf-8",
            )
            cfg = ConfiguracaoSAC(caminho)
        self.assertEqual(cfg.obter("cabecalhos", "nome_marcador"), "al:")
        self.assertEqual(cfg.obter("cabecalhos", "texto"), "Olá!")
        self.assertTrue(cfg.obter("cabecalhos", "nome"))

    def test_fallback_para_nucleo_json_legado(self):
        with tempfile.TemporaryDirectory() as diretorio:
            pasta = pathlib.Path(diretorio)
            (pasta / "nucleo.json").write_text(
                '// legado\n{"formatar": {"pastas_ignorar": ["docs"]}}\n',
                encoding="utf-8",
            )
            cfg = ConfiguracaoSAC(pasta / "sac.json")
        self.assertEqual(cfg.obter("formatar", "pastas_ignorar"), ["docs"])

    def test_template_sac_json_e_valido(self):
        import re

        caminho = (
            pathlib.Path(__file__).resolve().parent.parent
            / "CONFIGURA_" / "sac.json"
        )
        texto = caminho.read_text(encoding="utf-8")
        limpo = re.sub(
            r'"(?:[^"\\]|\\.)*"|//[^\n]*',
            lambda m: m.group(0) if m.group(0).startswith('"') else "",
            texto,
        )
        dados = json.loads(limpo)
        self.assertIn("cabecalhos", dados)
        self.assertTrue(dados["cabecalhos"]["nome"])
        self.assertEqual(dados["cabecalhos"]["texto"], "")
        self.assertFalse(dados["cabecalhos"]["nome_marcador"])
        self.assertFalse(dados["cabecalhos"]["texto_marcador"])

    def test_edicao_externa_do_sac_json_e_lida_sem_reiniciar(self):
        with tempfile.TemporaryDirectory() as diretorio:
            caminho = pathlib.Path(diretorio) / "sac.json"
            caminho.write_text(
                json.dumps({"cabecalhos": {"texto": ""}}), encoding="utf-8"
            )
            cfg = ConfiguracaoSAC(caminho)
            self.assertEqual(cfg.obter("cabecalhos", "texto"), "")
            caminho.write_text(
                json.dumps({"cabecalhos": {"texto": "Editado", "nome": True}}),
                encoding="utf-8",
            )
            self.assertEqual(cfg.obter("cabecalhos", "texto"), "Editado")
            self.assertTrue(cfg.obter("cabecalhos", "nome"))

    def test_salvar_preserva_edicao_externa(self):
        with tempfile.TemporaryDirectory() as diretorio:
            caminho = pathlib.Path(diretorio) / "sac.json"
            caminho.write_text(
                json.dumps({"cabecalhos": {"texto": ""}}), encoding="utf-8"
            )
            cfg = ConfiguracaoSAC(caminho)
            caminho.write_text(
                json.dumps({"cabecalhos": {"texto": "Novo texto"}}),
                encoding="utf-8",
            )
            cfg.salvar({"diagnostico": {"limite_linhas_funcao": 70}})
            gravado = json.loads(caminho.read_text(encoding="utf-8"))
            self.assertEqual(gravado["cabecalhos"]["texto"], "Novo texto")
            self.assertEqual(gravado["diagnostico"]["limite_linhas_funcao"], 70)

    def test_config_antiga_recebe_padrao_cabecalhos(self):
        with tempfile.TemporaryDirectory() as diretorio:
            caminho = pathlib.Path(diretorio) / "sac.json"
            caminho.write_text(
                json.dumps({"diagnostico": {"limite_linhas_funcao": 80}}),
                encoding="utf-8",
            )
            cfg = ConfiguracaoSAC(caminho)
        self.assertEqual(cfg.obter("diagnostico", "limite_linhas_funcao"), 80)
        self.assertTrue(cfg.obter("cabecalhos", "nome"))


class TestCabecalhosFormatar(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = pathlib.Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _gravar_config(self, cabecalhos):
        caminho = self.raiz / "sac.json"
        caminho.write_text(
            json.dumps({"cabecalhos": cabecalhos}), encoding="utf-8"
        )
        return ConfiguracaoSAC(caminho)

    def _executar(self, caminho, cfg):
        with patch(
            "_MOTORES_.SAC.configuracao.sac_config_global", return_value=cfg
        ):
            return formatar_codigo._inserir_nome_no_topo(
                caminho, self.raiz, estrito=True
            )

    def _arquivo(self, relativo, conteudo=""):
        arquivo = self.raiz / relativo
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(conteudo, encoding="utf-8")
        return arquivo

    def test_padrao_so_nome_sem_texto_nem_marcador(self):
        cfg = self._gravar_config({"nome": True})
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "# pasta/arquivo.py\nx = 1\n",
        )

    def test_nome_sem_emoji_na_pasta(self):
        cfg = self._gravar_config({"nome": True, "nome_marcador": False})
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        mudou = self._executar(arquivo, cfg)

        self.assertTrue(mudou)
        texto = arquivo.read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("# pasta/arquivo.py\nx = 1\n"))
        self.assertNotIn("📁", texto)

    def test_nome_na_raiz(self):
        cfg = self._gravar_config({"nome": True, "nome_marcador": False})
        arquivo = self._arquivo("principal.py", "x = 1\n")

        self._executar(arquivo, cfg)
        self.assertEqual(
            arquivo.read_text(encoding="utf-8"), "# principal.py\nx = 1\n"
        )

    def test_marcador_nome_sozinho_fecha_com_fim(self):
        cfg = self._gravar_config(
            {"nome": True, "nome_marcador": "al;", "texto": ""}
        )
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "#al; pasta/arquivo.py\n#fim:\nx = 1\n",
        )

    def test_texto_com_mesmo_marcador_usa_atalho(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": "al:",
            "texto": "Olá!\nMeu nome é Henrique",
            "texto_marcador": "al:",
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "#al: pasta/arquivo.py\n"
            "#: Olá!\n"
            "#: Meu nome é Henrique\n"
            "#fim:\n"
            "x = 1\n",
        )

    def test_texto_sem_marcador_usa_aspas_triplas_em_python(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": False,
            "texto": "Olá!\nMeu nome é Henrique",
            "texto_marcador": False,
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "# pasta/arquivo.py\n"
            '"""\n'
            "Olá!\n"
            "Meu nome é Henrique\n"
            '"""\n'
            "#fim:\n"
            "x = 1\n",
        )

    def test_texto_sem_marcador_usa_comentario_em_txt(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": False,
            "texto": "Olá!\nMeu nome é Henrique",
            "texto_marcador": False,
        })
        arquivo = self._arquivo("pasta/notas.txt", "conteúdo\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "# pasta/notas.txt\n# Olá!\n# Meu nome é Henrique\n"
            "#fim:\nconteúdo\n",
        )

    def test_quebra_linha_apos_cabecalho(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": False,
            "quebra_linha": True,
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "# pasta/arquivo.py\n\nx = 1\n",
        )

    def test_atualiza_cabecalho_antigo_com_emoji(self):
        cfg = self._gravar_config({"nome": True, "nome_marcador": False})
        arquivo = self._arquivo(
            "pasta/arquivo.py", "# 📁 pasta/arquivo.py\nx = 1\n"
        )

        mudou = self._executar(arquivo, cfg)

        self.assertTrue(mudou)
        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "# pasta/arquivo.py\nx = 1\n",
        )

    def test_reconhece_tag_antes_do_nome_sem_duplicar(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": "al:",
            "texto": "Olá!",
            "texto_marcador": "al:",
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._executar(arquivo, cfg)
        esperado = arquivo.read_text(encoding="utf-8")

        mudou = self._executar(arquivo, cfg)

        self.assertFalse(mudou)
        self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)

    def test_idempotente_com_texto_triplo(self):
        cfg = self._gravar_config({
            "nome": True,
            "texto": "Olá!",
            "texto_marcador": False,
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._executar(arquivo, cfg)
        esperado = arquivo.read_text(encoding="utf-8")

        mudou = self._executar(arquivo, cfg)

        self.assertFalse(mudou)
        self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)

    def test_nome_desativado_remove_cabecalho_existente(self):
        cfg = self._gravar_config({"nome": False, "texto": ""})
        arquivo = self._arquivo(
            "pasta/arquivo.py", "# 📁 pasta/arquivo.py\nx = 1\n"
        )

        self._executar(arquivo, cfg)

        self.assertEqual(arquivo.read_text(encoding="utf-8"), "x = 1\n")

    def test_preserva_shebang_e_cookie(self):
        cfg = self._gravar_config({"nome": True})
        arquivo = self._arquivo(
            "pasta/script.py",
            "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\nprint(1)\n",
        )

        self._executar(arquivo, cfg)

        self.assertEqual(
            arquivo.read_text(encoding="utf-8"),
            "#!/usr/bin/env python\n"
            "# -*- coding: utf-8 -*-\n"
            "# pasta/script.py\n"
            "print(1)\n",
        )

    def test_cliques_repetidos_marcador_sao_idempotentes(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": "al:",
            "texto": "Olá!",
            "texto_marcador": "al:",
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._executar(arquivo, cfg)
        esperado = arquivo.read_text(encoding="utf-8")
        for _ in range(5):
            self.assertFalse(self._executar(arquivo, cfg))
        self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)
        self.assertEqual(esperado.count("Olá!"), 1)
        self.assertEqual(esperado.count("#fim:"), 1)

    def test_cliques_repetidos_sem_nome_nao_duplicam_texto(self):
        for nome_arquivo, marcador in (
            ("pasta/arquivo.py", False),
            ("pasta/notas.txt", False),
            ("pasta/arquivo.py", "vo;"),
        ):
            cfg = self._gravar_config({
                "nome": False,
                "texto": "Texto do topo",
                "texto_marcador": marcador,
            })
            arquivo = self._arquivo(nome_arquivo, "conteudo\n")
            self._executar(arquivo, cfg)
            esperado = arquivo.read_text(encoding="utf-8")
            for _ in range(4):
                self.assertFalse(self._executar(arquivo, cfg))
            self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)
            self.assertEqual(esperado.count("Texto do topo"), 1)

    def test_texto_vazio_remove_texto_e_fim_antigos(self):
        casos = (
            ("pasta/arquivo.py", {"nome": True, "texto_marcador": "al:"}),
            ("pasta/arquivo.py", {"nome": True, "texto_marcador": False}),
            ("pasta/notas.txt", {"nome": True, "texto_marcador": False}),
            ("pasta/notas.txt", {"nome": False, "texto_marcador": "al:"}),
            ("pasta/arquivo.py", {"nome": False, "texto_marcador": "al:"}),
        )
        for nome_arquivo, base in casos:
            com_texto = dict(base, texto="Olá!\nLinha 2")
            cfg = self._gravar_config(com_texto)
            arquivo = self._arquivo(nome_arquivo, "conteudo = 1\n")
            self._executar(arquivo, cfg)
            sem_texto = dict(base, texto="")
            cfg_vazio = self._gravar_config(sem_texto)
            self._executar(arquivo, cfg_vazio)
            texto = arquivo.read_text(encoding="utf-8")
            self.assertNotIn("Olá!", texto)
            self.assertNotIn("Linha 2", texto)
            self.assertNotIn("#fim:", texto)
            self.assertNotIn('"""', texto)
            if base["nome"]:
                self.assertEqual(texto, f"# {nome_arquivo}\nconteudo = 1\n")
            else:
                self.assertEqual(texto, "conteudo = 1\n")

    def test_mudar_texto_substitui_bloco_antigo(self):
        for nome_arquivo, marcador in (
            ("pasta/arquivo.py", "al:"),
            ("pasta/arquivo.py", False),
            ("pasta/notas.txt", False),
        ):
            cfg_antigo = self._gravar_config({
                "nome": True,
                "texto": "Texto antigo",
                "texto_marcador": marcador,
            })
            arquivo = self._arquivo(nome_arquivo, "conteudo\n")
            self._executar(arquivo, cfg_antigo)
            cfg_novo = self._gravar_config({
                "nome": True,
                "texto": "Texto novo",
                "texto_marcador": marcador,
            })
            self._executar(arquivo, cfg_novo)
            texto = arquivo.read_text(encoding="utf-8")
            self.assertNotIn("Texto antigo", texto)
            self.assertEqual(texto.count("Texto novo"), 1)
            self.assertEqual(texto.count("#fim:"), 1)
            self.assertFalse(self._executar(arquivo, cfg_novo))

    def test_desligar_tudo_remove_cabecalho_e_fim(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": "al:",
            "texto": "Olá!",
            "texto_marcador": "al:",
            "quebra_linha": True,
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._executar(arquivo, cfg)
        cfg_vazio = self._gravar_config({
            "nome": False,
            "nome_marcador": False,
            "texto": "",
            "texto_marcador": False,
            "quebra_linha": False,
        })
        self._executar(arquivo, cfg_vazio)
        self.assertEqual(arquivo.read_text(encoding="utf-8"), "x = 1\n")

    def test_limpa_blocos_duplicados_antigos(self):
        cfg = self._gravar_config({
            "nome": True,
            "texto": "Olá!",
            "texto_marcador": "al:",
        })
        arquivo = self._arquivo(
            "pasta/arquivo.py",
            "# pasta/arquivo.py\n"
            "#al: Olá!\n#fim:\n"
            "#al: Olá!\n#fim:\n"
            "x = 1\n",
        )
        self._executar(arquivo, cfg)
        texto = arquivo.read_text(encoding="utf-8")
        self.assertEqual(texto.count("Olá!"), 1)
        self.assertEqual(texto.count("#fim:"), 1)
        self.assertTrue(texto.endswith("x = 1\n"))

    def test_toggle_marcador_e_quebra_linha_nao_duplica(self):
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        configs = (
            {"nome": True, "texto": "Olá!", "texto_marcador": False,
             "quebra_linha": True},
            {"nome": True, "texto": "Olá!", "texto_marcador": "al:",
             "quebra_linha": False},
            {"nome": True, "texto": "", "quebra_linha": True},
            {"nome": True, "texto": "", "quebra_linha": False},
        )
        for opcoes in configs:
            cfg = self._gravar_config(opcoes)
            self._executar(arquivo, cfg)
            esperado = arquivo.read_text(encoding="utf-8")
            self.assertFalse(self._executar(arquivo, cfg))
            self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)
            self.assertLessEqual(esperado.count("Olá!"), 1)
            self.assertLessEqual(esperado.count("#fim:"), 1)

    def test_marcadores_diferentes_nome_e_texto(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": "al:",
            "texto": "Olá!",
            "texto_marcador": "vo;",
        })
        arquivo = self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._executar(arquivo, cfg)
        esperado = arquivo.read_text(encoding="utf-8")
        self.assertEqual(
            esperado,
            "#al: pasta/arquivo.py\n"
            "#fim:\n"
            "#vo; Olá!\n"
            "#fim:\n"
            "x = 1\n",
        )
        self.assertFalse(self._executar(arquivo, cfg))
        self.assertEqual(arquivo.read_text(encoding="utf-8"), esperado)

    def test_atualizar_projeto_repetido_nao_reescreve(self):
        cfg = self._gravar_config({
            "nome": True,
            "nome_marcador": False,
            "texto": "Topo",
            "texto_marcador": "al:",
        })
        self._arquivo("pasta/arquivo.py", "x = 1\n")
        self._arquivo("pasta/notas.txt", "conteudo\n")
        with patch(
            "_MOTORES_.SAC.configuracao.sac_config_global", return_value=cfg
        ):
            primeiro = formatar_codigo.atualizar_cabecalhos(self.raiz)
            segundo = formatar_codigo.atualizar_cabecalhos(self.raiz)
        self.assertEqual(primeiro[0], 2)
        self.assertEqual(primeiro[1], 2)
        self.assertEqual(primeiro[2], [])
        self.assertEqual(segundo, (2, 0, []))

    def test_remove_bloco_legado_sac_begin_end(self):
        cfg = self._gravar_config({
            "nome": True,
            "texto": "Novo",
            "texto_marcador": False,
        })
        arquivo = self._arquivo(
            "pasta/arquivo.txt",
            "# pasta/arquivo.txt\n"
            "# SAC:BEGIN\n"
            "# Antigo\n"
            "# SAC:END\n"
            "conteudo\n",
        )
        self._executar(arquivo, cfg)
        texto = arquivo.read_text(encoding="utf-8")
        self.assertNotIn("Antigo", texto)
        self.assertNotIn("SAC:BEGIN", texto)
        self.assertEqual(texto.count("Novo"), 1)

    def test_reconhece_formatos_de_cabecalho(self):
        self.assertTrue(
            formatar_codigo._eh_cabecalho_arquivo("# pasta/arquivo.py")
        )
        self.assertTrue(
            formatar_codigo._eh_cabecalho_arquivo("#al: pasta/arquivo.py")
        )
        self.assertTrue(
            formatar_codigo._eh_cabecalho_arquivo("#al; pasta/arquivo.py")
        )
        self.assertTrue(
            formatar_codigo._eh_cabecalho_arquivo("# 📁 pasta/arquivo.py")
        )
        self.assertTrue(formatar_codigo._eh_cabecalho_arquivo("# main.py"))
        self.assertFalse(
            formatar_codigo._eh_cabecalho_arquivo("#: Olá!")
        )
        self.assertFalse(
            formatar_codigo._eh_cabecalho_arquivo("#al: Olá!")
        )


if __name__ == "__main__":
    unittest.main()
