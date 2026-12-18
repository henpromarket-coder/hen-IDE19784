#ao; test_ia_chat_persistence.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import ast
import tempfile
import unittest
from pathlib import Path

from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias.historico_chat import (
    carregar_historico_chat,
    caminho_historico_chat,
    remover_historico_legado,
    salvar_historico_chat,
)
from _MOTORES_.INTELIGENCIA_ARTIFICIAL.Ias._regexes import (
    mensagem_autoriza_ferramenta,
    mensagem_pede_operacao,
)


ROOT = Path(__file__).resolve().parents[1]
IA_ROOT = ROOT / "_MOTORES_" / "INTELIGENCIA_ARTIFICIAL" / "Ias"


class HistoricoChatTests(unittest.TestCase):
    def test_autorizacao_de_ferramenta_usa_a_intencao_do_turno_atual(self):
        self.assertFalse(
            mensagem_autoriza_ferramenta("FICOU OTIMO", "CRIAR")
        )
        self.assertFalse(
            mensagem_autoriza_ferramenta(
                "Mandei ela criar e depois ela queria criar de novo",
                "CRIAR",
            )
        )
        self.assertFalse(
            mensagem_autoriza_ferramenta("Não quero criar isso", "CRIAR")
        )
        self.assertFalse(
            mensagem_autoriza_ferramenta(
                "Não quero que você crie isso", "CRIAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta("Crie os arquivos do módulo", "CRIAR")
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "Quero que você crie os arquivos do módulo", "CRIAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "Você pode tirar esse botão daqui?", "EDITAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "Então implementa isso aí Agora", "EDITAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "MANO APAGA TUDO ESSA PORRA", "DELETAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "Adicionar um botão Calcular no projeto", "EDITAR"
            )
        )
        self.assertTrue(
            mensagem_autoriza_ferramenta(
                "Execute a criação de todos esses arquivos agora", "CRIAR"
            )
        )
        self.assertFalse(mensagem_pede_operacao("PRONTO?",))
        self.assertTrue(
            mensagem_pede_operacao(
                "MANO APLICA ESSA PORRA NO PROJETO"
            )
        )

    def test_exportacao_usa_dialogo_nao_nativo_assincrono(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        metodo = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "_exportar_markdown"
        )
        chamadas = {
            no.func.attr
            for no in ast.walk(metodo)
            if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
        }
        atributos = {
            no.attr for no in ast.walk(metodo) if isinstance(no, ast.Attribute)
        }
        self.assertIn("open", chamadas)
        self.assertIn("DontUseNativeDialog", atributos)
        self.assertIn("fileSelected", atributos)
        self.assertNotIn("getSaveFileName", atributos)

    def test_guard_de_mutacao_precede_dispatch_nos_dois_pipelines(self):
        caminho = IA_ROOT / "agentes" / "ias_orquestrador.py"
        modulo = ast.parse(caminho.read_text(encoding="utf-8"))
        metodos = {
            no.name: no
            for no in ast.walk(modulo)
            if isinstance(no, ast.FunctionDef)
        }
        for nome in ("_on_fim", "_on_fim_grafo"):
            chamadas = [
                no.func.attr
                for no in ast.walk(metodos[nome])
                if isinstance(no, ast.Call)
                and isinstance(no.func, ast.Attribute)
            ]
            self.assertLess(
                chamadas.index("_bloquear_mutacoes_sem_pedido_atual"),
                chamadas.index("_processar_chamadas_legadas"),
            )
            self.assertLess(
                chamadas.index("_bloquear_mutacoes_sem_pedido_atual"),
                chamadas.index("_executar_ferramentas"),
            )

    def test_injecao_de_terminal_nao_reutiliza_autorizacao_anterior(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        metodo = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "injetar_contexto_terminal"
        )
        atribuicoes = [
            no for no in ast.walk(metodo)
            if isinstance(no, ast.Assign)
            and any(
                isinstance(alvo, ast.Attribute)
                and alvo.attr == "_mensagem_autorizacao_ferramentas"
                for alvo in no.targets
            )
        ]
        self.assertTrue(atribuicoes)
        self.assertTrue(
            any(
                isinstance(no, ast.Call)
                and isinstance(no.func, ast.Name)
                and no.func.id == "contexto_terminal_tem_erro"
                for no in ast.walk(atribuicoes[-1].value)
            )
        )

    def test_persistencia_completa_fica_em_hen_ia_e_filtra_system(self):
        with tempfile.TemporaryDirectory() as temp:
            raiz = Path(temp)
            caminho = caminho_historico_chat(raiz)
            mensagens = [
                {"role": "system", "content": "não persistir"},
                *(
                    {"role": "user", "content": str(indice)}
                    for indice in range(201)
                ),
            ]

            total = salvar_historico_chat(caminho, mensagens)
            carregado = carregar_historico_chat(caminho)

            self.assertEqual(caminho, raiz / ".hen" / "ia" / "chat_historico.json")
            self.assertEqual(total, 201)
            self.assertEqual(len(carregado), 201)
            self.assertEqual(carregado[0]["content"], "0")
            self.assertEqual(carregado[-1]["content"], "200")
            self.assertEqual(list(caminho.parent.glob("*.tmp")), [])

    def test_falha_de_serializacao_preserva_ultimo_historico_valido(self):
        with tempfile.TemporaryDirectory() as temp:
            caminho = caminho_historico_chat(Path(temp))
            salvar_historico_chat(
                caminho,
                [{"role": "user", "content": "versão válida"}],
            )

            with self.assertRaises(TypeError):
                salvar_historico_chat(
                    caminho,
                    [{"role": "user", "content": object()}],
                )

            self.assertEqual(
                carregar_historico_chat(caminho),
                [{"role": "user", "content": "versão válida"}],
            )
            self.assertEqual(list(caminho.parent.glob("*.tmp")), [])

    def test_zerar_remove_json_legado_que_seria_migrado_de_volta(self):
        with tempfile.TemporaryDirectory() as temp:
            raiz = Path(temp)
            hen = raiz / ".hen"
            ia = hen / "ia"
            ia.mkdir(parents=True)
            legado = hen / "chat_historico.json"
            atual = ia / "chat_historico.json"
            legado.write_text("[]", encoding="utf-8")
            atual.write_text('[{"role":"user","content":"novo"}]', encoding="utf-8")

            remover_historico_legado(raiz)

            self.assertFalse(legado.exists())
            self.assertTrue(atual.exists())

    def test_usuario_e_resultado_de_ferramenta_sao_salvos_antes_da_continuacao(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        metodo_usuario = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "_processar_mensagem_pronta"
        )
        chamada_append = next(
            no for no in ast.walk(metodo_usuario)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "append"
            and isinstance(no.func.value, ast.Attribute)
            and no.func.value.attr == "historico_chat"
        )
        chamada_save = next(
            no for no in ast.walk(metodo_usuario)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_salvar_historico_disco"
        )
        chamada_start = next(
            no for no in ast.walk(metodo_usuario)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_iniciar_ia"
        )
        self.assertLess(chamada_append.lineno, chamada_save.lineno)
        self.assertLess(chamada_save.lineno, chamada_start.lineno)

        orquestrador = ast.parse(
            (IA_ROOT / "agentes" / "ias_orquestrador.py").read_text(
                encoding="utf-8"
            )
        )
        metodo_ferramenta = next(
            no for no in ast.walk(orquestrador)
            if isinstance(no, ast.FunctionDef)
            and no.name == "_finalizar_barreira_ferramentas"
        )
        append_resultado = next(
            no for no in ast.walk(metodo_ferramenta)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "append"
            and isinstance(no.func.value, ast.Attribute)
            and no.func.value.attr == "historico_chat"
        )
        save_resultado = next(
            no for no in ast.walk(metodo_ferramenta)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_salvar_historico_disco"
        )
        self.assertLess(append_resultado.lineno, save_resultado.lineno)

    def test_pacotes_nao_sao_consultados_ou_anexados_em_toda_mensagem(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        envio = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "_processar_mensagem_pronta"
        )
        chamadas_envio = {
            no.func.id if isinstance(no.func, ast.Name)
            else no.func.attr if isinstance(no.func, ast.Attribute)
            else ""
            for no in ast.walk(envio)
            if isinstance(no, ast.Call)
        }
        self.assertNotIn("bloco_pacotes_instalados", chamadas_envio)
        self.assertNotIn(
            "Estado atual dos pacotes do projeto",
            {
                no.value
                for no in ast.walk(envio)
                if isinstance(no, ast.Constant) and isinstance(no.value, str)
            },
        )

        leitor = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.ClassDef)
            and no.name == "_LeitorProjetoWorker"
        )
        preparar = next(
            no for no in leitor.body
            if isinstance(no, ast.FunctionDef) and no.name == "rodar"
        )
        chamadas_preparacao = {
            no.func.id if isinstance(no.func, ast.Name)
            else no.func.attr if isinstance(no.func, ast.Attribute)
            else ""
            for no in ast.walk(preparar)
            if isinstance(no, ast.Call)
        }
        self.assertNotIn("listar_pacotes_venv", chamadas_preparacao)

    def test_reset_apaga_legado_antes_de_recarregar_o_gerenciador(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        reset = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "zerar_estado_ia"
        )
        remover = next(
            no for no in ast.walk(reset)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Name)
            and no.func.id == "remover_historico_legado"
        )
        carregar = next(
            no for no in ast.walk(reset)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "carregar"
            and isinstance(no.func.value, ast.Attribute)
            and no.func.value.attr == "_hen"
        )
        self.assertLess(remover.lineno, carregar.lineno)

    def test_injecao_do_terminal_e_salva_antes_de_iniciar_a_ia(self):
        painel = ast.parse(
            (IA_ROOT / "painel_ia.py").read_text(encoding="utf-8")
        )
        metodo = next(
            no for no in ast.walk(painel)
            if isinstance(no, ast.FunctionDef)
            and no.name == "injetar_contexto_terminal"
        )
        chamada_append = next(
            no for no in ast.walk(metodo)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "append"
            and isinstance(no.func.value, ast.Attribute)
            and no.func.value.attr == "historico_chat"
        )
        chamada_save = next(
            no for no in ast.walk(metodo)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_salvar_historico_disco"
        )
        chamada_start = next(
            no for no in ast.walk(metodo)
            if isinstance(no, ast.Call)
            and isinstance(no.func, ast.Attribute)
            and no.func.attr == "_iniciar_ia"
        )
        self.assertLess(chamada_append.lineno, chamada_save.lineno)
        self.assertLess(chamada_save.lineno, chamada_start.lineno)


if __name__ == "__main__":
    unittest.main()
