# IA no ERP (Onda 2) — consulta em linguagem natural sem custo

Data: 2026-12-25. Estado: implementado no dev, sem commit/deploy.

## Decisão desta etapa

**Nenhum LLM, nenhuma chave de API, nenhum custo novo.** O que entrou é um
interpretador determinístico: a pergunta em português é normalizada (sem
acento/caixa) e casada contra um catálogo fechado de intenções frequentes;
cada intenção roda uma consulta ORM comum, somente leitura, com o mesmo
escopo multiempresa e o mesmo RBAC das telas. Pergunta fora do catálogo não
inventa resposta — devolve o que sabe responder, já filtrado pelos módulos
que o usuário pode ver.

Chamar isso de "IA" na tela seria exagero: a tela se chama **Perguntar ao
ERP** (`/consulta-erp`, função no módulo Dashboard/Painéis).

## O que responde hoje

| Intenção | Exemplo | Módulo RBAC | Definição do número |
|---|---|---|---|
| Faturamento do mês (ou mês passado) | "Qual foi o faturamento deste mês?" | comercial | Pedidos marcados como faturados com data no período — **mesma regra do BI comercial**, para não criar um terceiro número no ERP |
| Propostas abertas | "Quantas propostas estão abertas?" | comercial | Status aberta/pendente/reaberta (mesma regra do BI), quantidade + valor |
| Pedidos a faturar | "Quais pedidos estão a faturar?" | comercial | Pedidos ainda não faturados nem cancelados ("valor a faturar" do BI) |
| Contas a receber vencidas | "Quanto tenho a receber vencido?" | financeiro | Títulos RECEBER com vencimento < hoje e saldo aberto > 0; sem a palavra "vencida", responde o total em aberto e rotula como em aberto |
| Contas a pagar vencidas | idem | financeiro | Idem para PAGAR |
| Estoque baixo | "Quais produtos estão com estoque baixo?" | estoque-logistica | Saldo **físico** (sem quarentena) ≤ ponto de pedido ou estoque mínimo efetivo (parâmetro por empresa, senão cadastro do produto). O painel de estoque avançado usa o *disponível* (desconta reservas/compromissos), então os dois podem diferir — o texto da resposta diz qual é este |
| Comissões do mês (ou mês passado) | "Quanto foi de comissões neste mês?" | comercial e/ou representacao | Vendedores: fechamentos da competência (líquido). Representação: lançamentos da competência com sinal, fora cancelados/estornados. Cada parte só entra se o usuário tem o módulo dela |

Toda resposta traz: número principal, texto em pt-BR, detalhes, itens
quando ajuda (títulos mais antigos, produtos abaixo do mínimo), **link para
a tela** correspondente, escopo de empresa aplicado e período quando houver.

## Como funciona

- Backend: `backend/apps/core/consulta_natural.py` (catálogo, interpretador
  e consultas) + `consulta_natural_views.py`.
- Endpoint: `GET /api/consulta-natural/?pergunta=...`. GET de propósito: é
  consulta somente leitura, então o papel **visualizador** também pergunta.
  Sem `pergunta`, devolve só as sugestões (a tela carrega daqui).
- Frontend: `frontend/src/pages/ConsultaNaturalPage.tsx` +
  `services/api/consultaNatural.ts`. Pergunta, sugestões clicáveis,
  histórico da sessão (só em memória da tela), resposta com número e link.
  Sem modal, seguindo o padrão Onda 2. A empresa ativa vai no header
  `X-Empresa-Id` pelo interceptor existente.

## RBAC e multiempresa

- Autenticado + `RbacPermission`: pedir empresa sem vínculo (header/query)
  é **403**, igual às outras APIs.
- Módulo conferido **por intenção**: sem o módulo, a pergunta direta é 403
  e a intenção nem aparece nas sugestões nem na resposta de "não sei".
- Escopo de empresa com a mesma semântica de `EmpresaEscopoMixin`: empresa
  ativa filtra; consolidado de usuário restrito = só as empresas dos
  vínculos (nunca vaza); admin/legado sem contexto = tudo (fail-safe do
  Módulo 1). Grupo matriz+filiais (`grupo:<id>`) também é respeitado.
- Estoque legado sem empresa (monoempresa) só entra quando a empresa
  padrão (Nexus) está no escopo — nunca vaza para outra empresa.
- Somente leitura: nenhuma intenção grava, emite, baixa ou altera nada.

Testes: `backend/apps/core/tests/test_consulta_natural_onda2.py`
(interpretador, respostas, isolamento entre empresas, consolidado sem
vazamento, 403 de empresa e de módulo, sugestões filtradas, comissões por
parte/módulo, visualizador, pergunta desconhecida).

## Limites honestos desta etapa

- Só entende as intenções do catálogo e variações de palavras-chave; não
  entende pergunta composta ("e no mês passado, por vendedor?"), filtro por
  cliente/produto, nem período arbitrário (só mês atual/passado onde faz
  sentido).
- Não conversa: cada pergunta é independente (o histórico da tela é só
  visual).
- Adicionar intenção nova = código novo (padrão + consulta + teste), de
  propósito: número errado com cara de certo é pior que "não sei".

## Desenho para um LLM futuro (decisão do Bruno)

Quando/se o Bruno aprovar chave e custo, o LLM entra **atrás** deste
catálogo, nunca no lugar dele:

1. **Interpretação**: o modelo recebe a pergunta e devolve apenas a
   intenção + parâmetros estruturados (período, filtros) dentro do
   catálogo existente — ou "não sei". Ele não escreve SQL, não acessa o
   banco e não calcula número nenhum.
2. **Execução**: as consultas continuam sendo as funções determinísticas
   deste módulo, com o mesmo escopo/RBAC aplicados **antes** de qualquer
   dado sair do servidor. O modelo nunca vê dado de empresa/módulo que o
   usuário não pode ver; idealmente nem vê os valores, só a intenção.
3. **Redação** (opcional): o modelo pode reescrever a resposta em tom mais
   natural a partir do JSON já calculado, sem poder alterar números —
   conferir por teste que os valores do texto batem com o JSON.
4. **Fallback**: sem chave, com erro do provedor ou acima do teto de custo,
   volta o interpretador determinístico atual, sem a tela quebrar.
5. **Custo e privacidade a decidir antes**: provedor/modelo, teto mensal,
   o que pode sair do servidor (pergunta do usuário pode conter nome de
   cliente), retenção do provedor, e registro de uso por usuário/empresa.
   Nada disso foi escolhido nem contratado nesta etapa.

Critério para valer a pena: perguntas reais fora do catálogo aparecendo com
frequência. Até lá, ampliar o catálogo determinístico é mais barato e
previsível.
