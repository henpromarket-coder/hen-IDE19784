#ao; test_diff_alignment.py
#: ─────────────────/───────────────────────
#: hen-IDE feita por Brasileiros 
#: para Brasileiros!
#: ───────────────────────/─────────────────

import importlib.util
from pathlib import Path


_CAMINHO = (
    Path(__file__).resolve().parents[1]
    / "_MOTORES_"
    / "EDITORES"
    / "Editor"
    / "_diff_alignment.py"
)
_SPEC = importlib.util.spec_from_file_location("hen_diff_alignment", _CAMINHO)
_MODULO = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULO)
alinhar_linhas_diff = _MODULO.alinhar_linhas_diff
alinhar_linhas_diff_unificado = _MODULO.alinhar_linhas_diff_unificado


def test_insercao_cria_linha_vazia_alinhada_no_lado_anterior():
    diff = alinhar_linhas_diff("alpha\nomega\n", "alpha\nnova\nomega\n")

    assert diff["linhas_antes"] == ["alpha", "", "omega"]
    assert diff["linhas_depois"] == ["alpha", "nova", "omega"]
    assert diff["numeros_antes"] == [1, None, 2]
    assert diff["numeros_depois"] == [1, 2, 3]
    assert diff["alteradas_antes"] == []
    assert diff["alteradas_depois"] == [1]
    assert diff["adicionadas"] == 1
    assert diff["removidas"] == 0


def test_substituicao_com_tamanhos_diferentes_preserva_alinhamento():
    diff = alinhar_linhas_diff(
        "inicio\nantiga\nfim\n",
        "inicio\nnova\nextra\nfim\n",
    )

    assert diff["linhas_antes"] == ["inicio", "antiga", "", "fim"]
    assert diff["linhas_depois"] == ["inicio", "nova", "extra", "fim"]
    assert diff["numeros_antes"] == [1, 2, None, 3]
    assert diff["numeros_depois"] == [1, 2, 3, 4]
    assert diff["alteradas_antes"] == [1]
    assert diff["alteradas_depois"] == [1, 2]
    assert diff["adicionadas"] == 2
    assert diff["removidas"] == 1


def test_remocao_mostra_linha_vazia_no_lado_atual():
    diff = alinhar_linhas_diff("a\nremovida\nb\n", "a\nb\n")

    assert diff["linhas_antes"] == ["a", "removida", "b"]
    assert diff["linhas_depois"] == ["a", "", "b"]
    assert diff["numeros_antes"] == [1, 2, 3]
    assert diff["numeros_depois"] == [1, None, 2]
    assert diff["alteradas_antes"] == [1]
    assert diff["alteradas_depois"] == []
    assert diff["adicionadas"] == 0
    assert diff["removidas"] == 1


def test_arquivos_iguais_e_vazios_tem_resultado_estavel():
    igual = alinhar_linhas_diff("a\nb\n", "a\nb\n")
    vazio = alinhar_linhas_diff("", "")

    assert igual["linhas_antes"] == ["a", "b"]
    assert igual["linhas_depois"] == ["a", "b"]
    assert igual["adicionadas"] == 0
    assert igual["removidas"] == 0
    assert vazio["linhas_antes"] == [""]
    assert vazio["linhas_depois"] == [""]
    assert vazio["numeros_antes"] == [None]
    assert vazio["numeros_depois"] == [None]


def test_diff_unificado_mostra_remocao_e_adicao_em_uma_coluna():
    diff = alinhar_linhas_diff_unificado(
        "inicio\nversao antiga\nfim\n",
        "inicio\nversao nova\nextra\nfim\n",
    )

    assert diff["linhas"] == [
        "inicio",
        "versao antiga",
        "versao nova",
        "extra",
        "fim",
    ]
    assert diff["numeros"] == [1, 2, 2, 3, 4]
    assert diff["tipos"] == [
        "igual",
        "removida",
        "adicionada",
        "adicionada",
        "igual",
    ]
    assert diff["adicionadas"] == 2
    assert diff["removidas"] == 1


def test_diff_unificado_mostra_exclusao_e_arquivo_vazio():
    removido = alinhar_linhas_diff_unificado(
        "antes\nlinha removida\ndepois\n",
        "antes\ndepois\n",
    )
    vazio = alinhar_linhas_diff_unificado("", "")

    assert removido["linhas"] == ["antes", "linha removida", "depois"]
    assert removido["tipos"] == ["igual", "removida", "igual"]
    assert removido["adicionadas"] == 0
    assert removido["removidas"] == 1
    assert vazio["linhas"] == [""]
    assert vazio["numeros"] == [None]
    assert vazio["tipos"] == ["igual"]
