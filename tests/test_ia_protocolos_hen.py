#ao; test_ia_protocolos_hen.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias._regexes import (
    _RE_FERR_CRIAR,
    _RE_FERR_EDITAR,
    _RE_HEN_EXEC,
    _RE_HEN_MARCADOR,
    _RE_CIRURGICO,
    _tarefa_tem_placeholder,
    filtrar_tarefas_repetidas,
    identidade_tarefa_ferramenta,
    pedido_acao_sem_ferramenta,
    contexto_terminal_tem_erro,
    resultado_operacional_claro,
)
from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.ferramentas.ias_tool_calling import (
    FERRAMENTAS_IA,
    mensagens_com_ferramentas,
    tarefas_de_chamadas,
)


class TestProtocolosHen(unittest.TestCase):
    def test_criar_aceita_caixa_mista_crlf_e_espacos_nos_delimitadores(self):
        resposta = (
            "hEn-cRiAr: src/novo.py\r\n"
            "  <<<CONTEUDO>>>  \r\n"
            "valor = 1\r\n"
            "  <<<FIM>>>  concluído\r\n"
        )

        match = _RE_FERR_CRIAR.search(resposta)

        self.assertIsNotNone(match)
        self.assertEqual(match.group(1).strip(), "src/novo.py")
        self.assertEqual(match.group(2).strip(), "valor = 1")

    def test_editar_aceita_caixa_mista_e_crlf(self):
        resposta = (
            "HEN-EDITAR: src/novo.py\r\n"
            "<<<DE>>>\r\n"
            "antigo = 1\r\n"
            "<<<PARA>>>\r\n"
            "novo = 2\r\n"
            "<<<FIM>>>\r\n"
        )

        match = _RE_FERR_EDITAR.search(resposta)

        self.assertIsNotNone(match)
        self.assertEqual(
            tuple(grupo.strip() for grupo in match.groups()),
            ("src/novo.py", "antigo = 1", "novo = 2"),
        )

    def test_exec_aceita_caixa_mista_e_crlf(self):
        resposta = "hen-exec\r\n<<<SCRIPT>>>\r\nprint('ok')\r\n<<<FIM>>>\r\n"

        match = _RE_HEN_EXEC.search(resposta)

        self.assertIsNotNone(match)
        self.assertEqual(match.group(1).strip(), "print('ok')")

    def test_patch_aceita_bloco_plaintext_externo_e_corpo_sem_cercas(self):
        resposta = (
            "```plaintext\n"
            "HEN-PATCH: ui/janela_principal.py\n"
            "ANTES:\n"
            "        botoes = []\n"
            "DEPOIS:\n"
            "        botoes = [('Popular', 8, 1)]\n"
            "```\n"
        )

        match = _RE_CIRURGICO.search(resposta)

        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "ui/janela_principal.py")
        self.assertEqual(match.group(2), "        botoes = []")
        self.assertEqual(
            match.group(3),
            "        botoes = [('Popular', 8, 1)]",
        )

    def test_patch_ainda_aceita_cercas_internas(self):
        resposta = (
            "HEN-PATCH: ui/janela_principal.py\n"
            "ANTES:\n```python\nvalor = 1\n```\n"
            "DEPOIS:\n```python\nvalor = 2\n```\n"
        )

        match = _RE_CIRURGICO.search(resposta)

        self.assertIsNotNone(match)
        self.assertEqual(match.group(2), "valor = 1")
        self.assertEqual(match.group(3), "valor = 2")

    def test_identidade_normaliza_caminho_e_espacos_repetidos(self):
        original = {
            "tipo": "LER",
            "caminho": "./ui\\janela_principal.py",
            "comando": "",
        }
        repetida = {
            "tipo": "LER",
            "caminho": "ui/janela_principal.py",
            "comando": "",
        }

        self.assertEqual(
            identidade_tarefa_ferramenta(original),
            identidade_tarefa_ferramenta(repetida),
        )

    def test_contexto_terminal_reconhece_traceback(self):
        contextos = [{
            "tipo": "terminal",
            "conteudo": "Traceback (most recent call last)\nNameError: teste",
        }]

        self.assertTrue(contexto_terminal_tem_erro(contextos))

    def test_contexto_terminal_ignora_output_sem_erro(self):
        contextos = [{
            "tipo": "terminal",
            "conteudo": "Resultado: 42",
        }]

        self.assertFalse(contexto_terminal_tem_erro(contextos))

    def test_resultado_operacional_claro_informa_edicao_aplicada(self):
        resultado = resultado_operacional_claro(
            "Coloque o botao Calcular",
            [{"ok": True, "tool": "PATCH", "path": "ui/janela_principal.py"}],
        )

        self.assertIn("concluída", resultado)
        self.assertIn("aplicada", resultado)

    def test_resultado_operacional_claro_informa_ausencia_de_escrita(self):
        resultado = resultado_operacional_claro(
            "Coloque o botao Calcular",
            [{"ok": True, "tool": "LER", "path": "ui/janela_principal.py"}],
        )

        self.assertIn("nenhuma alteração", resultado)
        self.assertIn("Nenhuma ferramenta de escrita", resultado)

    def test_marcador_hen_incompleto_e_reconhecido(self):
        self.assertIsNotNone(
            _RE_HEN_MARCADOR.search("- hen-criar: src/novo.py")
        )

    def test_placeholder_bloqueia_so_tarefas_que_executam_codigo(self):
        incompleta = {
            "tipo": "CRIAR",
            "conteudo": "# [resto do código]",
        }
        leitura = {
            "tipo": "LER",
            "caminho": "src/existente.py",
        }
        comando = {
            "tipo": "RUN",
            "comando": "python -m pytest",
        }

        self.assertTrue(_tarefa_tem_placeholder(incompleta))
        self.assertFalse(_tarefa_tem_placeholder(leitura))
        self.assertFalse(_tarefa_tem_placeholder(comando))

    def test_pedido_sem_ferramenta_pede_uma_tentativa_inicial(self):
        self.assertTrue(
            pedido_acao_sem_ferramenta(
                "Cria um arquivo de teste",
                resposta_tem_ferramenta=False,
            )
        )

    def test_resposta_final_nao_reinicia_acao_ja_concluida(self):
        self.assertFalse(
            pedido_acao_sem_ferramenta(
                "Cria um arquivo de teste",
                resposta_tem_ferramenta=False,
                acao_concluida=True,
            )
        )

    def test_ferramenta_emitida_ainda_pode_continuar_fluxo(self):
        self.assertFalse(
            pedido_acao_sem_ferramenta(
                "Cria um arquivo de teste",
                resposta_tem_ferramenta=True,
                acao_concluida=True,
            )
        )

    def test_repeticao_exata_e_ignorada_mas_conteudo_diferente_passa(self):
        criar_original = {
            "tipo": "CRIAR",
            "caminho": "teste.txt",
            "conteudo": "primeira versao",
        }
        criar_alterada = {**criar_original, "conteudo": "segunda versao"}

        novas, repetidas = filtrar_tarefas_repetidas(
            [dict(criar_original), criar_alterada],
            [{
                "ok": True,
                "tool": "CRIAR",
                "identidade": identidade_tarefa_ferramenta(
                    criar_original
                ),
            }],
        )

        self.assertEqual(novas, [criar_alterada])
        self.assertEqual(repetidas, [criar_original])

    def test_comando_repetido_entre_turnos_continua_permitido(self):
        comando = {"tipo": "RUN", "comando": "python -m unittest"}

        novas, repetidas = filtrar_tarefas_repetidas(
            [comando],
            [{
                "ok": True,
                "tool": "RUN",
                "identidade": identidade_tarefa_ferramenta(comando),
            }],
        )

        self.assertEqual(novas, [comando])
        self.assertEqual(repetidas, [])


class TestChamadasEstruturadas(unittest.TestCase):
    def test_write_file_vira_tarefa_local_e_normaliza_caminho_absoluto(self):
        with TemporaryDirectory() as diretorio:
            caminho = str(Path(diretorio) / "src" / "novo.py")
            tarefas = tarefas_de_chamadas(
                [{
                    "id": "call-1",
                    "function": {
                        "name": "write_file",
                        "arguments": {
                            "path": caminho,
                            "content": "valor = 'texto'",
                        },
                    },
                }],
                diretorio,
            )

        self.assertEqual(
            tarefas,
            [{
                "tipo": "CRIAR",
                "caminho": "src/novo.py",
                "conteudo": "valor = 'texto'",
            }],
        )

    def test_tools_de_leitura_e_execucao_mapeiam_para_handlers_existentes(self):
        tarefas = tarefas_de_chamadas([
            {
                "function": {
                    "name": "read_file",
                    "arguments": '{"path":"src/main.py"}',
                },
            },
            {
                "function": {
                    "name": "run_command",
                    "arguments": {"command": "python -m unittest"},
                },
            },
        ])

        self.assertEqual(
            tarefas,
            [
                {"tipo": "LER", "caminho": "src/main.py"},
                {"tipo": "RUN", "comando": "python -m unittest"},
            ],
        )

    def test_caminho_fora_do_projeto_e_rejeitado(self):
        with TemporaryDirectory() as diretorio:
            with self.assertRaisesRegex(ValueError, "fora da raiz"):
                tarefas_de_chamadas(
                    [{
                        "function": {
                            "name": "read_file",
                            "arguments": {"path": "/tmp/segredo.txt"},
                        },
                    }],
                    diretorio,
                )

    def test_mensagens_com_ferramentas_preserva_historico_e_tem_catalogo(self):
        mensagens = [{"role": "system", "content": "base"}]
        resultado = mensagens_com_ferramentas(mensagens)

        self.assertEqual(len(mensagens), 1)
        self.assertGreater(len(FERRAMENTAS_IA), 1)
        self.assertEqual(resultado[0], mensagens[0])
        self.assertEqual(resultado[1]["role"], "system")
        self.assertIn("chame diretamente", resultado[1]["content"])


if __name__ == "__main__":
    unittest.main()
