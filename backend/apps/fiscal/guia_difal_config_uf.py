"""Tabela de configuração das guias DIFAL/FCP por UF de destino (Etapa 4).

Fonte de verdade em código, espelhada no banco por
``ConfiguracaoGuiaDifalUf`` (migration 0088) para permitir ajuste manual
sem deploy. O serviço mescla: linha do banco (se existir) sobre estes
padrões.

O que está confirmado e o que não está:

- GNRE On-Line (Portal GNRE, mantido pela SEFAZ-PE): canal de 25 UFs —
  todas exceto SP e ES. Receitas nacionais (Convênio SINIEF 06/89,
  art. 88-A): DIFAL consumidor final não contribuinte outra UF por
  operação 10010-2 / por apuração 10011-0; FCP por operação 10012-9 /
  por apuração 10013-7.
- AL: DAR próprio da SEFAZ-AL (Cobrança DF-e / Portal do Contribuinte),
  usado na prática em 14/12/2026 para a NF-e 469 (CONY, Maceió/AL):
  DIFAL por operação 13189-0, FECOEP por operação 50068-2, guias
  separadas. Por apuração: 13190-3 / 50069-0 (informado na mesma
  operação). A SEFAZ-AL também aceita GNRE como alternativa.
- SP: DARE-SP (a GARE foi descontinuada; SP saiu do Portal GNRE).
  Canal confirmado na página oficial DIFAL da Fazenda-SP; os códigos de
  receita do DARE NÃO foram verificados — ficam em branco, marcados
  ``receitas_confirmadas=False`` (a confirmar no portal antes de usar).
- ES: DUA eletrônico da SEFAZ-ES. DIFAL EC 87/2015 código 386-7 consta
  em roteiro oficial da SEFAZ-ES (2017) e em tabelas de mercado;
  FECOEP por operação 1030 / por apuração 1041 consta apenas em tabela
  de mercado. Tudo marcado a confirmar a vigência no portal do DUA.

FCP em guia separada: o Convênio ICMS 236/2021 (cláusula quinta, § 2º)
deixa a critério da UF de destino exigir o FCP em guia própria ou na
mesma guia do DIFAL. Sem confirmação UF a UF, o padrão do ERP é propor
guias separadas (uma receita por guia — sempre aceito), e o campo
``fcp_guia_separada`` fica ``None`` (a confirmar) fora de AL, onde as
duas guias separadas foram geradas na prática.
"""

from __future__ import annotations

PORTAL_GNRE_NOME = 'Portal GNRE On-Line (SEFAZ-PE)'
PORTAL_GNRE_URL = 'https://www.gnre.pe.gov.br/'

RECEITAS_GNRE = {
    'receita_difal_operacao': '10010-2',
    'receita_difal_apuracao': '10011-0',
    'receita_fcp_operacao': '10012-9',
    'receita_fcp_apuracao': '10013-7',
}

OBS_GNRE = (
    'GNRE On-Line: selecionar a UF favorecida, receita nacional e '
    'informar a chave da NF-e como documento de origem. FCP proposto em '
    'guia separada; algumas UFs aceitam GNRE única com mais de uma '
    'receita (a confirmar por UF).'
)

UFS_27 = [
    'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT',
    'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO',
    'RR', 'SC', 'SP', 'SE', 'TO',
]


def _gnre(uf: str) -> dict:
    return {
        'uf': uf,
        'canal': 'GNRE',
        'portal_nome': PORTAL_GNRE_NOME,
        'portal_url': PORTAL_GNRE_URL,
        **RECEITAS_GNRE,
        'fcp_guia_separada': None,
        'receitas_confirmadas': True,
        'observacoes': OBS_GNRE,
        'fonte': 'Convênio SINIEF 06/89 art. 88-A (receitas nacionais GNRE).',
    }


CONFIG_PADRAO_POR_UF: dict[str, dict] = {uf: _gnre(uf) for uf in UFS_27}

CONFIG_PADRAO_POR_UF['AL'] = {
    'uf': 'AL',
    'canal': 'DAR_UF',
    'portal_nome': 'SEFAZ-AL — Cobrança DF-e (Portal do Contribuinte)',
    'portal_url': 'https://contribuinte.sefaz.al.gov.br/cobrancadfe/#/',
    'receita_difal_operacao': '13189-0',
    'receita_difal_apuracao': '13190-3',
    'receita_fcp_operacao': '50068-2',
    'receita_fcp_apuracao': '50069-0',
    'fcp_guia_separada': True,
    'receitas_confirmadas': True,
    'observacoes': (
        'DAR/CB da SEFAZ-AL, uma guia por tributo (DIFAL e FECOEP '
        'separados), gerado pela chave da NF-e na Cobrança DF-e. '
        'Alternativa aceita pela SEFAZ-AL: GNRE (10010-2 / 10012-9 por '
        'operação). Confirmado na prática em 14/12/2026 (NF-e 469).'
    ),
    'fonte': 'Uso real NF-e 469 (14/12/2026) + FAQ DIFAL SEFAZ-AL.',
}

CONFIG_PADRAO_POR_UF['SP'] = {
    'uf': 'SP',
    'canal': 'DARE_SP',
    'portal_nome': 'Fazenda-SP — DIFAL EC 87/2015 (DARE-SP)',
    'portal_url': 'https://portal.fazenda.sp.gov.br/servicos/DIFAL',
    'receita_difal_operacao': '',
    'receita_difal_apuracao': '',
    'receita_fcp_operacao': '',
    'receita_fcp_apuracao': '',
    'fcp_guia_separada': None,
    'receitas_confirmadas': False,
    'observacoes': (
        'SP não usa o Portal GNRE: recolhimento por operação via '
        'DARE-SP informando o número da NF-e, ou por apuração pela '
        'ferramenta de consolidação (Portaria SRE 21/2022). Códigos de '
        'receita do DARE A CONFIRMAR no portal antes do primeiro uso — '
        'não preencher de memória.'
    ),
    'fonte': 'Página oficial DIFAL Fazenda-SP (canal); receitas a confirmar.',
}

CONFIG_PADRAO_POR_UF['ES'] = {
    'uf': 'ES',
    'canal': 'DUA_ES',
    'portal_nome': 'SEFAZ-ES — DUA Eletrônico',
    'portal_url': 'https://www.sefaz.es.gov.br/',
    'receita_difal_operacao': '386-7',
    'receita_difal_apuracao': '386-7',
    'receita_fcp_operacao': '1030',
    'receita_fcp_apuracao': '1041',
    'fcp_guia_separada': None,
    'receitas_confirmadas': False,
    'observacoes': (
        'ES não usa o Portal GNRE: recolhimento via DUA Eletrônico '
        '(menu DUA no site da SEFAZ-ES), informando o número da NF-e '
        'nas informações complementares. DIFAL 386-7 consta em roteiro '
        'oficial SEFAZ-ES (2017); FECOEP 1030/1041 só em tabela de '
        'mercado. Confirmar vigência dos códigos no portal do DUA '
        'antes do primeiro uso.'
    ),
    'fonte': 'Roteiro SEFAZ-ES (DIFAL 386-7); FECOEP a confirmar.',
}


def config_padrao_uf(uf: str) -> dict | None:
    """Cópia da configuração padrão da UF (None se UF desconhecida)."""
    cfg = CONFIG_PADRAO_POR_UF.get((uf or '').strip().upper())
    return dict(cfg) if cfg else None
