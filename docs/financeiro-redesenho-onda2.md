# Financeiro — redesenho total (Onda 2)

Autorizado por Bruno em 2026-12-25 ("pode seguir com todos ai", fila inteira;
Financeiro apontado por ele em 2026-12-25 02:58 BRT). Dev do notebook,
sem deploy. Régua item a item: TOTVS, SAP, CIGAM, Sankhya, Softland, Gestor.

## Auditoria — o que já existia (forte, mantido)
Contas a pagar/receber com parcelas, baixas parciais, créditos, rateio por
categoria/centro de custo, conciliação bancária OFX/CSV com sugestão de
vínculo, fluxo de caixa previsto x realizado, aging, DRE gerencial com
drill-down, margem, relatórios com PDF, multiempresa+RBAC nos títulos.
Comissões de representação já geram título a pagar (origem REP_COMISSAO);
comissão de vendedor interno entra no item próprio da fila.

## Buracos encontrados e corrigidos
1. **Resumo ignorava o escopo de empresa** (`financeiro/resumo/` chamava o
   resumo sem `empresas_ids`: consolidado de tudo, vazando para restrito).
   Corrigido com o mesmo resolvedor de escopo das demais telas.
2. Sem inadimplência/régua de cobrança, sem alçada de aprovação, sem
   aplicações/empréstimos, sem boleto/Pix no título, sem painel consolidado.

## O que foi construído
- **Painel Financeiro** (`/financeiro/painel`, API `financeiro/painel/`):
  saldo em bancos por conta, receber/pagar hoje e em 30 dias, inadimplência
  %, fluxo projetado dia a dia por 30 dias, aplicações/empréstimos,
  aprovações pendentes. KPIs úteis, sem soma sem sentido.
- **Inadimplência e cobrança** (`/financeiro/inadimplencia`, API
  `financeiro/inadimplencia/`): vencidos com dias de atraso, multa e juros
  calculados pela configuração da empresa, valor atualizado, faixas
  1–30/31–60/61–90/+90, maiores devedores, etapa da régua e última ação.
  `ConfiguracaoFinanceira` por empresa (multa %, juros %/mês, dias da régua
  D+1/5/15/30, dias para protesto) e `AcaoCobranca` (lembrete, cobrança,
  negociação, protesto, jurídico; canal e próxima ação). Registrar cobrança
  direto da lista. Nada é enviado automaticamente ao cliente.
- **Alçadas de aprovação** (`/financeiro/aprovacoes`):
  `PoliticaAprovacaoPagamento` por empresa (valor mínimo) +
  `AprovacaoPagamento` (solicitar/aprovar/rejeitar com quem e quando).
  Baixa de conta a pagar acima da alçada é **bloqueada** sem aprovação
  prévia do valor; sem política ativa, nada muda no fluxo atual.
- **Aplicações e empréstimos** (`/financeiro/contratos`):
  `ContratoFinanceiro` (aplicação/empréstimo/financiamento, instituição,
  principal, saldo, taxa %/mês, vencimento, status), saldos no painel.
  Controle gerencial — sem integração bancária real.
- **Boleto/Pix no título**: nosso número, linha digitável, código de
  barras, status do boleto, txid e copia-e-cola do Pix (registro
  manual/retorno; emissão real depende de credencial do banco — não
  inventada).
- Navegação: aba "Cobrança e alçadas" no Financeiro; funções no hub/busca.
  Listas no padrão novo (compactas, badges, `tabular-nums`), sem modal,
  sem submenu, breadcrumb. Multiempresa + matriz/filiais/grupo + RBAC
  (`financeiro`) em tudo que é novo.
- Migration `financeiro/0017` aplicada no dev.

## Telas olhadas (screenshot autenticado, desktop + celular)
Painel, Inadimplência, Aprovações, Contratos, Visão geral e Contas a
receber — desktop 1440px e celular 390px, com dados reais do dev.
Defeitos achados e corrigidos: API nova 404 até reiniciar o backend dev
(sem reload); KPI estourando no celular (fonte responsiva). Painel e
inadimplência conferidos com os números reais do dev (67 títulos
vencidos, inadimplência alta porque a carteira aberta do dev está toda
vencida — dado, não defeito).

## Decisões aguardando ok do Bruno
1. Multa 2% e juros 1%/mês como padrão de cobrança (configurável por empresa).
2. Régua D+1/5/15/30 e protesto a partir de 30 dias como padrão.
3. Alçada só bloqueia quando houver política ativa cadastrada; valor da
   alçada é decisão dele (nenhuma política foi criada no dev).
4. Boleto/Pix é registro manual até existir credencial/integração bancária.
5. Aplicações/empréstimos é controle gerencial (saldo manual), sem
   rendimento automático nem geração de parcelas a pagar.

## Gates
- Backend `apps.financeiro`: 214 testes, 1 erro no teste de migration de
  backfill (consultava o modelo atual com schema em 0015, sem os campos de
  boleto); corrigido apontando o teste para a migration mais nova (0017) e
  rerodado com os 5 testes novos: 6/6 OK. Nenhum teste enfraquecido.
- Frontend: `navigation.test.ts` 9/9 (ícones únicos das funções novas),
  `financeiroUi4014.test.tsx` 6/6, `tsc --noEmit` 0 erros, `vite build`
  JS único `index-D8fmytox.js` sem `localhost:8000`.
- APIs novas autenticadas 200 com dados reais do dev (painel,
  inadimplência, aprovações, contratos, resumo com escopo).
