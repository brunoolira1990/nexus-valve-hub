# Rota do motorista sem internet

Pedido do Bruno em 27/12/2026: "o módulo motorista deveria funcionar
offline também, porque se não tiver internet na rua?"

## Como funciona para o motorista

1. Ao abrir a rota com internet, ela fica guardada **naquele aparelho**,
   só para o motorista que está logado. Na tela aparece "Rota guardada
   neste aparelho, atualizada às 08:12".
2. Sem internet, a rota guardada abre do mesmo jeito, com a faixa:
   "Sem internet — mostrando a rota salva neste aparelho, atualizada às
   08:12. Você pode continuar trabalhando…"
3. Tudo o que ele faz sem internet fica guardado no aparelho, com a
   **hora real em que foi feito**:
   - Saí e Cheguei;
   - Ocorrência (o texto que ele escreveu);
   - Conferir carga / conferir coleta, com divergência e motivo;
   - Entregar e assinar / Coletar e assinar (nome e documento de quem
     recebeu, o desenho da assinatura, foto e canhoto em papel, se
     houver; localização só se já houver permissão, sem travar o clique);
   - Adicionar parada de documento que já estava no aparelho (a lista
     de notas/pedidos vista com internet);
   - Mudar a ordem das paradas.
4. Na tela fica o contador honesto: "3 registros aguardando internet —
   serão enviados sozinhos", com a lista do que está aguardando e a
   hora de cada registro. Quando a internet volta, o envio é
   automático, na ordem em que foi feito. Também há o botão "Tentar
   enviar agora".
5. Se o escritório recusar um registro (por exemplo, horário do
   celular muito adiantado), o registro **não some**: fica na lista com
   o motivo, botão "Tentar de novo" e, só depois de confirmar,
   "Descartar".

## O que ainda precisa de internet

- **Buscar documento novo** para adicionar parada. Sem internet, a tela
  avisa "precisa de internet para buscar documento novo" e mostra só os
  documentos que já estavam no aparelho. Escolher um deles guarda a
  parada para entrar na rota quando a internet voltar.
- Abrir a rota **pela primeira vez** naquele aparelho (precisa ter
  aberto uma vez com internet para ficar guardada).
- Entrar no sistema (login) e ver telas fora da rota/canhotos.
- Navegar no mapa (o endereço fica visível na rota guardada; o mapa em
  si depende do aplicativo de mapas do celular).

## Horários

O horário gravado no escritório é o **do aparelho, na hora do clique**
— saída, chegada, conferência, assinatura e a marca de NF-e entregue
usam esse horário, não o da hora em que a internet voltou. No histórico
da parada aparece "Registro feito sem internet em 27/12 às 09:41 e
recebido depois", para o gestor saber a diferença.

Proteção contra relógio errado: registro com horário mais de 15
minutos no futuro, ou guardado há mais de 30 dias, é recusado com
aviso na tela do motorista, e o registro continua guardado para tentar
de novo depois de acertar o relógio.

## Reenvio não duplica

Cada registro nasce no aparelho com uma chave única. Se a internet
voltar no meio do envio e o mesmo registro for enviado de novo, o
escritório reconhece a chave e responde com o que já foi feito — não
cria segundo canhoto nem segunda conferência.

## Conflito: parada já concluída no escritório

Desenho escolhido (o mais seguro): **nada é sobrescrito em silêncio**.

Se, enquanto o motorista estava sem internet, a parada foi concluída,
cancelada ou alterada no escritório, ao chegar o registro dele:

- o status, o recebedor e o horário já registrados **não mudam**;
- o que o motorista fez fica guardado no histórico da parada, com a
  hora dele: "Motorista registrou: Assinatura de Maria (cliente).
  A parada já estava "Entregue cliente" no escritório quando este
  registro chegou. Nada foi sobrescrito: ficou guardado para o
  escritório conferir.";
- a assinatura vira um **canhoto em divergência** (visível na tela de
  Canhotos, com o desenho e a foto), para o gestor decidir;
- conferência atrasada fica no histórico com itens e divergências,
  sem mexer nos itens já conferidos;
- o motorista vê um aviso na tela da rota explicando o que aconteceu,
  com botão "Entendi".

## Segurança no aparelho

- Só a rota do motorista logado fica guardada; rota de outro motorista
  ou de outra empresa não entra no aparelho.
- Nenhuma senha é guardada.
- **Sair do sistema apaga** a rota e os registros guardados. Se houver
  registro aguardando internet, a tela de sair avisa antes, dizendo
  quantos são e que serão apagados sem chegar ao escritório.
- Se outro usuário entrar no mesmo aparelho, os dados guardados do
  anterior são apagados e ele não vê nada do outro.
- O aplicativo continua **sem guardar respostas do sistema em geral**:
  o que fica no aparelho é só a rota desenhada para isso (paradas,
  endereço, telefone, documento e itens) e os registros aguardando
  envio.

## Para o gestor

- Canhotos em divergência vindos de assinatura sem internet aparecem
  na tela de Canhotos e no resumo de divergências.
- O histórico de cada parada (expedição) mostra os registros feitos
  sem internet, com a hora real e a observação de conflito quando
  houver.
- A NF-e só é marcada como entregue com a assinatura aplicada; em
  conflito, a marca que já existia é mantida.

## Pedágios, combustível e quilometragem

Ampliação pedida pelo Bruno em 27/12/2026 à noite, na mesma rota e na
mesma fila sem internet:

- **Pedágio**: valor, data/hora (já vem preenchida, pode corrigir),
  praça/local, como pagou (dinheiro, cartão, Pix, tag, Sem Parar),
  foto do comprovante e parada ligada, se quiser. Sem internet fica
  guardado e entra sozinho depois, com a hora real.
- **Abastecimento**: valor total, litros, preço por litro calculado
  (pode informar outro), combustível (diesel, gasolina, etanol, Arla),
  posto, odômetro no abastecimento, como pagou, foto da nota e parada
  ligada. Também funciona sem internet.
- **Quilometragem**: km ao sair e km ao voltar, com o km rodados do
  dia calculado na tela. Km ao voltar menor que o de sair **não entra
  em silêncio**: a tela avisa, pede para conferir e só registra com a
  confirmação "Conferi e está certo mesmo assim" marcada; o gestor vê
  o aviso "conferir" na lista.
- **Veículo**: não há cadastro de veículo no ERP hoje (só a placa na
  expedição). Decisão: placa é texto simples no registro, preenchida
  da parada quando houver e lembrada no aparelho — sem cadastro
  gigante. Se um dia houver cadastro de frota, o vínculo entra aqui.
- **Gestor**: tela "Pedágios e combustível" com lista e totais,
  filtro por motorista, placa e período; tocar num registro abre a
  rota daquele dia já filtrada. Motorista vê só os próprios registros.
- **Financeiro**: nada gera conta a pagar automática. Fica registrado
  e visível. Proposta para decisão do Bruno, se quiser depois: ao
  fechar o dia/semana, o gestor confere os registros e gera um título
  de reembolso/despesa por motorista a partir dos totais, com os
  comprovantes anexados — só com o ok dele, não está ativado.

## Navegação

- Cada parada tem botão grande **Navegar** (abre o aplicativo de mapas
  do celular já com o destino) e botão **Waze**, além de **Ligar** e
  **WhatsApp** quando há telefone do destino.
- **Navegar pela rota**, no topo, monta o caminho com as paradas que
  faltam em sequência (pontos no caminho até a última).
- O link é montado no aparelho a partir da rota guardada, então
  funciona mesmo sem internet. Quem navega é o aplicativo de mapas:
  o mapa baixado nele é responsabilidade dele — o ERP não promete
  navegação própria sem internet.
- Endereço incompleto (sem rua/cidade) não abre mapa errado: a parada
  avisa "Endereço incompleto — confira com o escritório antes de
  navegar" e o botão fica desligado. Coordenada cadastrada, se um dia
  houver no cadastro, manda no destino.
- Ao voltar do aplicativo de mapas, a rota continua onde estava:
  Cheguei, Conferir e Assinar seguem a um toque.
