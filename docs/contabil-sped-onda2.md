# Onda 2, Módulo 11 — Contábil + SPED

## O que já existia (auditoria)
- App `contabil` esqueleto: `PlanoConta` (sem natureza/analítica/referencial),
  `Lancamento` avulso de uma perna só e balancete do mês sem saldo anterior.
- Tela `/contabil` (plano de contas) e `/contabil/balancete`.
- Apuração fiscal persistida com fechamento e **prévia** EFD ICMS/IPI
  (`sped_efd_icms_ipi_txt.py`), exportação de XMLs para o contador.
- Não existia: partida dobrada, postagem/estorno, mapeamento por evento,
  lançamento automático, razão, DRE contábil, balanço, fechamento de
  período, ECD, controle de obrigações SPED nem pré-validação de arquivo.

## O que foi construído
- **Plano de contas** ganhou natureza (D/C), analítica/sintética, conta
  referencial ECD e ativa/inativa. Seed idempotente do plano referencial
  (Ativo/Passivo/PL/Receitas/Custos e Despesas) + mapeamentos padrão da
  empresa, sem sobrescrever ajuste do contador.
- **Lançamento em partida dobrada** (`LancamentoContabil` + partidas):
  rascunho → postado → estornado (correção só por lançamento inverso);
  valida balanceamento, conta analítica ativa e período aberto; exclusão
  só de rascunho. Lançamento legado continua entrando nos relatórios.
- **Mapeamento por evento** (venda NF-e, compra NF-e, recebimento,
  pagamento, imposto apurado) por empresa.
- **Automáticos idempotentes** da competência: NF-e de saída autorizada em
  produção, NF-e de entrada autorizada em produção e baixas financeiras
  não estornadas — referência única por origem, sem duplicar ao regerar.
- **Relatórios**: balancete com saldo anterior/débitos/créditos/saldo
  atual, razão por conta com saldo corrido, DRE (receitas − custos e
  despesas, deduções negativas) e balanço com equação
  Ativo = Passivo + PL + resultado acumulado e flag `confere`.
- **Fechamento de período** mensal por empresa (fechar/reabrir); período
  fechado bloqueia postagem.
- **SPED**: controle de obrigações por competência (EFD ICMS/IPI, EFD
  Contribuições, ECD, ECF, EFD-Reinf) com prazo de referência, status,
  hash, linhas e validação. Geração automática: **ECD** (bloco I: plano,
  saldos I150/I155, lançamentos I200/I250, contadores bloco 9) e **EFD
  ICMS/IPI** reaproveitando a prévia existente a partir da apuração
  fechada. **Pré-validação estrutural** interna (formato, abertura/
  encerramento, contadores 9900/9999). Download do arquivo e marcação
  manual de entregue. **Nada é transmitido** — PVA/SEFAZ/Receita é do
  contador.
- **Painel BI** com KPIs da competência, pendências (mapeamento faltante,
  rascunhos, SPED vencido, plano vazio), últimos lançamentos e obrigações.
- Multiempresa + RBAC módulo `contabil` em todas as APIs novas; CNPJ
  mascarado na obrigação SPED.
- Telas dedicadas sem modal: `/contabil/painel`, `/contabil/lancamentos`
  (+ novo e detalhe), `/contabil/relatorios`, `/contabil/sped`,
  `/contabil/mapeamentos`, mantendo plano de contas e balancete atuais.

## Decisões aguardando ok do Bruno
1. Plano referencial e contas referenciais ECD são **sugestão inicial** —
   o contador deve conferir/ajustar códigos referenciais antes da ECD
   oficial; seed nunca sobrescreve ajuste manual.
2. Automáticos contabilizam pelo **valor total** da NF-e/baixa, sem abrir
   impostos (ICMS/PIS/COFINS) em partidas separadas; imposto entra pelo
   evento `IMPOSTO_APURADO` quando lançado. Abrir impostos por documento
   é evolução possível.
3. NF-e de entrada de terceiro (sem empresa emitente própria) é
   contabilizada na **empresa ativa** da geração; entrada própria de
   outra empresa do grupo é ignorada.
4. ECD gerada é **estrutural/prévia** (layout simplificado, sem
   assinatura, sem I350 encerramento de resultado, sem bloco J): serve
   para conferência e pré-validação, não para entrega direta no PVA.
5. EFD Contribuições, ECF e EFD-Reinf ficam sob **controle de
   prazo/status**; geração automática não foi construída (arquivo do
   contador). EFD ICMS/IPI reaproveita a prévia existente, que também é
   estrutural.
6. Prazos das obrigações são **referência interna** (dia 20 mês seguinte,
   Reinf/Contribuições dia 15, ECD maio e ECF julho do ano seguinte) —
   confirmar no calendário oficial de cada ano.
7. Resultado acumulado no balanço soma grupos 3/4 de **todo o histórico**
   postado; não há encerramento anual automático transferindo para
   Lucros/Prejuízos Acumulados.
8. Formulários de mapeamento/lançamento usam select de conta do plano
   (sem busca digitável); centro de custo é texto livre na partida.
