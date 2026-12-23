# Canhoto digital — Onda 2, Módulo 5

Comprovante de entrega consultável, com histórico: cada entrega pode
ter vários canhotos (pendente → recebido/divergência) sem sobrescrever
o anterior.

## O que foi feito

- Modelo `CanhotoEntrega` (app `expedicao`): empresa (escopo M1),
  vínculos referenciais com expedição, cliente, pedido de venda,
  faturamento e NF-e de saída; status `PENDENTE` / `RECEBIDO` /
  `DIVERGENCIA`; recebedor (nome/documento), data/hora da entrega,
  observações e foto/arquivo do canhoto assinado (PDF/PNG/JPG/WEBP,
  até 10 MB, em `media/expedicao/canhotos/`).
- API `/api/canhotos/` (CRUD + `GET /api/canhotos/resumo/` +
  `GET /api/canhotos/{id}/arquivo/`): busca por NF-e, pedido,
  faturamento, cliente, recebedor e código da expedição; filtro por
  status e por vínculos; escopo de empresa (M1) e módulo
  `estoque-logistica` (M2) via `EmpresaEscopoMixin`. Vínculos e
  empresa são herdados da expedição/NF-e/pedido quando não informados.
  Status `RECEBIDO` exige o nome de quem recebeu.
- Integração: o registro rápido de canhoto na expedição
  (`POST /api/expedicoes/{id}/canhoto/`, campos `canhoto_*`) continua
  igual e também gera um `CanhotoEntrega` recebido, consultável na
  página nova. Sem efeitos em estoque/financeiro/fiscal.
- Tela dedicada `/expedicao/canhotos` na grade de Logística
  (breadcrumb via shell, sem modal, sem submenu): resumo de
  pendências, formulário com foto, busca e filtro por status.

## Decisões (para o ok do Bruno)

1. Canhoto é registro histórico próprio — não substitui os campos
   `canhoto_*` da expedição; os dois coexistem e o registro rápido
   alimenta o histórico.
2. Status simples em três estados (pendente/recebido/divergência);
   divergência é anotação operacional, não bloqueia faturamento nem
   gera ocorrência automática.
3. Vínculos são opcionais e referenciais: dá para registrar canhoto
   só com a expedição (herda pedido/NF-e/cliente/empresa) ou avulso.
4. Excluir canhoto é exclusão de verdade (sem lixeira); o arquivo
   permanece no storage.
