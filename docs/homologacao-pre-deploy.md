# Homologação pré-deploy — ERP Nexus/Vex (25/12/2026)

Autorizado por Bruno em 25/12/2026 (18:18, 18:19, 18:25 e 18:27 BRT):
homologar clicando de verdade no dev do notebook (`localhost:5174`), sem
deploy em produção e sem transmitir NF-e/NFS-e/SPED de verdade; reanalisar
lacunas módulo a módulo contra TOTVS/SAP/CIGAM/Sankhya/Softland/Gestor e
contra o uso real da Nexus (comércio de válvulas/conexões, vende antes de
comprar) e da Vex (representação sem estoque, comissão); e tirar todo nome
técnico da interface (quem usa não é dev).

Backend e frontend foram reiniciados após a última mudança e conferidos
servindo (5174 responde, backend saudável). Login feito como usuário real
de teste `[TESTE]-homolog` (superusuário criado para a homologação e
apagado ao final). Dados de teste rotulados `[TESTE]`, apagados ao final
com prova (ver seção final).

## Fluxos clicados ponta a ponta

| # | Fluxo | Resultado | Evidência |
|---|-------|-----------|-----------|
| 1 | Comercial: proposta → pedido → faturamento (rascunho) → título → baixa | PASSOU com 1 defeito corrigido | cliente/proposta PROP-20261225-0001 pela tela (buscas digitadas e selecionadas), análise aprovada no Financeiro, pedido PV-20261225-0001, faturamento FAT-20261225-0001 confirmado, NF-e rascunho RASCUNHO-FAT-101 gerada após correção (antes erro 500), título CR-2026-000073 criado e baixado via Pix. Título da NF-e só nasce após autorização — não transmitido, por regra da homologação |
| 2 | Compras: cotação → pedido → recebimento → estoque → título a pagar | PASSOU com correção de comportamento | cotação CF-20261225-0001, resposta e comparativo; pedido PC-20261225-0001 (R$ 100). **Achado: marcar Recebido na mão não mexia no estoque nem gerava título.** Decisão registrada: recebimento de verdade já existe na conferência da nota de compra (entra estoque, gera conta a pagar e baixa o pedido); marcar Recebido na mão agora é **bloqueado** com aviso claro na tela e no servidor, para não duplicar estoque/título quando a nota for conferida |
| 3 | Expedição: parada → rota → assinatura → NF-e entregue → canhoto; coleta | PASSOU (entrega e coleta) | EXP-20261225-0001 assinada na tela → entregue ao cliente, canhoto consultável; coleta EXP-20261225-0002 assinada → retirado do fornecedor. Marcar a NF-e como entregue não foi provado porque a busca da expedição não acha nota rascunho pelo cliente (defeito 11, registrado) |
| 4 | Comissões: meta/faixa → fechamento → título a pagar | PASSOU com defeito corrigido | meta R$ 10.000, faixa 50%→2%, painel 102% / R$ 204, fechamento gerou título a pagar. Vendedor sem empresa sumia da tela — corrigido (vendedor compartilhado) |
| 5 | Folha: vínculo → folha → holerite PDF → títulos/lançamento | PASSOU | vínculo CLT R$ 3.000, folha dez/2026 líquido R$ 2.746,59, INSS R$ 253,41, FGTS R$ 240, folha fechada, títulos e lançamentos gerados. PDF do holerite baixado e conteúdo conferido (nome, salário, INSS, líquido). Saldo de férias mostrava "undefined" — corrigido na causa com teste |
| 6 | Representação: contrato → comissão → NFS-e manual → título | PASSOU | representada e contrato CTR-20261225-0001 com versão vigente (5%, dia 10); pedido PR-20261210-0001 confirmado; nota da representada R$ 1.000 importada e vinculada; apuração criou comissão de R$ 50; fechamento FC-20261231-0002 conferido, aprovado e fechado; nota de serviço manual TESTE-9001 registrada; conta a receber gerada e título CR-2026-000074 criado no Financeiro. Nada transmitido |
| 7 | Cadastros 360 filtrado | PASSOU | cliente/fornecedor [TESTE], Visão 360 recolhida com resumo; abrir mostra KPIs clicáveis; "A pagar em aberto" do fornecedor abre Contas a Pagar já filtrado nele (aviso de filtro na tela); títulos do cliente filtrados provados |
| 8 | E-mails: caixa de teste, compor/responder/assinatura/rascunho | PASSOU na tela (limite declarado) | caixa de teste com assinatura criada, compor abre, responder preenche destinatário/assunto, salvar rascunho envia para a pasta Rascunhos da caixa. Como não há caixa real com senha no dev, a mensagem respondida foi simulada na tela e o salvamento interceptado — o comportamento real de leitura/envio é coberto pelos testes automatizados do módulo. Nada enviado para fora |
| 9 | Multiempresa/RBAC usuário restrito + grupo | PASSOU com defeito corrigido | usuário restrito (só Comercial, empresa 1): home só Comercial, propostas abrem, Financeiro/RH/Cadastros mostram "Acesso negado" claro. Filial [TESTE] criada e ligada à matriz; **trocar para "grupo (matriz + filiais)" voltava sozinho para a matriz** — corrigido na causa com teste e retestado clicando (grupo fica ativo, propostas carregam, volta para a matriz) |
| 10 | Painel/home desktop e celular | PASSOU | home e painel com indicadores reais no desktop; no celular (390×844) home, painel, rota do motorista, folha, comissões/metas, e-mails, cliente 360 e assinatura olhados em captura, sem rolagem lateral. PDF da proposta baixado e conferido (%PDF, 12.316 bytes) |

### Defeitos achados clicando

1. **Preço do item não atualiza o total na tela antes de salvar** — ao
   digitar quantidade 2 e preço R$ 100, o total continuou R$ 0,00 na tela;
   depois de salvar, R$ 200,00. Quem vende não vê o total que está
   montando. **Causa achada e corrigida:** o campo de preço chamava uma
   função inexistente ao digitar (erro também apontado pelo typecheck);
   corrigido para o conversor de preço unitário e typecheck limpo.
2. **Campos quantidade/preço do item sem nome ligado ao campo** — leitor
   de tela e automação não acham "Quantidade negociada"/"Preço por PC"
   pelo nome. (registrado; não bloqueia o uso)
3. **Situação crua do sistema na tela** — "EM_FATURAMENTO" no painel de
   faturamento. Corrigido para "Em faturamento".
4. **Fórmula de programador na análise financeira** —
   `exposicao_atual = CR aberto + ...` visível para o Financeiro.
   Corrigido para linguagem do negócio.
5. **Documento do vendedor exposto na busca** — a busca de vendedor na
   proposta mostrava o CPF inteiro como "Código". Corrigido: busca de
   vendedor/colaborador não mostra mais o documento.
6. **Gerar NF-e rascunho do faturamento quebrava (erro 500)** — a nota nascia sem empresa emitente (campo obrigatório desde o multiempresa). Corrigido na causa e retestado: nota rascunho criada.
7. **Cotação aceita resposta vazia** — registrar resposta sem preço/quantidade conclui a cotação com R$ 0,00 e 'menor preço'. Corrigido: resposta respondida exige preço e quantidade maiores que zero, com mensagem clara (gate a rodar).
8. **Empresas de teste antigas no dev** — 11 empresas "Emit" (ids 2–12,
   criadas em novembro por testes) aparecem no seletor de empresa e na
   proposta, poluindo a escolha. Não são desta homologação; apagar é
   decisão do Bruno (são dados do dev, mas não fui eu que criei).
9. **Análise financeira**: "snapshot", "dossiê", "birô" na tela — nomes
   trocados (ver lista).

10. **Pedido de compra marcado Recebido não recebia nada** — corrigido:
    marcar Recebido na mão é bloqueado (tela e servidor, com teste) e o
    aviso explica que o recebimento acontece na conferência da nota de
    compra, que entra o estoque, gera a conta a pagar e baixa o pedido.
    Decisão: não receber pelo pedido sozinho para não duplicar quando a
    nota do fornecedor for conferida.
11. **Busca de nota na expedição não acha nota rascunho** pelo nome do
    cliente — só lista notas autorizadas antigas.

Commits: `835c36a` (nomes claros + NF-e rascunho com empresa emitente) e
`516de0d` (leva final). Gates finais: testes de
navegação/nomes/empresa ativa, typecheck limpo e testes do servidor das
áreas tocadas (pedido de compra, férias, cotação, vendedor).

## Nomes trocados (antes → depois) — para Bruno aprovar/ajustar

Rotas mantidas; só o nome que aparece mudou, consistente entre tela
inicial, menu do módulo, caminho no topo (breadcrumb) e busca.

| Antes | Depois | Por quê |
|-------|-------|---------|
| Dashboard | Painel de indicadores | inglês |
| CRM | Relacionamento com clientes | sigla |
| Leads / Novo lead | Interessados / Novo interessado | inglês |
| Pipeline | Funil de vendas | inglês |
| follow-up(s) | retorno(s) combinado(s) | inglês |
| Ponte CRM ↔ Comercial | Interessados que viraram proposta | jargão |
| Kardex por produto/corrida | Movimentações do estoque | jargão contábil |
| Inbox Fiscal | Notas recebidas | inglês |
| NF-e Saída | Notas fiscais de venda (NF-e) | sigla com nome claro |
| NF-e Entrada (base) | Notas de compra antigas (histórico) | "(base)" é termo de dev |
| CT-e (base) / CT-e Entrada | Transportes antigos (CT-e) / Conhecimento de transporte (CT-e) | idem |
| NF-e Saída (base) | Notas de venda antigas (histórico) | idem |
| Status SEFAZ | Situação na Secretaria da Fazenda | sigla |
| MDF-e | Manifesto de transporte (MDF-e) | sigla com nome claro |
| RNC / RMA | Problemas de qualidade e devoluções | sigla |
| SPED | Arquivos fiscais do governo (SPED) | sigla com nome claro |
| XMLs e Docs. de Terceiros | Notas e documentos de terceiros | termo de dev |
| Parâmetros Tributários | Impostos da representação | jargão |
| NFS-e de Comissões | Nota de serviço das comissões (NFS-e) | sigla com nome claro |
| Alçadas de Compras | Limites de aprovação de compras | jargão |
| Admin do servidor | Caixas de e-mail da empresa | termo de dev |
| Checklist de fechamento | Lista de conferência do fechamento | inglês |
| KPIs (descrições) | números/indicadores | sigla |
| (RBAC) na descrição de Acessos | removido | sigla de dev |
| Famílias | Famílias de produtos | deixar claro |
| herança dimensional | medidas padrão de cada grupo | jargão |
| Atendimentos Operacionais | Separação e atendimento de pedidos | nome do dia a dia |
| Gestão de Resultado / DRE | Resultado da empresa / lucro e margem | jargão contábil |
| Mapeamentos | Contas de cada operação | termo de dev |
| Regras legadas | Regras antigas | jargão |
| Cenário / Escopo (regras fiscais) | Regra de imposto / Onde a regra vale | jargão |
| Painel Gerencial (representação) | Resumo da representação | claro |
| Chatter | Histórico e notas | inglês |
| Pipeline (Kanban) | Funil de vendas | inglês |
| Lead time | Prazo de entrega do fornecedor | inglês |
| Cockpit Reforma 2027+ | Painel da reforma tributária (2027 em diante) | inglês |
| Simulador Fiscal Dual-Tax | Simulador da reforma tributária ano a ano | inglês |
| Payload XML Raw / XML resposta bruta | Arquivo da nota (XML) / arquivo e resposta recebida | termo de dev |
| xPed / infAdProd / infCpl no pedido | removidos; "vai automaticamente para a nota fiscal" | nome de campo do XML |
| Complemento técnico (infAdProd…) | Complemento opcional da descrição | idem |
| snapshot imutável / idempotente (fechamento) | valores travados / cálculo que pode repetir sem duplicar | termo de dev |
| Homologação fiscal da proposta | Conferência fiscal da proposta | claro |
| EM_FATURAMENTO | Em faturamento | código interno |
| fórmula exposicao_atual = … | "Quanto o cliente já deve: …" | fórmula de programador |

Mantidos de propósito (são do negócio): NF-e, CT-e, MDF-e, NFS-e (sempre
com nome claro ao lado), CFOP, NCM, ICMS/IPI/PIS/COFINS, DANFE, corrida
(lote do aço), polegada/rosca BSP/NPT, DIFAL/FCP nas guias (nome da guia
do Estado), certificado A1.

## Lacunas — varredura módulo a módulo

Régua: TOTVS Protheus, SAP Business One, CIGAM, Sankhya, Softland
(metais) e Gestor da Sight (ferro/aço), cruzada com o uso real:
Nexus revende sem capital de giro (vende antes de comprar, cotação pela
especificação, certificado de qualidade por corrida), Vex representa sem
estoque e vive de comissão protegida.

| Módulo | Itens da régua conferidos | Falta / fraco / ok |
|--------|---------------------------|--------------------|
| Comercial (propostas/pedidos) | proposta com validade, conversão parcial, análise de crédito, tabela de preço, venda triangular, margem por item, PDF, follow-up de proposta vencida | OK no essencial. FRACO: total não atualiza ao digitar preço (defeito 1); proposta vencida não gera tarefa automática de retorno para o vendedor. |
| Compras | cotação comparativa, pedido, recebimento com conferência, alçada, prazo do fornecedor, compra casada com a venda (vende antes de comprar) | OK cotação/pedido/recebimento/alçada. FRACO: vínculo compra↔venda é pelo atendimento do pedido; falta visão "o que falta comprar para os pedidos vendidos" numa tela só (necessidade de compra). |
| Estoque | saldo, reserva, movimentações, inventário, curva ABC/giro, depósito/localização, corrida/lote, corte, montagem | OK amplo. FRACO: 99 lotes sem rastreabilidade no dev (dado); preço de venda zerado em 223 produtos (dado, decisão do Bruno precificar). |
| Expedição/logística | separação, rota do motorista, coleta, entrega com assinatura, canhoto, ocorrência | OK. FRACO: sem roteirização por endereço/mapa (custo/decisão), sem aviso automático ao cliente (WhatsApp/e-mail) quando sai para entrega. |
| Fiscal | NF-e saída/entrada, CT-e, MDF-e, manifestação, apuração, guias DIFAL/FCP, certificado, reforma 2027 | OK amplo. FALTA: criar regra fiscal pela tela (cards "em breve"); EFD Contribuições não gera arquivo. Ambos já listados em pontas abertas. |
| Financeiro | títulos, baixa, conciliação, cobrança/inadimplência, alçada de pagamento, fluxo, orçamento, aplicações/empréstimos, boleto/Pix manual | OK amplo. FRACO: boleto/Pix é manual (sem banco integrado — custo/decisão); cobrança não envia sozinha (decisão registrada). |
| Representação (Vex) | contrato com anti-circunvenção, pedido intermediado, comissão, fechamento, NFS-e, recebimento, documentos de terceiros | OK. FRACO: alerta de cliente protegido contatado pela representada depende de registro manual; sem conciliação automática do demonstrativo da representada (importar planilha dela e bater). |
| Comissões internas | meta, faixa, ranking, fechamento → título, estorno em cancelamento | OK. Decisões aguardando ok (faixa no mês inteiro, sem reabertura). |
| Folha/RH | vínculo, folha, holerite, férias, ponto, benefícios, provisões, obrigações sem transmitir | OK gerencial. Limite declarado: não é folha oficial (contador fecha), ponto não é relógio homologado. |
| Qualidade | certificado por corrida, certificado de fornecedor, problema/devolução, quarentena | OK. |
| Catálogo | produto por família/medida/rosca/material, composição, equivalência de fornecedor | OK e é o diferencial (especificação). FRACO: sem foto do produto na proposta/PDF. |
| Cadastros | cliente/fornecedor/transportadora, 360, duplicidade, condições por empresa, matriz/filial | OK. FRACO: sem página de detalhe própria (só editar com 360) — decisão registrada. |
| Relacionamento (ex-CRM) | interessados, oportunidades, atividades, conversão para proposta | OK básico. FRACO: sem campanha/disparo (não é o foco; decisão). |
| Painel de indicadores (BI) | por área, período, ranking, margem | OK. FRACO: sem meta × realizado de vendas da empresa no painel (meta só por vendedor/equipe em Comissões). |
| Contábil | plano, lançamentos, balancete, resultado, balanço, arquivos do governo, patrimônio | OK. EFD Contribuições falta (acima). |
| Contador | pacote do mês, lista de conferência, histórico com prova | OK. |
| E-mails | caixas por usuário/empresa, entrada unificada, enviar como, assinatura, admin de caixas | OK ler/enviar. FALTA ligar o ajudante do servidor para criar/apagar caixa (vai com o deploy, decisão registrada). |
| Auditoria/notificações | quem alterou o quê, avisos agrupados | OK. |
| Multiempresa/acessos | empresa/grupo/todas, papel por empresa/módulo, troca de empresa no documento | OK; varredura com usuário restrito nesta homologação. FRACO: 15 usuários antigos com acesso total (dado; restringir é decisão do Bruno). |
| Perguntar ao ERP | pergunta em português sem custo | OK determinístico. IA de verdade = custo/provedor, decisão do Bruno. |

### Implementado nesta leva (sem custo, sem transmissão, sem deploy)

- Renomeação completa acima.
- Situação do faturamento em português; fórmula da análise em linguagem
  do negócio.
- Bloqueio de "Recebido" manual no pedido de compra com aviso claro.
- Grupo matriz+filiais fica ativo no seletor (não volta para a matriz).
- Preço do item atualiza ao digitar (função inexistente corrigida).
- Saldo de férias com os campos que a tela lê; documento fora das buscas
  de vendedor/colaborador; caixa de e-mail nova nasce na empresa ativa;
  resposta de cotação exige preço e quantidade.

### Depende de decisão/custo do Bruno (priorizado)

1. Apagar as 11 empresas "Emit" de teste do dev (poluem o seletor).
2. Restringir os 15 usuários com acesso total legado.
3. Criar regra fiscal pela tela e gerar EFD Contribuições (leva Fiscal).
4. Boleto/Pix com banco integrado e cobrança automática (custo).
5. Aviso automático ao cliente na expedição (WhatsApp/e-mail) e mapa/rota.
6. Visão "o que falta comprar" para pedidos vendidos (necessidade).
7. Conciliar demonstrativo da representada importando a planilha dela.
8. Foto do produto na proposta/PDF; meta da empresa no painel.
9. IA de verdade no "Perguntar ao ERP" (provedor/custo/privacidade).
10. Página de detalhe própria de cliente/fornecedor.
11. Decisões já registradas nos docs de cada módulo (comissões, folha,
    representação 24 meses, etc.) e em `docs/auditoria-pontas-abertas.md`.

## Dados de teste apagados (prova)

Apagados do banco do dev em transação única: **107 registros** — usuários
20/21, clientes 69/70, fornecedor 46, colaborador 7 e vínculo 4, filial
17, proposta 79, pedido 92, faturamento 101, NF-e rascunho 108, títulos
152–158 (com parcelas/baixa/eventos), cotação 2, pedido de compra 59,
expedições 21/22 com canhotos e eventos, meta 3/faixa 2/fechamento de
comissão do vendedor 1, folha 2 com holerite e lançamento contábil 4,
representada 3, contrato 3 com versão, pedido de representação 1,
documentos de terceiros 1/2 com lotes/logs/vínculo, lançamento de
comissão 1, fechamentos 1/2, nota de serviço manual 1, conta a receber 1
e caixa de e-mail de teste 1. Os 2 arquivos XML de custódia da
representação (imutáveis pela tela) saíram por SQL direto, só os ids de
teste.

Prova depois de apagar: busca por `[TESTE]` em todos os campos de texto
de todos os modelos retornou **só o contrato CTR-20261224-0002** (teste
anterior, da FV, que fica para o Bruno olhar/apagar); todos os ids acima
retornam 0. Arquivos da homologação apagados: 60 scripts/credencial/
resultados e a pasta de capturas com 135 imagens. Arquivos antigos de
gate/m10 que já estavam no notebook não foram tocados.
