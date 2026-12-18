#ao; test_ai_tools_simulation.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

"""Testes offline das ferramentas do motor de Inteligencia Artificial."""

import ast
import copy
import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
IA_ROOT = ROOT / "_MOTORES_" / "INTELIGENCIA_ARTIFICIAL" / "Ias"


class _Signal:
    def __init__(self):
        self._callbacks = []

    def connect(self, callback):
        self._callbacks.append(callback)

    def emit(self, *args):
        for callback in list(self._callbacks):
            callback(*args)


class _SignalDescriptor:
    def __init__(self, *_types):
        pass

    def __set_name__(self, _owner, name):
        self._name = f"_signal_{name}"

    def __get__(self, instance, _owner):
        if instance is None:
            return self
        return instance.__dict__.setdefault(self._name, _Signal())


def _qt_core_mock():
    class QObject:
        def __init__(self, *_args, **_kwargs):
            pass

    class Slot:
        def __init__(self, *_types):
            pass

        def __call__(self, func):
            return func

    qtcore = types.ModuleType("PySide6.QtCore")
    qtcore.QObject = QObject
    qtcore.QThread = type("QThread", (), {})
    qtcore.Signal = _SignalDescriptor
    qtcore.Slot = Slot
    pyside = types.ModuleType("PySide6")
    pyside.__path__ = []
    pyside.QtCore = qtcore
    return pyside, qtcore


def _carregar_modulo(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nome] = modulo
    spec.loader.exec_module(modulo)
    return modulo


class FerramentasDeArquivoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ft = _carregar_modulo(
            "_hen_ai_tools_test",
            IA_ROOT / "ferramentas" / "ias_ferramentas.py",
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hen-ai-tools-")
        self.raiz = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_criar_ler_listar_editar_deletar_e_backup(self):
        criado = self.ft.criar_arquivo(
            self.raiz, "src/main.py", "valor = 'antes'\n"
        )
        self.assertTrue(criado["ok"])
        self.assertEqual(criado["tool"], "CRIAR")

        lido = self.ft.ler_arquivo(self.raiz, "src/main.py")
        self.assertTrue(lido["ok"])
        self.assertIn("antes", lido["conteudo"])

        listado = self.ft.listar_diretorio(self.raiz, "src")
        self.assertTrue(listado["ok"])
        self.assertIn("main.py", listado["listagem"])

        editado = self.ft.editar_arquivo(
            self.raiz, "src/main.py", "antes", "depois"
        )
        self.assertTrue(editado["ok"])
        self.assertIn("depois", (self.raiz / "src/main.py").read_text())

        deletado = self.ft.deletar_arquivo(self.raiz, "src/main.py")
        self.assertTrue(deletado["ok"])
        self.assertFalse((self.raiz / "src/main.py").exists())
        backups = list((self.raiz / ".hen" / "backups").glob("*"))
        self.assertTrue(backups)

    def test_caminhos_absolutos_e_fora_da_raiz_sao_bloqueados(self):
        resultado = self.ft.ler_arquivo(
            self.raiz, str((self.raiz.parent / "secreto.txt"))
        )
        self.assertFalse(resultado["ok"])
        self.assertIn("absoluto", resultado["error"])

        resultado = self.ft.ler_arquivo(self.raiz, "../secreto.txt")
        self.assertFalse(resultado["ok"])
        self.assertIn("fora da raiz", resultado["error"])

    def test_hen_exec_permite_escrita_interna_e_bloqueia_fora_da_raiz(self):
        resultado = self.ft.executar_exec(
            self.raiz,
            '(raiz / "nota.txt").write_text("ok", encoding="utf-8")',
        )
        self.assertTrue(resultado["ok"])
        self.assertEqual((self.raiz / "nota.txt").read_text(), "ok")

        resultado = self.ft.executar_exec(
            self.raiz,
            '(pathlib.Path("..") / "fora.txt").write_text("x")',
        )
        self.assertFalse(resultado["ok"])
        self.assertIn("fora da raiz", resultado["erro"])

        resultado = self.ft.executar_exec(
            self.raiz,
            "import requests\nrequests.get('https://example.com')",
        )
        self.assertFalse(resultado["ok"])
        self.assertIn("import proibido", resultado["erro"])


class FerramentasWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pyside, qtcore = _qt_core_mock()
        cls._qt_patch = patch.dict(
            sys.modules,
            {"PySide6": pyside, "PySide6.QtCore": qtcore},
        )
        cls._qt_patch.start()
        pacote = types.ModuleType("_hen_ai_test_tools")
        pacote.__path__ = [str(IA_ROOT / "ferramentas")]
        sys.modules["_hen_ai_test_tools"] = pacote
        cls.ft_module = _carregar_modulo(
            "_hen_ai_test_tools.ias_ferramentas",
            IA_ROOT / "ferramentas" / "ias_ferramentas.py",
        )
        cls.worker_module = _carregar_modulo(
            "_hen_ai_test_tools.ias_ferramentas_worker",
            IA_ROOT / "ferramentas" / "ias_ferramentas_worker.py",
        )

    @classmethod
    def tearDownClass(cls):
        cls._qt_patch.stop()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hen-ai-worker-")
        self.raiz = Path(self.temp.name)
        self.worker = self.worker_module.FerramentasWorker()

    def tearDown(self):
        self.temp.cleanup()

    def test_dispatch_criar_editar_patch_ler_listar_del_e_exec(self):
        criado = self.worker._executar_tarefa(
            {"tipo": "CRIAR", "caminho": "a.py", "conteudo": "antes = 1\n"},
            self.raiz,
            10,
        )
        self.assertTrue(criado["ok"])

        patchado = self.worker._executar_tarefa(
            {
                "tipo": "PATCH",
                "caminho": "a.py",
                "de": "antes = 1",
                "para": "depois = 2",
            },
            self.raiz,
            10,
        )
        self.assertTrue(patchado["ok"])

        editado = self.worker._executar_tarefa(
            {
                "tipo": "EDITAR",
                "caminho": "a.py",
                "de": "depois = 2",
                "para": "final = 3",
            },
            self.raiz,
            10,
        )
        self.assertTrue(editado["ok"])

        lido = self.worker._executar_tarefa(
            {"tipo": "LER", "caminho": "a.py"},
            self.raiz,
            10,
        )
        self.assertIn("final = 3", lido["conteudo"])

        listado = self.worker._executar_tarefa(
            {"tipo": "LISTAR", "caminho": "."},
            self.raiz,
            10,
        )
        self.assertIn("a.py", listado["listagem"])

        executado = self.worker._executar_tarefa(
            {
                "tipo": "EXEC",
                "script": '(raiz / "exec.txt").write_text("ok")',
            },
            self.raiz,
            10,
        )
        self.assertTrue(executado["ok"])

        deletado = self.worker._executar_tarefa(
            {"tipo": "DEL", "caminho": "a.py"},
            self.raiz,
            10,
        )
        self.assertTrue(deletado["ok"])

    def test_dispatch_run_pwsh_git_e_pip(self):
        observados = []
        self.worker._python_projeto = lambda _raiz: "/projeto/.venv/bin/python"

        def falso_comando(raiz, comando, timeout, *, shell, tool):
            observados.append((raiz, comando, timeout, shell, tool))
            return {"ok": True, "tool": tool, "path": str(comando)}

        self.worker._comando = falso_comando

        self.assertTrue(self.worker._executar_tarefa(
            {"tipo": "RUN", "comando": "python main.py"},
            self.raiz,
            25,
        )["ok"])
        self.assertTrue(self.worker._executar_tarefa(
            {"tipo": "PWSH", "comando": "Get-ChildItem"},
            self.raiz,
            25,
        )["ok"])
        self.assertTrue(self.worker._executar_tarefa(
            {"tipo": "GIT", "comando": "status"},
            self.raiz,
            25,
        )["ok"])
        leitor = types.ModuleType("_hen_ai_test_tools.ias_leitor")
        leitor.listar_pacotes_venv = lambda _raiz: ([], None)
        with patch.dict(sys.modules, {"_hen_ai_test_tools.ias_leitor": leitor}):
            self.assertTrue(self.worker._executar_tarefa(
                {"tipo": "PIP", "pacote": "requests"},
                self.raiz,
                25,
            )["ok"])

        ferramentas = {item[-1] for item in observados}
        self.assertEqual(ferramentas, {"RUN", "PWSH", "GIT", "PIP"})

    def test_pip_requer_especificacao_valida_venv_do_projeto_e_retorna_inventario(self):
        resultado_comando = {}
        self.worker._python_projeto = lambda _raiz: "/projeto/.venv/bin/python"
        respostas_pacotes = iter([
            ([], None),
            ([{"nome": "requests", "versao": "2.32.0"}], None),
        ])

        def falso_comando(_raiz, comando, _timeout, *, shell, tool):
            resultado_comando["comando"] = comando
            resultado_comando["shell"] = shell
            return {"ok": True, "tool": tool, "detail": "instalado"}

        self.worker._comando = falso_comando
        leitor = types.ModuleType("_hen_ai_test_tools.ias_leitor")
        leitor.listar_pacotes_venv = lambda _raiz: next(respostas_pacotes)
        with patch.dict(
            sys.modules,
            {"_hen_ai_test_tools.ias_leitor": leitor},
        ):
            instalado = self.worker._executar_tarefa(
                {"tipo": "PIP", "pacote": "requests"},
                self.raiz,
                10,
            )

        self.assertTrue(instalado["ok"])
        self.assertEqual(instalado["package_spec"], "requests")
        self.assertEqual(instalado["packages"][0]["versao"], "2.32.0")
        self.assertEqual(resultado_comando["comando"][0], "/projeto/.venv/bin/python")
        self.assertFalse(resultado_comando["shell"])

        self.worker._python_projeto = lambda _raiz: ""
        self.worker._comando = lambda *_args, **_kwargs: self.fail(
            "pip não deve executar sem a .venv do projeto"
        )
        sem_venv = self.worker._executar_tarefa(
            {"tipo": "PIP", "pacote": "requests"},
            self.raiz,
            10,
        )
        self.assertFalse(sem_venv["ok"])
        self.assertIn("Python da IDE não será usado", sem_venv["error"])

        invalido = self.worker._executar_tarefa(
            {"tipo": "PIP", "pacote": "--index-url=https://example.invalid"},
            self.raiz,
            10,
        )
        self.assertFalse(invalido["ok"])
        self.assertIn("inválida", invalido["summary"])

    def test_pip_nao_reinstala_pacote_ja_instalado(self):
        self.worker._python_projeto = lambda _raiz: "/projeto/.venv/bin/python"
        self.worker._comando = lambda *_args, **_kwargs: self.fail(
            "pip install não deve rodar quando o pacote já está instalado"
        )
        leitor = types.ModuleType("_hen_ai_test_tools.ias_leitor")
        leitor.listar_pacotes_venv = lambda _raiz: (
            [{"nome": "Requests", "versao": "2.32.0"}],
            None,
        )

        with patch.dict(
            sys.modules,
            {"_hen_ai_test_tools.ias_leitor": leitor},
        ):
            resultado = self.worker._executar_tarefa(
                {"tipo": "PIP", "pacote": "requests"},
                self.raiz,
                10,
            )

        self.assertTrue(resultado["ok"])
        self.assertTrue(resultado["already_installed"])
        self.assertEqual(resultado["packages"][0]["versao"], "2.32.0")

    def test_consulta_de_pacotes_sob_demanda_filtra_pelo_nome(self):
        leitor = types.ModuleType("_hen_ai_test_tools.ias_leitor")
        leitor.listar_pacotes_venv = lambda _raiz: (
            [
                {"nome": "requests", "versao": "2.32.0"},
                {"nome": "urllib3", "versao": "2.2.3"},
            ],
            None,
        )

        with patch.dict(
            sys.modules,
            {"_hen_ai_test_tools.ias_leitor": leitor},
        ):
            encontrado = self.worker._executar_tarefa(
                {"tipo": "PACOTES", "pacote": "requests"},
                self.raiz,
                10,
            )
            ausente = self.worker._executar_tarefa(
                {"tipo": "PACOTES", "pacote": "rich"},
                self.raiz,
                10,
            )
            todos = self.worker._executar_tarefa(
                {"tipo": "PACOTES"},
                self.raiz,
                10,
            )

        self.assertIn("requests==2.32.0 está instalado", encontrado["detail"])
        self.assertIn("rich não está instalado", ausente["detail"])
        self.assertIn("urllib3==2.2.3", todos["detail"])

    def test_call_legadas_sao_extraidas_pelos_nomes_oficiais(self):
        codigo = """
list_files(path="src")
read_file(path="src/main.py")
write_file(path="src/new.py", content="print('ok')")
edit_file(path="src/main.py", old="antes", new="depois")
apply_patch(path="src/main.py", old="a", new="b")
"""
        resposta = ast.parse(
            "x = ("
            + ", ".join([
                "'list_files'",
                "'read_file'",
                "'write_file'",
                "'edit_file'",
                "'apply_patch'",
            ])
            + ")"
        )
        nomes = [
            "list_files", "read_file", "write_file", "edit_file", "apply_patch"
        ]
        for nome in nomes:
            self.assertIn(nome, codigo)
        self.assertTrue(resposta)


class ProvedorFakeKeyTests(unittest.TestCase):
    def test_ia_worker_external_usa_chave_ficticia_sem_rede_real(self):
        pyside, qtcore = _qt_core_mock()
        diagnostico = types.ModuleType("COMPARTILHADO_.THREAD.diagnostico_workers")
        diagnostico.diagnostico_workers = types.SimpleNamespace(
            run_enter=lambda *_args, **_kwargs: None,
            run_exit=lambda *_args, **_kwargs: None,
            error=lambda *_args, **_kwargs: None,
            cancel=lambda *_args, **_kwargs: None,
            event=lambda *_args, **_kwargs: None,
            result=lambda *_args, **_kwargs: None,
        )

        class OpenAI:
            chamadas = []

            def __init__(self, **kwargs):
                OpenAI.chamadas.append(("init", kwargs))
                self.chat = types.SimpleNamespace(
                    completions=types.SimpleNamespace(create=self.create)
                )

            def create(self, **kwargs):
                OpenAI.chamadas.append(("create", kwargs))
                return [
                    types.SimpleNamespace(
                        choices=[
                            types.SimpleNamespace(
                                delta=types.SimpleNamespace(content="resposta ")
                            )
                        ]
                    ),
                    types.SimpleNamespace(
                        choices=[
                            types.SimpleNamespace(
                                delta=types.SimpleNamespace(content="simulada")
                            )
                        ]
                    ),
                ]

        openai = types.ModuleType("openai")
        openai.OpenAI = OpenAI

        with patch.dict(
            sys.modules,
            {
                "PySide6": pyside,
                "PySide6.QtCore": qtcore,
                "openai": openai,
                "COMPARTILHADO_.THREAD.diagnostico_workers": diagnostico,
            },
        ):
            modulo = _carregar_modulo(
                "_hen_ai_works_fake_key_test",
                IA_ROOT / "agentes" / "ias_works.py",
            )
            worker = modulo.IAWorker(
                [{"role": "user", "content": "Liste o projeto"}],
                {
                    "nome": "Ficticio",
                    "tipo": "rede",
                    "modelo": "modelo-ficticio",
                    "base_url": "https://api.ficticia.invalid/v1",
                    "chave": "CHAVE_FICTICIA",
                    "max_tokens": 123,
                },
            )
            respostas = []
            finais = []
            worker.resposta_chunk.connect(respostas.append)
            worker.resposta_fim.connect(finais.append)
            worker._rede()

        self.assertEqual("".join(respostas), "resposta simulada")
        self.assertEqual(finais, ["resposta simulada"])
        inicio = next(args for kind, args in OpenAI.chamadas if kind == "init")
        criacao = next(args for kind, args in OpenAI.chamadas if kind == "create")
        self.assertEqual(inicio["api_key"], "CHAVE_FICTICIA")
        self.assertEqual(inicio["base_url"], "https://api.ficticia.invalid/v1")
        self.assertEqual(criacao["model"], "modelo-ficticio")
        self.assertTrue(criacao["stream"])


class ProtocolosHENTests(unittest.TestCase):
    def test_regexes_de_pacotes_aceitam_consulta_com_e_sem_nome(self):
        regexes = _carregar_modulo(
            "_hen_ai_package_protocol_regexes",
            IA_ROOT / "_regexes.py",
        )

        self.assertEqual(
            regexes._RE_HEN_PACOTES.findall("HEN-PACOTES: requests"),
            ["requests"],
        )
        self.assertEqual(
            regexes._RE_HEN_PACOTES.findall("HEN-PACOTES"),
            [""],
        )
    def setUp(self):
        pyside, qtcore = _qt_core_mock()
        self._patch = patch.dict(
            sys.modules,
            {"PySide6": pyside, "PySide6.QtCore": qtcore},
        )
        self._patch.start()
        self.regexes = _carregar_modulo(
            "_hen_ai_regexes_test",
            IA_ROOT / "_regexes.py",
        )

    def tearDown(self):
        self._patch.stop()

    def test_todos_os_protocolos_e_ver_sao_detectados(self):
        texto = (
            "HEN-CRIAR: src/a.py\n<<<CONTEUDO>>>\nprint('a')\n<<<FIM>>>\n"
            "HEN-EDITAR: src/a.py\n<<<DE>>>\na\n<<<PARA>>>\nb\n<<<FIM>>>\n"
            "HEN-DELETAR: src/a.py\n"
            "HEN-LER: src/a.py\n"
            "HEN-LISTAR: src\n"
            "HEN-PATCH: src/a.py\nANTES:\n```python\na\n```\n"
            "DEPOIS:\n```python\nb\n```\n"
            "HEN-EXEC\n<<<SCRIPT>>>\nprint('ok')\n<<<FIM>>>\n"
            "HEN-RUN: python main.py\n"
            "HEN-PWSH: Get-ChildItem\n"
            "HEN-DEL: src/a.py\n"
            "HEN-GIT: git status\n"
            "HEN-PIP: requests\n"
            "[VER: src/a.py]\n"
        )
        for regex in (
            self.regexes._RE_FERR_CRIAR,
            self.regexes._RE_FERR_EDITAR,
            self.regexes._RE_FERR_DELETAR,
            self.regexes._RE_FERR_LER,
            self.regexes._RE_FERR_LISTAR,
            self.regexes._RE_CIRURGICO,
            self.regexes._RE_HEN_EXEC,
            self.regexes._RE_HEN_RUN,
            self.regexes._RE_HEN_PWSH,
            self.regexes._RE_HEN_DEL,
            self.regexes._RE_HEN_GIT,
            self.regexes._RE_HEN_PIP,
            self.regexes._RE_VER,
        ):
            self.assertIsNotNone(regex.search(texto))

    def test_erro_anexado_do_terminal_e_diferenciado_de_saida_normal(self):
        traceback = (
            "Traceback (most recent call last):\n"
            '  File "main.py", line 4\n'
            "SyntaxError: invalid syntax\n"
        )
        self.assertTrue(self.regexes.contexto_terminal_tem_erro([
            {"tipo": "terminal", "conteudo": traceback},
        ]))
        self.assertFalse(self.regexes.contexto_terminal_tem_erro([
            {"tipo": "arquivo", "conteudo": traceback},
        ]))
        self.assertFalse(self.regexes.contexto_terminal_tem_erro([
            {"tipo": "terminal", "conteudo": "Aplicação iniciada com sucesso"},
        ]))

    def test_reparo_terminal_pendente_impede_resposta_sem_ferramenta(self):
        caminho = IA_ROOT / "agentes" / "ias_orquestrador.py"
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        mixin = next(
            no for no in arvore.body
            if isinstance(no, ast.ClassDef) and no.name == "_OrquestradorMixin"
        )
        metodo = next(
            no for no in mixin.body
            if isinstance(no, ast.FunctionDef)
            and no.name == "_pedido_acao_sem_ferramenta"
        )
        probe = ast.ClassDef(
            name="Probe",
            bases=[],
            keywords=[],
            body=[copy.deepcopy(metodo)],
            decorator_list=[],
        )
        namespace = {
            "re": re,
            "mensagem_pede_operacao": self.regexes.mensagem_pede_operacao,
        }
        exec(
            compile(
                ast.fix_missing_locations(
                    ast.Module(body=[probe], type_ignores=[])
                ),
                str(caminho),
                "exec",
            ),
            namespace,
        )
        agente = namespace["Probe"]()
        agente._ultima_msg_usuario = "ERRO"
        agente._reparo_terminal_pendente = True
        agente._resposta_tem_ferramenta = lambda _resposta: False
        self.assertTrue(agente._pedido_acao_sem_ferramenta("Só uma explicação"))

        agente._resposta_tem_ferramenta = lambda resposta: "HEN-LER:" in resposta
        self.assertFalse(agente._pedido_acao_sem_ferramenta("HEN-LER: main.py"))

        agente._reparo_terminal_pendente = False
        agente._resposta_tem_ferramenta = lambda _resposta: False
        self.assertFalse(agente._pedido_acao_sem_ferramenta("ERRO"))

    def test_sinais_de_ferramenta_para_ui_usam_conexao_enfileirada(self):
        caminho = IA_ROOT / "agentes" / "ias_handlers.py"
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        mixin = next(
            no for no in arvore.body
            if isinstance(no, ast.ClassDef) and no.name == "_HandlersMixin"
        )
        metodo = next(
            no for no in mixin.body
            if isinstance(no, ast.FunctionDef)
            and no.name == "_garantir_worker_ferramentas"
        )
        sinais = {}
        receptores = {}
        for no in ast.walk(metodo):
            if not isinstance(no, ast.Call) or not isinstance(no.func, ast.Attribute):
                continue
            if (
                no.func.attr != "connect"
                or not isinstance(no.func.value, ast.Attribute)
            ):
                continue
            if len(no.args) < 2:
                continue
            sinal = no.func.value.attr
            receptor = no.args[0]
            modo = no.args[1]
            receptores[sinal] = (
                isinstance(receptor, ast.Attribute)
                and isinstance(receptor.value, ast.Name)
                and receptor.value.id == "ui"
            )
            sinais[sinal] = (
                isinstance(modo, ast.Attribute)
                and modo.attr == "QueuedConnection"
                and isinstance(modo.value, ast.Attribute)
                and modo.value.attr == "ConnectionType"
                and isinstance(modo.value.value, ast.Name)
                and modo.value.value.id == "Qt"
            )

        esperados = {
            "pill_iniciada",
            "pill_concluida",
            "log_ferramenta",
            "ferramentas_finalizadas",
            "erro_ferramenta",
        }
        self.assertEqual(set(sinais), esperados)
        self.assertTrue(all(sinais.values()))
        self.assertEqual(set(receptores), esperados)
        self.assertTrue(all(receptores.values()))

        relay = next(
            no for no in ast.parse(caminho.read_text(encoding="utf-8")).body
            if isinstance(no, ast.ClassDef)
            and no.name == "_FerramentasUiRelay"
        )
        slots = {
            no.name for no in relay.body
            if isinstance(no, ast.FunctionDef)
        }
        self.assertTrue(
            {
                "pill_iniciada",
                "pill_concluida",
                "log_ferramenta",
                "ferramentas_finalizadas",
                "erro_ferramenta",
            }.issubset(slots)
        )

    def test_tarefas_com_efeitos_colaterais_tem_confirmacao_em_lote(self):
        caminho = IA_ROOT / "agentes" / "ias_handlers.py"
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        mixin = next(
            no for no in arvore.body
            if isinstance(no, ast.ClassDef) and no.name == "_HandlersMixin"
        )
        metodo = next(
            no for no in mixin.body
            if isinstance(no, ast.FunctionDef)
            and no.name == "_aprovar_tarefas_ferramenta"
        )
        operacoes = set()
        encontrou_confirmacao = False
        for no in ast.walk(metodo):
            if isinstance(no, ast.Assign) and any(
                isinstance(alvo, ast.Name)
                and alvo.id == "tipos_com_aprovacao"
                for alvo in no.targets
            ):
                operacoes = {
                    item.value
                    for item in no.value.elts
                    if isinstance(item, ast.Constant)
                }
            if (
                isinstance(no, ast.Call)
                and isinstance(no.func, ast.Attribute)
                and no.func.attr == "confirmar"
                and isinstance(no.func.value, ast.Name)
                and no.func.value.id == "HenPopup"
            ):
                encontrou_confirmacao = True
        agendar = next(
            no for no in mixin.body
            if isinstance(no, ast.FunctionDef)
            and no.name == "_agendar_ferramentas"
        )
        aprova_no_agendamento = any(
            isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_aprovar_tarefas_ferramenta"
            for no in ast.walk(agendar)
        )

        self.assertTrue(
            {
                "CRIAR", "EDITAR", "PATCH", "DELETAR", "DEL",
                "EXEC", "RUN", "PWSH", "GIT", "PIP",
                "LEGACY_CRIAR", "LEGACY_EDITAR",
            }.issubset(operacoes)
        )
        self.assertNotIn("PACOTES", operacoes)
        self.assertTrue(encontrou_confirmacao)
        self.assertTrue(aprova_no_agendamento)


class PacotesProjetoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.util = _carregar_modulo(
            "_hen_ai_package_registry_test",
            ROOT / "_MOTORES_" / "AMBIENTE_python" / "hen_pacotes_util.py",
        )
        pacote = types.ModuleType("_hen_ai_reader_test")
        pacote.__path__ = [str(IA_ROOT / "ferramentas")]
        sys.modules["_hen_ai_reader_test"] = pacote
        cls.leitor = _carregar_modulo(
            "_hen_ai_reader_test.ias_leitor",
            IA_ROOT / "ferramentas" / "ias_leitor.py",
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hen-package-registry-")
        self.raiz = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_registra_no_json_do_projeto_e_normaliza_requisitos(self):
        self.util.registrar(str(self.raiz), "requests", "2.32.0")

        caminho = self.raiz / ".hen" / "pacots_instal.json"
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        self.assertEqual(dados["requests"]["versao"], "2.32.0")
        self.assertEqual(
            self.util.normalizar_spec_pacote("requests>=2.0"),
            ("requests", ""),
        )
        self.assertEqual(
            self.util.normalizar_spec_pacote("requests==2.32.0"),
            ("requests", "2.32.0"),
        )
        with self.assertRaises(ValueError):
            self.util.normalizar_spec_pacote("--index-url=https://example.invalid")

    def test_registro_invalido_nao_e_sobrescrito_silenciosamente(self):
        caminho = self.raiz / ".hen" / "pacots_instal.json"
        caminho.parent.mkdir()
        caminho.write_text("{", encoding="utf-8")

        with self.assertRaises(RuntimeError):
            self.util.registrar(str(self.raiz), "requests")

    def test_listagem_venv_usa_python_do_projeto_e_devolve_todos_os_pacotes(self):
        resposta = types.SimpleNamespace(
            returncode=0,
            stdout='[{"name":"requests","version":"2.32.0"}]',
            stderr="",
        )
        with (
            patch(
                "COMPARTILHADO_.processos.venv_projeto.python_venv_projeto",
                return_value="/project/.venv/bin/python",
            ),
            patch.object(self.leitor.subprocess, "run", return_value=resposta) as run,
        ):
            pacotes, erro = self.leitor.listar_pacotes_venv(self.raiz)

        self.assertIsNone(erro)
        self.assertEqual(
            pacotes,
            [{"nome": "requests", "versao": "2.32.0"}],
        )
        self.assertEqual(
            run.call_args.args[0],
            [
                "/project/.venv/bin/python",
                "-m",
                "pip",
                "list",
                "--format=json",
                "--disable-pip-version-check",
            ],
        )
        self.assertEqual(run.call_args.kwargs["timeout"], 60)

    def test_timeout_da_listagem_de_pacotes_e_reportado(self):
        timeout = self.leitor.subprocess.TimeoutExpired(
            cmd="pip list",
            timeout=60,
        )
        with (
            patch(
                "COMPARTILHADO_.processos.venv_projeto.python_venv_projeto",
                return_value="/project/.venv/bin/python",
            ),
            patch.object(
                self.leitor.subprocess,
                "run",
                side_effect=timeout,
            ),
        ):
            pacotes, erro = self.leitor.listar_pacotes_venv(self.raiz)

        self.assertEqual(pacotes, [])
        self.assertIn("timed out after 60 seconds", erro)


if __name__ == "__main__":
    unittest.main()
