# Guias DIFAL/FCP por UF — geração assistida (Etapa 4)

A partir de uma NF-e de saída autorizada com DIFAL/FCP
(`vICMSUFDest`/`vFCPUFDest` no XML), o ERP propõe a(s) guia(s) da UF de
destino, gera o registro + título a pagar e guia o operador na emissão
no portal da UF. **O ERP não emite a guia no portal** — isso continua
manual (assistido) até existir credenciamento/integração (ver final).

## Como funciona hoje (assistido)

1. Na página da NF-e de saída, seção **Guias DIFAL/FCP** → **Gerar
   guias** (página dedicada): confira UF, canal, receitas, valores
   (editáveis — o portal pode arredondar) e vencimento (padrão: data
   da nota; recolhimento por operação é na saída da mercadoria).
2. **Gerar registro + título a pagar**: cria uma `GuiaDifalFcp` por
   tributo com valor > 0 e um título a pagar por guia (origem
   `GUIA_DIFAL_FCP`, tributo ICMS, receita e chave da NF-e no título).
   Reexecutar não duplica (idempotência nota + tipo; guia cancelada
   libera nova geração).
3. Na página da guia: dados prontos para copiar (emitente,
   destinatário, chave, número/série, receita, valor, vencimento) e
   link direto do portal da UF. Emita lá, volte e registre número da
   guia, linha digitável/código de barras e anexe o PDF.
4. Pagou: **Marcar como paga** com data, valor e comprovante anexo.
   A baixa do título a pagar segue o fluxo normal do financeiro
   (conciliação bancária), para não duplicar com o extrato.
5. Lista geral em **Fiscal › Guias DIFAL/FCP**, com filtros por UF,
   status e vencimento.

Status: `GERADA` (registro criado, aguardando emissão/pagamento),
`PAGA`, `CANCELADA` (cancela também o título em aberto). Tudo com
auditoria central (`guia_difal_fcp_gerada`, `..._dados_portal`,
`..._paga`, `..._cancelada`).

## Tabela por UF (resumo)

Fonte em código: `backend/apps/fiscal/guia_difal_config_uf.py`,
espelhada na tabela `ConfiguracaoGuiaDifalUf` (ajustável sem deploy).

| Canal | UFs | DIFAL operação / apuração | FCP operação / apuração |
|---|---|---|---|
| GNRE On-Line (Portal GNRE, SEFAZ-PE) | 24 UFs (todas exceto AL, SP, ES) | 10010-2 / 10011-0 | 10012-9 / 10013-7 |
| DAR SEFAZ-AL (Cobrança DF-e) | AL | 13189-0 / 13190-3 | 50068-2 / 50069-0 |
| DARE-SP | SP | **a confirmar** | **a confirmar** |
| DUA Eletrônico SEFAZ-ES | ES | 386-7 (confirmar vigência) | 1030 / 1041 (**a confirmar**) |

- Receitas GNRE: nacionais (Convênio SINIEF 06/89, art. 88-A). O
  Portal GNRE atende 25 UFs; AL também aceita GNRE, mas o canal
  configurado é o DAR da SEFAZ-AL, usado na prática em 14/12/2026
  (NF-e 469, CONY/Maceió: DIFAL R$ 956,48 + FECOEP R$ 65,89, duas
  guias separadas).
- SP saiu do Portal GNRE: recolhimento por operação via DARE-SP
  (informando o número da NF-e) ou por apuração pela ferramenta de
  consolidação (Portaria SRE 21/2022). Códigos de receita do DARE não
  verificados — em branco na tabela, com alerta na tela. Não preencher
  de memória; confirmar na página oficial DIFAL da Fazenda-SP.
- ES usa o DUA Eletrônico. DIFAL 386-7 consta em roteiro oficial da
  SEFAZ-ES (2017); FECOEP 1030/1041 só em tabela de mercado. Confirmar
  no portal do DUA antes do primeiro uso.
- FCP em guia separada: o Convênio ICMS 236/2021 (cláusula quinta,
  § 2º) deixa a critério da UF. Confirmado separado só em AL; nas
  demais o ERP propõe guias separadas (sempre aceito) e marca
  `fcp_guia_separada = a confirmar`.
- Regime: por operação (sem inscrição na UF destino — caso Nexus) ou
  por apuração (com inscrição). A página de geração permite trocar;
  o padrão é por operação.

## Por que não gerar código de barras local

GNRE, DAR, DARE e DUA têm layout, convênio de arrecadação e número de
controle próprios da UF favorecida. Montar uma linha digitável
FEBRABAN genérica no ERP poderia gerar guia impagável ou creditada na
receita errada. Por isso linha digitável/código de barras são apenas
registrados a partir da guia emitida no portal.

## Integração automática (preparada, não ativa)

GNRE tem webservice de lote (Portal GNRE): envio de lote XML de guias,
consulta do resultado e retorno com número/linha digitável/PDF.
Requisitos antes de ativar:

1. Credenciamento/autorização de uso do webservice no Portal GNRE
   para o CNPJ emitente (e UFs favorecidas).
2. Certificado digital A1 já usado na NF-e (validar se o mesmo serve
   para o GNRE) + ambiente de homologação do portal para testes.
3. Implementar cliente do lote reusando `GuiaDifalFcp`: montar o XML
   a partir do `snapshot_dados`, gravar protocolo do lote, consultar
   resultado e preencher número/linha/PDF automaticamente — o status
   e o título a pagar não mudam.
4. SP (DARE) e ES (DUA) não entram no webservice GNRE: continuam
   assistidos (ou integração própria futura, se houver API oficial).

Enquanto isso, o fluxo assistido acima é o oficial — nenhuma tela
afirma emissão automática.
