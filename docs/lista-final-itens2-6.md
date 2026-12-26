# Lista final do ERP — itens 2 a 6 (25/12/2026, dev, sem deploy)

Decisões registradas na execução (nenhuma decisão pendente do Bruno foi
executada: cláusula de 24 meses, restringir usuários, 14 testes de
Cadastros, boleto/Pix e IA seguem aguardando ele).

## 2. Criação de regra fiscal + EFD Contribuições
- Tela única `/regras-fiscais/nova` (saída/entrada): conjunto de regras
  novo ou existente + onde vale (geral/NCM/produto), sem modal; depois
  segue para o formulário de impostos já ligado. Conjunto novo nasce na
  empresa ativa; excluir conjunto com regras é bloqueado (inativar).
- API de cenários de saída/entrada passou a aceitar criar/editar
  (antes só leitura; rotas explícitas de saída ganharam POST/PATCH/DELETE).
- EFD Contribuições: arquivo TXT de **conferência** da apuração fechada
  (blocos 0/C/M, saldos PIS/COFINS), botão na Apuração Fiscal. Nada é
  transmitido; não é arquivo oficial do PVA.

## 3. O que falta comprar
- `/compras/falta-comprar`, por empresa (ativa/grupo/consolidado) e RBAC
  de compras: pedidos de venda abertos (não faturado) + estoque mínimo
  − saldo disponível (físico − atendimentos pendentes) − compras a
  caminho (não recebido) = quantidade sugerida, só quem falta.
- Quantidades na unidade de estoque do item (conversão já calculada).
- Atalhos pré-preenchidos: cotar com fornecedores e criar pedido de
  compra (produto + quantidade sugerida); pedidos ligados clicáveis.
- Estoque mínimo é do produto e vale por empresa na visão consolidada.

## 4. Foto do produto na proposta + meta da empresa
- Produto ganhou foto (cadastro do produto, enviar/trocar). Aparece no
  item da proposta na tela e no PDF (miniatura ao lado da descrição);
  sem foto, layout igual ao anterior. Snapshot guarda o caminho da foto.
- Painel de comissões: KPI "Meta da empresa" com faturado × meta, barra
  de atingimento e quanto falta, por empresa (`metas_empresa`, mantido
  `metas_equipe` por compatibilidade).

## 5. Aviso ao cliente + demonstrativo da representada
- Expedição: registro de aviso de saída/entrega/ocorrência (canal, quem
  foi avisado, mensagem com texto padrão editável) + evento na linha do
  tempo. **Nenhuma mensagem real é enviada.**
- Fechamento de comissão: importar/colar o demonstrativo da representada
  (referência; base; comissão — CSV ou arquivo) e conferir × apuração:
  confere, valor diferente, só no demonstrativo dela, falta no
  demonstrativo dela, com totais e diferença. Conferência fica salva;
  apuração não é alterada. Referência casa com nº do pedido (nosso, da
  representada ou do cliente), documento ou id do lançamento.

## 6. Detalhe próprio de cliente e fornecedor
- `/clientes/:id` e `/fornecedores/:id`: visão 360 completa já aberta
  (KPIs clicáveis filtrados, listas ligadas, condições por empresa,
  dados), histórico/notas e atalhos (nova proposta/pedido de compra
  pré-preenchidos, pedidos filtrados, editar cadastro).
- Clique na lista abre o detalhe; botão editar continua indo ao formulário.
