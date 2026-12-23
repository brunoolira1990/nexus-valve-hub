# Vendedor externo — Onda 2, Módulo 4

Vendedor externo com acesso restrito, carteira de clientes e comissão.
Reaproveita o cadastro `Vendedor` do comercial (2.3.2), o escopo de
empresa do M1 e o RBAC do M2; nenhum modelo paralelo foi criado.

## Modelo

- `Vendedor.tipo` (`INTERNO`/`EXTERNO`, default `INTERNO`),
  `Vendedor.comissao_percentual` (default 0) e `Vendedor.empresa`
  (FK opcional; vazio = legado, sem recorte de empresa).
- `CarteiraCliente`: vínculo vendedor↔cliente único, com `ativo`
  (remover desativa, não apaga) e `desde`.
- Migration `comercial/0051` — só dev, sem deploy.

## Regras

- Vendedor `EXTERNO` ativo com usuário vinculado: enxerga só as
  próprias propostas e pedidos de venda (lista e detalhe), só ele
  mesmo na lista de vendedores, a própria carteira (leitura) e só as
  próprias comissões. Ao criar/editar proposta ou pedido, o vendedor
  é forçado para ele.
- Escrita do cadastro e da carteira: equipe interna. Externo recebe
  403 ao tentar alterar (inclusive a própria comissão).
- Admin global (superusuário/grupo admin) nunca é restringido.
  Vendedor interno e usuário sem vínculo: comportamento legado.
- Comissão: percentual do vendedor sobre o valor faturado com NF-e
  gerada (`FaturamentoPedidoVenda` status `GERADO_NFE`, itens menos
  frete do faturamento), período pela data de geração da NF-e.
  Faturamento parcial entra quando a NF-e dele é gerada; pedido sem
  faturamento não gera comissão.

## API e tela

- `GET/POST /api/vendedores/{id}/carteira/`,
  `DELETE /api/vendedores/{id}/carteira/{carteira_id}/` (desativa),
  `GET /api/vendedores/comissoes/?inicio=&fim=&vendedor_id=`.
- Tela dedicada `/comercial/vendedores-externos` (grade Comercial,
  breadcrumb via shell, sem modal): cadastro inline, carteira e
  relatório de comissões por período.

## Decisões para o ok do Bruno

1. Comissão só sobre faturado com NF-e gerada (não sobre pedido
   aberto nem proposta aprovada), base sem frete.
2. Carteira é informativa/vínculo comercial: não bloqueia o externo
   de vender para cliente fora da carteira (só recorta o que ele vê
   pelo vendedor do documento).
3. Percentual único por vendedor (sem regra por produto/cliente);
   o `comissao_percentual` de item de proposta segue existindo e não
   entra neste cálculo.
4. Vínculo do usuário ao vendedor continua manual no cadastro
   (campo usuário); papel/módulos do externo seguem no RBAC (M2).
