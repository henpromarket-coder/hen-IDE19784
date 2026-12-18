import json
import pathlib
import sys
import tempfile
import unittest

from . import ias_ferramentas
from .ias_tool_calling import (
    mensagens_com_ferramentas,
    provedor_nao_suporta_ferramentas,
    tarefas_de_chamadas,
)
from .._regexes import (
    operacao_solicitada_concluida,
    pedido_acao_sem_ferramenta,
    pedido_requer_edicao,
)
from ..editor_contexto import formatar_diagnosticos_editor
from .._chunks import (
    erro_limite_prompt,
    erro_orcamento_simultaneo,
    erro_dependencia_local,
    montar_mensagens_requisicao,
)


class StructuredToolCallingTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory(prefix="hen-ai-tools-")
        self.raiz = pathlib.Path(self._temp.name)

    def tearDown(self):
        self._temp.cleanup()

    def test_structured_calls_create_read_edit_search_and_list(self):
        chamadas = [
            self._chamada("write_file", {
                "path": "src/example.txt",
                "content": "before\n",
            }),
            self._chamada("read_file", {"path": "src/example.txt"}),
            self._chamada("edit_file", {
                "path": "src/example.txt",
                "old": "before",
                "new": "after",
            }),
            self._chamada("search_files", {"query": "after"}),
            self._chamada("list_files", {"path": "src"}),
        ]

        tarefas = tarefas_de_chamadas(chamadas, self.raiz)
        resultados = [
            ias_ferramentas.criar_arquivo(
                self.raiz, tarefas[0]["caminho"], tarefas[0]["conteudo"]
            ),
            ias_ferramentas.ler_arquivo(
                self.raiz, tarefas[1]["caminho"]
            ),
            ias_ferramentas.editar_arquivo(
                self.raiz,
                tarefas[2]["caminho"],
                tarefas[2]["de"],
                tarefas[2]["para"],
            ),
            ias_ferramentas.buscar_texto(
                self.raiz, tarefas[3]["consulta"]
            ),
            ias_ferramentas.listar_diretorio(
                self.raiz, tarefas[4]["caminho"]
            ),
        ]

        self.assertEqual(
            [tarefa["tipo"] for tarefa in tarefas],
            ["CRIAR", "LER", "EDITAR", "BUSCAR", "LISTAR"],
        )
        self.assertTrue(all(resultado["ok"] for resultado in resultados))
        self.assertEqual(resultados[1]["conteudo"], "before\n")
        self.assertIn("after", resultados[3]["detail"])
        self.assertEqual(
            (self.raiz / "src" / "example.txt").read_text(encoding="utf-8"),
            "after\n",
        )

    def test_rejects_relative_path_traversal(self):
        with self.assertRaisesRegex(ValueError, "sair da raiz"):
            tarefas_de_chamadas(
                [self._chamada("read_file", {"path": "../outside.txt"})],
                self.raiz,
            )

    def test_run_command_returns_captured_output_and_exit_status(self):
        resultado = ias_ferramentas.executar_comando_isolado(
            self.raiz,
            [sys.executable, "-c", "print('tool-output')"],
            timeout=5,
        )

        self.assertTrue(resultado["ok"])
        self.assertEqual(resultado["codigo_saida"], 0)
        self.assertIn("tool-output", resultado["detail"])

    def test_run_command_still_executes_valid_python_file(self):
        script = self.raiz / "main.py"
        script.write_text("print('validated')\n", encoding="utf-8")

        resultado = ias_ferramentas.executar_comando_isolado(
            self.raiz,
            [sys.executable, "main.py"],
            timeout=5,
        )

        self.assertTrue(resultado["ok"])
        self.assertIn("validated", resultado["detail"])

    def test_run_blocks_python_file_with_syntax_error(self):
        script = self.raiz / "main.py"
        script.write_text("def broken(:\n    pass\n", encoding="utf-8")

        resultado = ias_ferramentas.executar_comando_isolado(
            self.raiz,
            [sys.executable, "main.py"],
            timeout=5,
        )

        self.assertFalse(resultado["ok"])
        self.assertIn("linha 1", resultado["detail"])
        self.assertEqual(
            resultado["summary"],
            "Execução bloqueada por erro de sintaxe",
        )

    def test_editor_diagnostics_are_formatted_and_mark_unsaved_buffer(self):
        contexto = formatar_diagnosticos_editor(
            "main.py",
            [
                {
                    "linha": 12,
                    "severidade": "error",
                    "mensagem": "NameError: name 'x' is not defined",
                }
            ],
            modificado=True,
        )

        self.assertIn("main.py", contexto)
        self.assertIn("Linha 12 [error]", contexto)
        self.assertIn("alterações não salvas", contexto)
        self.assertIn("Não execute a cópia em disco", contexto)

    def test_empty_exec_is_rejected_instead_of_reported_as_success(self):
        for script in ("", "  \n\t  ", "# no operation"):
            with self.subTest(script=script):
                resultado = ias_ferramentas.executar_exec(
                    self.raiz, script
                )

                self.assertFalse(resultado["ok"])
                self.assertIn("HEN-EXEC vazio", resultado["erro"])
                self.assertEqual(resultado["arquivos"], [])

    def test_tool_instruction_overrides_legacy_text_protocol(self):
        mensagens = [{"role": "system", "content": "Use HEN-CRIAR."}]
        resultado = mensagens_com_ferramentas(mensagens)

        self.assertEqual(len(mensagens), 1)
        self.assertIn("substituem instruções antigas", resultado[1]["content"])
        self.assertIn("write_file", resultado[1]["content"])

    def test_detects_in_flight_budget_and_prompt_limit_errors(self):
        self.assertTrue(
            erro_orcamento_simultaneo(
                "402 in_flight_budget_exhausted; Retry-After: 120"
            )
        )
        self.assertFalse(
            erro_orcamento_simultaneo(
                "Prompt tokens limit exceeded: 16722 > 5937"
            )
        )
        self.assertTrue(
            erro_limite_prompt(
                "402 Prompt tokens limit exceeded: 16722 > 5937"
            )
        )
        self.assertTrue(
            erro_limite_prompt(
                "maximum context length exceeded"
            )
        )
        self.assertFalse(
            erro_limite_prompt("connection timed out")
        )

    def test_detects_local_httpx_import_failure(self):
        self.assertTrue(
            erro_dependencia_local(
                "partially initialized module 'httpx' ... circular import"
            )
        )
        self.assertTrue(
            erro_dependencia_local("No module named openai")
        )
        self.assertFalse(
            erro_dependencia_local("This request would exceed your credits")
        )

    def test_request_history_uses_limited_window_and_system_context(self):
        mensagens = [{"role": "system", "content": "contexto-base"}]
        mensagens.extend(
            {"role": "user" if indice % 2 == 0 else "assistant",
             "content": f"mensagem-{indice}"}
            for indice in range(30)
        )

        resultado = montar_mensagens_requisicao(
            mensagens,
            limite_mensagens=4,
        )

        self.assertEqual(resultado[0]["role"], "system")
        self.assertEqual(len(resultado), 5)
        self.assertEqual(resultado[-1]["content"], "mensagem-29")
        self.assertEqual(resultado[-4]["content"], "mensagem-26")

    def test_detects_providers_without_native_tool_calling(self):
        self.assertTrue(
            provedor_nao_suporta_ferramentas(
                RuntimeError("This model does not support function calling")
            )
        )
        self.assertTrue(
            provedor_nao_suporta_ferramentas(
                RuntimeError("Unsupported parameter: tools")
            )
        )
        self.assertTrue(
            provedor_nao_suporta_ferramentas(
                RuntimeError("Unknown field: tool_choice")
            )
        )
        self.assertFalse(
            provedor_nao_suporta_ferramentas(
                RuntimeError("Connection timed out")
            )
        )

    def test_read_result_does_not_complete_edit_and_run_request(self):
        leitura = [{"ok": True, "tool": "LER"}]
        leitura_e_edicao = leitura + [{"ok": True, "tool": "EDITAR"}]
        concluidas = leitura_e_edicao + [{"ok": True, "tool": "RUN"}]

        self.assertFalse(
            operacao_solicitada_concluida(
                "corrija o arquivo e rode os testes", leitura
            )
        )
        self.assertFalse(
            operacao_solicitada_concluida(
                "corrija o arquivo e rode os testes", leitura_e_edicao
            )
        )
        self.assertTrue(
            operacao_solicitada_concluida(
                "corrija o arquivo e rode os testes", concluidas
            )
        )
        self.assertTrue(pedido_requer_edicao("arruma esse bug"))
        self.assertFalse(pedido_requer_edicao("não altere o código"))

    def test_read_only_request_accepts_successful_read(self):
        self.assertTrue(
            operacao_solicitada_concluida(
                "leia o arquivo e me explique", [{"ok": True, "tool": "LER"}]
            )
        )

    def test_explicitly_negated_action_does_not_start_a_tool_retry(self):
        self.assertFalse(
            pedido_acao_sem_ferramenta(
                "não rode os testes, só explique o erro",
                resposta_tem_ferramenta=False,
            )
        )
        self.assertTrue(
            pedido_acao_sem_ferramenta(
                "não rode os testes, mas corrija o código",
                resposta_tem_ferramenta=False,
            )
        )

    @staticmethod
    def _chamada(nome, argumentos):
        return {
            "type": "function",
            "function": {
                "name": nome,
                "arguments": json.dumps(argumentos),
            },
        }


if __name__ == "__main__":
    unittest.main()
