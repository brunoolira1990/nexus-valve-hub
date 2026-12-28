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
- **Navegar pela rota**, no topo, abre o Google Maps com **todas** as
  paradas pendentes em sequência: origem no endereço da empresa dona
  da rota, paradas como pontos no caminho na ordem atual e destino
  final de volta à empresa (pedido do Bruno em 27/12/2026: "colocar
  no Maps todas... a partir da saída e a chegada de volta para a
  empresa").
- O Google Maps aceita até 9 pontos no caminho por link. Acima disso
  a tela mostra **Navegar trecho 1/2**, **2/2** etc.: cada trecho
  começa onde o anterior terminou e o último volta para a empresa.
- O link é montado no aparelho a partir da rota guardada (endereço da
  empresa e das paradas), então funciona mesmo sem internet. Quem
  navega é o aplicativo de mapas: o mapa baixado nele é
  responsabilidade dele — o ERP não promete navegação própria sem
  internet.
- Endereço incompleto (sem rua/cidade) não abre mapa errado: a parada
  avisa "Sem endereço completo para ordenar e navegar" e fica fora do
  link da rota inteira, com o nome dela no aviso do topo.
- Se o cadastro da empresa estiver sem endereço completo, a tela avisa
  para completar em Cadastros > Empresas (nada é inventado) e, até lá,
  o mapa vai só entre as paradas. Paradas de empresas diferentes na
  mesma visão: escolher uma empresa para sair e voltar por ela.
- Ao voltar do aplicativo de mapas, a rota continua onde estava:
  Cheguei, Conferir e Assinar seguem a um toque.

## Melhor rota (ordenar pelo endereço)

Pedido do Bruno em 27/12/2026: "colocar a melhor rota pelo endereço a
partir da saída e a chegada de volta para a empresa".

- Botão **Ordenar pela melhor rota** na rota do dia (motorista na rota
  dele; gestor na rota do motorista escolhido). A tela mostra
  **antes/depois** (lista de agora x lista sugerida, com saída e volta
  da empresa) e o km estimado do giro completo. Nada muda até tocar
  em **Usar esta ordem**; **Manter ordem atual** descarta a sugestão e,
  depois de aplicar, há **Voltar à ordem anterior**. As setas de cada
  parada continuam valendo depois — a ordem manual nunca é desfeita
  sozinha.
- Ao adicionar uma parada nova, a tela **oferece** ordenar pela melhor
  rota; não reordena em silêncio por cima da ordem montada.
- Como a ordem é calculada (sem custo, sem chave paga): cada endereço
  é localizado **uma vez** no mapa aberto gratuito
  (OpenStreetMap/Nominatim, no máximo 1 consulta por segundo, só ao
  tocar em ordenar) e a coordenada fica guardada no ERP
  (`CoordenadaEndereco`) e volta na rota salva do aparelho. A ordem é
  vizinho mais próximo saindo da empresa + melhoria 2-opt, fechando o
  giro de volta à empresa — a mesma conta roda no aparelho, então
  **ordenar com coordenadas já guardadas funciona sem internet** e a
  reordenação entra na fila normal de registros. Endereço novo, ainda
  sem coordenada guardada, precisa de internet uma vez; sem internet a
  tela avisa e a parada fica no fim da ordem sugerida.
- Limites honestos da localização gratuita: o mapa aberto nem sempre
  conhece a rua (ex.: rua pequena em Itaquera). Cascata: endereço
  completo -> centro do bairro -> estimativa pela faixa de CEP/cidade.
  Quando isso acontece a tela avisa **"Ordem aproximada"**. A
  coordenada serve só para decidir a ordem; no Google Maps o destino
  continua sendo o endereço escrito completo do cadastro.
- Km mostrado é **estimativa** (linha reta entre os pontos x 1,3 de
  rua, contando a volta) para comparar ordens — a tela diz "cerca de".
- Parada sem endereço completo nunca trava a rota: fica no fim da
  ordem sugerida com o aviso "Sem endereço completo para ordenar".
  Parada já concluída não entra na sugestão nem no mapa.
- Multiempresa e perfis: a saída/volta é a empresa dona das paradas
  (matriz/filial do cadastro dela, sem endereço fixo no código);
  motorista ordena só a própria rota, gestor ordena a do motorista
  escolhido. Nada disso gera título financeiro nem emite NF-e.
