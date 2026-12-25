# Módulo 12 — Folha / RH (Onda 2)

Autorizado por Bruno em 2026-12-25 ("pode seguir com todos ai", incluindo o Módulo 12).
Dev do notebook, sem deploy. Benchmark item a item: TOTVS, SAP, CIGAM, Sankhya
(folha, férias, ponto, benefícios, eSocial/Reinf como controle).

## Auditoria — o que já existia

- `Colaborador` (Cadastros) já tinha dados pessoais, documentos (CPF, RG/CIN,
  CTPS, PIS, título, CNH), endereço, contato de emergência, cargo/departamento
  e usuário vinculado — reaproveitado, sem duplicar cadastro.
- RBAC já tinha o módulo `folha-rh` no catálogo; a navegação mostrava
  "Módulo em desenvolvimento".
- Não existia: vínculo empregatício por empresa, salário, folha, holerite,
  férias, ponto, benefícios, provisões, obrigações de RH.

## O que foi construído

Backend: novo app `apps.folha_rh`, rotas em `/api/rh/`, escopo multiempresa
(+ filiais/grupo) e RBAC `folha-rh` em todas as ViewSets.

- **Vínculo de emprego** (`VinculoEmprego`): colaborador × empresa, matrícula,
  cargo/departamento, salário, tipo de contrato (CLT/PJ/estágio/temporário/
  autônomo), jornada, admissão, desligamento (motivo, tipo de rescisão, aviso
  prévio), dependentes de IRRF, dados bancários (conta mascarada em lista),
  centro de custo. Desligar gera folha de rescisão calculada.
- **Tabelas legais parametrizadas** (`TabelaLegal`): INSS progressivo, IRRF
  (faixas, dedução por dependente, desconto simplificado), FGTS e parâmetros
  (INSS patronal, RAT, terceiros, multa FGTS, hora extra, adicional noturno),
  sempre com vigência — nenhum número mágico escondido no código. Seed com as
  tabelas 2025 e aviso para conferir a vigência.
- **Rubricas** padrão (salário, hora extra, adicional noturno, férias, 1/3,
  13º, aviso prévio, INSS, IRRF, VT, VR, plano de saúde, falta, adiantamento)
  com incidência INSS/IRRF/FGTS; empresa nula = compartilhada.
- **Folha** (`FolhaMensal` + `Holerite` + itens): mensal, adiantamento, 13º
  1ª/2ª parcela, férias e rescisão. Cálculo com salário proporcional
  (admissão/desligamento/faltas), hora extra do ponto, descontos de
  benefícios (VT limitado a 6% do salário), INSS/IRRF/FGTS, encargos
  patronais e custo total. Recalcular é idempotente enquanto não fechada.
  Holerite em PDF com itens, bases e líquido.
- **Férias**: programação por período aquisitivo, abono, aprovação gerando a
  folha de férias calculada (dias/30 + 1/3, INSS/IRRF), saldo por período com
  vencimento concessivo.
- **Ponto**: registro manual e importação CSV colada
  (`matricula;data;entrada;saida_almoco;retorno_almoco;saida`), horas
  trabalhadas/extras/falta calculadas e banco de horas do mês.
- **Benefícios**: VT/VR/VA/plano de saúde/odonto/seguro de vida, valor da
  empresa e desconto do colaborador integrados à folha.
- **Provisões**: férias (+1/3), 13º e encargos sobre provisões por
  competência/empresa, geradas no cálculo da folha mensal.
- **Obrigações eSocial/Reinf**: controle de prazos e status (eSocial
  S-1200/S-1210/S-2299, EFD-Reinf R-4010, FGTS Digital, DCTFWeb) com evento
  de conferência em JSON gerado no fechamento. **Nada é transmitido** — é
  controle e conferência; a entrega oficial é do contador.
- **Integração Financeiro**: títulos a pagar idempotentes da folha fechada
  (líquido, INSS, IRRF, FGTS, encargos) com competência e vencimento.
- **Integração Contábil**: lançamento em partida dobrada (rascunho) da folha
  fechada, idempotente por origem/referência.
- **Meus holerites**: colaborador com usuário vê só os próprios holerites e
  baixa o PDF, sem precisar do módulo Folha/RH.

Frontend: telas dedicadas em `/rh` (painel com KPIs úteis, custo por
departamento, férias próximas, obrigações pendentes), `/rh/colaboradores`
(lista padrão novo, detalhe 360, formulário em seções, desligamento sem
modal), `/rh/folhas` e detalhe com holerites expansíveis e ações
calcular/fechar/gerar títulos/gerar lançamentos, `/rh/ferias`, `/rh/ponto`,
`/rh/beneficios`, `/rh/tabelas` (tabelas legais + rubricas), `/rh/obrigacoes`
(+ provisões) e `/rh/meus-holerites`. Sem modal, sem submenu lateral,
breadcrumb, documento mascarado em lista.

## Regras e limites (importante)

- **Cálculo gerencial/de conferência.** Tabelas seed são as de 2025 com
  vigência aberta — conferir/atualizar em Tabelas legais a cada mudança
  legal. Fechamento oficial, guias e transmissão eSocial/Reinf/FGTS Digital
  são do contador.
- Rescisão é estimativa gerencial (saldo de salário, aviso prévio, férias
  vencidas/proporcionais + 1/3, 13º proporcional, multa de 40% do FGTS sobre
  saldo estimado). Não substitui o TRCT oficial.
- Saldo de FGTS é estimado (8% × salário × meses de vínculo); o saldo real
  vem do extrato da Caixa.
- Ponto é registro/importação simples; não é REP-P homologado nem trata
  acordo de compensação/escala 12×36 automaticamente.

## Decisões aguardando ok do Bruno

1. Tabelas seed 2025 com vigência aberta até serem substituídas na tela de
   Tabelas legais (conferir se já quer cadastrar a tabela do ano corrente).
2. Encargos patronais padrão: INSS patronal 20% + RAT 2% + terceiros 5,8%
   (parametrizável) — confirmar o RAT/FAP real da Nexus.
3. Desconto de VT limitado a 6% do salário; VR/VA e plano de saúde pelo
   valor do colaborador cadastrado no benefício.
4. Folha de férias/rescisão separada da mensal (competência própria), padrão
   dos grandes ERPs.
5. Lançamento contábil da folha nasce como rascunho para conferência/postagem
   no Contábil, nunca postado automaticamente.
6. Obrigações geradas no fechamento com prazos padrão (dia 15/20 do mês
   seguinte) — ajustar se o contador trabalhar com outra agenda.
7. Colaborador com usuário enxerga apenas os próprios holerites; RH/admin
   enxerga todos da empresa do contexto (RBAC por empresa/filial).
