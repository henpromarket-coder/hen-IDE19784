"""Ajuda do SAC — Sistema de Análise e Conhecimento."""

from COMPARTILHADO_.ajuda.atalhos import tecla_de
from CONFIGURA_.gerenciador_tema import tema_global


def texto() -> str:
    destaque = tema_global().cor("grafo.no_texto", "#4ec994")
    atalho_json = tecla_de("ide::AbrirConfiguracoesSAC")
    return f"""
<h3 style='color:{destaque}'>SAC — Sistema de Análise e Conhecimento</h3>
<ul>
  <li><b>Projeto:</b> analisa a estrutura e mostra índice, árvore e alertas.</li>
  <li><b>Documentação:</b> gere documentos, README e docstrings quando quiser;
      ações de IA só rodam quando solicitadas.</li>
  <li><b>Configurações:</b> ajuste extensões, itens ignorados e limites na aba
      <b>Configurações</b>; clique em <b>Salvar preferências</b>.</li>
  <li><b>JSON do SAC:</b> abra <code>sac.json</code> com
      <code>{atalho_json}</code>.</li>
</ul>
<p>Os dados do projeto ficam em <code>.hen/sac/</code>. O SAC não sobrescreve
as notas nem as decisões do usuário.</p>
"""
