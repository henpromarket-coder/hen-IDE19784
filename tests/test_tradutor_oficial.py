#ao; test_tradutor_oficial.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib
import unittest

from _MOTORES_.TRADUTOR import (
    CONTEXTOS_SUPORTADOS,
    definir_traducao_ativa,
    traduzir,
    traducao_ativa,
)
from _MOTORES_.TRADUTOR._motor import _traduzir_str
from _MOTORES_.TRADUTOR.tradutor_erros import (
    CONTEXTOS_SUPORTADOS as CONTEXTOS_FACHADA,
)


class TestContextosOficiais(unittest.TestCase):
    def setUp(self):
        self.traducao_anterior = traducao_ativa()
        definir_traducao_ativa(True)
        _traduzir_str.cache_clear()

    def tearDown(self):
        definir_traducao_ativa(self.traducao_anterior)
        _traduzir_str.cache_clear()

    def test_contextos_editor_traduzem_diagnostico_e_preservam_codigo(self):
        contextos = (
            "EDITORES/Regua",
            "EDITORES/Tooltip",
            "EDITORES/Lint",
            "EDITORES/Outline",
        )
        for contexto in contextos:
            with self.subTest(contexto=contexto):
                resultado = traduzir(
                    "SyntaxError: invalid syntax (E501)", contexto=contexto
                )
                self.assertIn("Erro de sintaxe", resultado)
                self.assertIn("E501", resultado)

    def test_editor_preserva_variaveis_tipos_backticks_e_assinaturas(self):
        erro = traduzir(
            "NameError: name `cliente_id` is not defined",
            contexto="editores/tooltip/hover",
        )
        self.assertIn("Erro de nome", erro)
        self.assertIn("`cliente_id`", erro)

        diagnostico = traduzir(
            "invalid type in def calcular(valor: Optional[int]) -> Union[str, None]",
            contexto="EDITORES/Lint",
        )
        self.assertIn("tipo inválido", diagnostico.casefold())
        self.assertIn(
            "def calcular(valor: Optional[int]) -> Union[str, None]",
            diagnostico,
        )

        tipos = traduzir(
            "expected Callable, Any, Optional, Union, int, str, float, bool, "
            "list, dict, tuple, set, None (F401 W291)",
            contexto="EDITORES/Outline",
        )
        for token in (
            "Callable", "Any", "Optional", "Union", "int", "str", "float",
            "bool", "list", "dict", "tuple", "set", "None", "F401", "W291",
        ):
            self.assertIn(token, tipos)

    def test_terminal_run_traduz_excecoes_e_preserva_stdout_comum(self):
        resultado = traduzir(
            "NameError: name 'cliente_id' is not defined",
            contexto="TERMINAIS/Run/saída",
        )
        self.assertIn("Erro de nome", resultado)
        self.assertIn("'cliente_id'", resultado)

        ambiente = traduzir(
            "ZeroDivisionError: division by zero",
            contexto="AMBIENTE_python",
        )
        self.assertIn("Erro de divisão por zero", ambiente)

        traceback = (
            "Traceback (most recent call last):\n"
            '  File "C:\\Users\\ana\\projeto.py", line 8, in <module>\n'
            "    cliente_id = dados[0]\n"
            "IndexError: list index out of range"
        )
        traduzido_traceback = traduzir(traceback, contexto="TERMINAIS/Run")
        self.assertIn("Rastreamento", traduzido_traceback)
        self.assertIn("linha 8", traduzido_traceback)
        self.assertIn("    cliente_id = dados[0]", traduzido_traceback)
        self.assertIn("Erro de índice", traduzido_traceback)

        avisos = traduzir(
            "C:\\Users\\ana\\projeto.py:12: DeprecationWarning: old_api is deprecated",
            contexto="TERMINAIS/Run",
        )
        self.assertIn("Aviso de descontinuação", avisos)
        self.assertIn("obsoleto", avisos.casefold())

        saida_usuario = "The value is 7; print('keep this text')"
        self.assertEqual(
            traduzir(saida_usuario, contexto="TERMINAIS/Run"),
            saida_usuario,
        )
        texto_literal = "print('Return None')"
        self.assertEqual(
            traduzir(texto_literal, contexto="TERMINAIS/Run"),
            texto_literal,
        )
        self.assertEqual(
            traduzir("Return None", contexto="TERMINAIS/Run"),
            "Retorna None",
        )
        saida_comum = "expected value; warning level is 2"
        self.assertEqual(
            traduzir(saida_comum, contexto="TERMINAIS/Run"),
            saida_comum,
        )

    def test_terminal_run_traduz_excecoes_de_runtime_e_preserva_identificadores(self):
        casos = (
            (
                "TypeError: unsupported operand type(s) for +: 'int' and 'str'",
                ("tipos de operando", "'int'", "'str'"),
            ),
            (
                "ValueError: invalid literal for int() with base 10: 'entrada_usuario'",
                ("literal inválido", "'entrada_usuario'"),
            ),
            (
                "AttributeError: 'MeuObjeto' object has no attribute 'minha_funcao'",
                ("não tem atributo", "'MeuObjeto'", "'minha_funcao'"),
            ),
            (
                "IndexError: list index out of range",
                ("índice de lista",),
            ),
            (
                "KeyError: 'cliente_id'",
                ("chave 'cliente_id' não encontrada",),
            ),
            (
                "ImportError: cannot import name 'MinhaClasse' from 'meu_modulo'",
                ("não foi possível importar", "'MinhaClasse'", "'meu_modulo'"),
            ),
            (
                "ModuleNotFoundError: No module named 'modulo_usuario'",
                ("Módulo não encontrado", "'modulo_usuario'"),
            ),
        )
        for mensagem, fragmentos in casos:
            with self.subTest(mensagem=mensagem):
                resultado = traduzir(mensagem, contexto="TERMINAIS/Run")
                for fragmento in fragmentos:
                    self.assertIn(fragmento, resultado)

    def test_erros_legados_preservam_dados_e_nao_duplicam_mensagens(self):
        casos = (
            (
                "UnboundLocalError: local variable 'x' referenced before assignment",
                "Variável local não vinculada: variável local 'x' usada antes de ser definida",
            ),
            (
                "RecursionError: maximum recursion depth exceeded",
                "Erro de recursão: limite de recursão excedido",
            ),
            (
                "FileNotFoundError: [Errno 2] No such file or directory: 'config.json'",
                "Arquivo não encontrado: 'config.json'",
            ),
            (
                "ModuleNotFoundError: No module named 'numpy'",
                "Módulo não encontrado: 'numpy'",
            ),
            (
                "ZeroDivisionError: division by zero",
                "Erro de divisão por zero: divisor igual a zero",
            ),
            (
                "ConnectionRefusedError: [Errno 111] Connection refused",
                "Conexão recusada: falha ao conectar (errno 111)",
            ),
        )
        for mensagem, esperado in casos:
            with self.subTest(mensagem=mensagem):
                self.assertEqual(traduzir(mensagem), esperado)

    def test_mensagem_pandas_preserva_nomes_de_metodos(self):
        casos = (
            (
                "The truth value of a Series is ambiguous. Use a.empty, a.bool(), "
                "a.item(), a.any() or a.all()",
                "O valor verdade de uma série é ambíguo. Utilize a.empty, a.bool(), "
                "a.item(), a.any() ou a.all()",
            ),
            (
                "The truth value of a DataFrame is ambiguous. Use a.empty, a.bool(), "
                "a.item(), a.any() or a.all()",
                "O valor verdade de um dataframe é ambíguo. Utilize a.empty, a.bool(), "
                "a.item(), a.any() ou a.all()",
            ),
        )
        for mensagem, esperado in casos:
            with self.subTest(mensagem=mensagem):
                self.assertEqual(traduzir(mensagem), esperado)

    def test_terminal_run_incorpora_fragmentos_pydoc(self):
        texto = (
            "Help on built-in function print in module builtins:\n"
            "Prints the values to a stream, or to sys.stdout by default.\n"
            "string inserted between values, default a space.\n"
            "string appended after the last value, default a newline.\n"
            "a file-like object (stream); defaults to the current sys.stdout.\n"
            "whether to forcibly flush the stream.\n"
            "Return None\nReturn True\nReturn False"
        )
        resultado = traduzir(texto, contexto="TERMINAIS/Run")
        self.assertIn("Ajuda sobre função embutida", resultado)
        self.assertIn("print", resultado)
        self.assertIn("Imprime os valores", resultado)
        self.assertIn("padrão: espaço", resultado)
        self.assertIn("padrão: nova linha", resultado)
        self.assertIn("objeto tipo arquivo", resultado.casefold())
        self.assertIn("esvaziar", resultado)
        self.assertIn("Retorna None", resultado)
        self.assertIn("Retorna True", resultado)
        self.assertIn("Retorna False", resultado)

    def test_terminal_shell_preserva_prompts_comandos_flags_e_valores(self):
        prompt = (
            "(.venv) PS C:\\Users\\ana> Get-ChildItem -Path C:\\Users\\ana\\arquivo.txt -Param\n"
            "PS C:\\Users\\ana> Get-ChildItem -Path C:\\Users\\ana\\arquivo.txt\n"
            "$ echo Access is denied at C:\\Users\\ana\\arquivo.txt\n"
            "ana@host:/workspaces/HENIDE$ git status --short\n"
            "C:\\Users\\ana> dir C:\\Users\\ana\\projeto.py\n"
            "$env:PATH\n"
            ">>> def calcular(valor: int) -> str:\n"
        )
        self.assertEqual(
            traduzir(prompt, contexto="terminais/powershell"),
            prompt,
        )

        mensagem = traduzir(
            "  Access is denied for $env:PATH at C:\\Users\\ana\\arquivo.txt "
            "and /tmp/projeto/arquivo.py with -Param",
            contexto="TERMINAIS",
        )
        self.assertTrue(mensagem.startswith("  "))
        self.assertIn("acesso negado", mensagem.casefold())
        for token in (
            "$env:PATH", "C:\\Users\\ana\\arquivo.txt",
            "/tmp/projeto/arquivo.py", "-Param",
        ):
            self.assertIn(token, mensagem)

    def test_git_traduz_operacao_e_preserva_identificadores(self):
        mensagem = traduzir(
            "fatal: not a git repository\n"
            "On branch feature/minha-branch\n"
            "refs/heads/feature/minha-branch --force "
            "0123456789abcdef0123456789abcdef01234567\n"
            "main.py src/main.py build.spec release.exe "
            "https://example.com/feature/minha-branch\n"
            "+++ b/src/arquivo.py\n"
            "@@ -1,2 +1,2 @@",
            contexto="GITS/actions",
        )
        self.assertIn("não é um repositório git", mensagem.casefold())
        for token in (
            "feature/minha-branch",
            "refs/heads/feature/minha-branch",
            "--force",
            "0123456789abcdef0123456789abcdef01234567",
            "main.py",
            "src/main.py",
            "build.spec",
            "release.exe",
            "https://example.com/feature/minha-branch",
            "+++ b/src/arquivo.py",
            "@@ -1,2 +1,2 @@",
        ):
            self.assertIn(token, mensagem)

    def test_executavel_traduz_build_e_preserva_artefatos(self):
        mensagem = traduzir(
            "Building EXE from build.spec completed successfully. "
            "dist\\hen.exe src\\main.py --onefile version 2.4.1",
            contexto="EXECUTAVEL/build",
        )
        self.assertIn("concluída com sucesso", mensagem.casefold())
        for token in (
            "build.spec", "dist\\hen.exe", "src\\main.py", "--onefile", "2.4.1",
        ):
            self.assertIn(token, mensagem)

    def test_desativacao_global_preserva_texto_em_todos_os_contextos(self):
        mensagem = "SyntaxError: invalid syntax"
        traduzir(mensagem, contexto="EDITORES/Tooltip")
        definir_traducao_ativa(False)
        for contexto in (
            "EDITORES/Tooltip",
            "TERMINAIS/Run",
            "TERMINAIS/PowerShell",
            "GITS",
            "EXECUTAVEL",
        ):
            with self.subTest(contexto=contexto):
                self.assertEqual(
                    traduzir(mensagem, contexto=contexto),
                    mensagem,
                )

    def test_contextos_publicos_cache_e_import_legado(self):
        esperados = {
            "EDITOR",
            "EDITORES/Regua",
            "EDITORES/Tooltip",
            "EDITORES/Lint",
            "EDITORES/Outline",
            "TERMINAL_RUN",
            "TERMINAIS/Run",
            "AMBIENTE_python",
            "TERMINAL_SHELL",
            "TERMINAIS/PowerShell",
            "TERMINAIS",
            "GIT",
            "GITS",
            "GITHUB",
            "EXECUTAVEL",
        }
        self.assertTrue(esperados.issubset(set(CONTEXTOS_SUPORTADOS)))
        self.assertIs(CONTEXTOS_FACHADA, CONTEXTOS_SUPORTADOS)

        contexto = "EDITORES/Tooltip"
        mensagem = "SyntaxError: invalid syntax"
        traduzir(mensagem, contexto=contexto)
        hits_antes = _traduzir_str.cache_info().hits
        traduzir(mensagem, contexto="editor/tooltip/extra")
        self.assertGreater(_traduzir_str.cache_info().hits, hits_antes)

        legado = importlib.import_module(
            "COMPARTILHADO_.TRADUZIR.tradutor_erros"
        )
        self.assertIs(legado.traduzir, traduzir)
        self.assertEqual(legado.traduzir(
            "SyntaxError: invalid syntax", contexto="EDITORES/Regua"
        ), traduzir("SyntaxError: invalid syntax", contexto="EDITORES/Regua"))


if __name__ == "__main__":
    unittest.main()
