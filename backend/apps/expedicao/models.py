"""Expedição / Logística — controle operacional manual (Fase 1A). Sem estoque/financeiro/fiscal."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class TipoOperacaoExpedicao(models.TextChoices):
    ESTOQUE_PROPRIO = 'ESTOQUE_PROPRIO', 'Estoque próprio'
    RETIRADA_FORNECEDOR = 'RETIRADA_FORNECEDOR', 'Retirada fornecedor'
    ENTREGA_DIRETA_FORNECEDOR_CLIENTE = (
        'ENTREGA_DIRETA_FORNECEDOR_CLIENTE',
        'Entrega direta fornecedor → cliente',
    )
    RETIRADA_FORNECEDOR_TRANSPORTADORA = (
        'RETIRADA_FORNECEDOR_TRANSPORTADORA',
        'Retirada fornecedor → transportadora',
    )
    MISTO = 'MISTO', 'Misto'
    OUTROS = 'OUTROS', 'Outros'


class StatusExpedicao(models.TextChoices):
    RASCUNHO = 'RASCUNHO', 'Rascunho'
    AGUARDANDO_SEPARACAO = 'AGUARDANDO_SEPARACAO', 'Aguardando separação'
    AGUARDANDO_RETIRADA_FORNECEDOR = 'AGUARDANDO_RETIRADA_FORNECEDOR', 'Aguardando retirada fornecedor'
    MOTORISTA_ENVIADO = 'MOTORISTA_ENVIADO', 'Motorista enviado'
    CHEGOU_LOCAL = 'CHEGOU_LOCAL', 'Chegou ao local'
    RETIRADO_FORNECEDOR = 'RETIRADO_FORNECEDOR', 'Retirado fornecedor'
    EM_TRANSITO = 'EM_TRANSITO', 'Em trânsito'
    ENTREGUE_TRANSPORTADORA = 'ENTREGUE_TRANSPORTADORA', 'Entregue transportadora'
    ENTREGUE_CLIENTE = 'ENTREGUE_CLIENTE', 'Entregue cliente'
    OCORRENCIA = 'OCORRENCIA', 'Ocorrência'
    CANCELADO = 'CANCELADO', 'Cancelado'


class DestinoExpedicao(models.TextChoices):
    CLIENTE = 'CLIENTE', 'Cliente'
    TRANSPORTADORA = 'TRANSPORTADORA', 'Transportadora'
    FORNECEDOR = 'FORNECEDOR', 'Fornecedor (coleta)'


class Expedicao(models.Model):
    """Registro operacional de expedição — referências manuais, sem efeitos colaterais."""

    codigo = models.CharField(max_length=32, unique=True, db_index=True)
    # Multiempresa: empresa dona da expedição (herdada da origem na criação
    # via service; vazio = Nexus, default abaixo).
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='expedicoes',
        default=empresa_padrao_pk,
    )
    tipo_operacao = models.CharField(max_length=48, choices=TipoOperacaoExpedicao.choices)
    status = models.CharField(
        max_length=40,
        choices=StatusExpedicao.choices,
        default=StatusExpedicao.RASCUNHO,
        db_index=True,
    )

    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    transportadora = models.ForeignKey(
        'cadastros.Transportadora',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )

    motorista_nome = models.CharField(max_length=120, blank=True)
    motorista_documento = models.CharField(max_length=32, blank=True)
    telefone_motorista = models.CharField(max_length=32, blank=True)
    placa_veiculo = models.CharField(max_length=16, blank=True)
    # App do motorista (Onda 2): usuário que executa a rota; vê só a dele.
    motorista_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes_motorista',
    )
    destino_tipo = models.CharField(
        max_length=16,
        choices=DestinoExpedicao.choices,
        blank=True,
        help_text='Onde a entrega/coleta acontece; vazio = inferir dos vínculos.',
    )
    rota_data = models.DateField(null=True, blank=True, db_index=True)
    rota_ordem = models.PositiveIntegerField(default=0)
    saiu_em = models.DateTimeField(null=True, blank=True)
    chegou_em = models.DateTimeField(null=True, blank=True)
    ultima_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    ultima_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)

    volumes = models.PositiveIntegerField(default=0)
    peso_bruto = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    peso_liquido = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)

    data_prevista_retirada = models.DateField(null=True, blank=True)
    data_prevista_entrega = models.DateField(null=True, blank=True)
    data_hora_retirada_real = models.DateTimeField(null=True, blank=True)
    data_hora_entrega_real = models.DateTimeField(null=True, blank=True)

    observacoes = models.TextField(blank=True)
    ocorrencia_descricao = models.TextField(blank=True)

    recebedor_nome = models.CharField(max_length=120, blank=True)
    recebedor_documento = models.CharField(max_length=32, blank=True)
    canhoto_observacao = models.CharField(max_length=255, blank=True)
    canhoto_registrado_em = models.DateTimeField(null=True, blank=True)
    canhoto_registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes_canhoto_registrado',
    )
    canhoto_arquivo = models.FileField(
        upload_to='expedicao/canhotos/%Y/%m/',
        null=True,
        blank=True,
    )

    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    faturamento = models.ForeignKey(
        'comercial.FaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    nfe_saida = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    alocacao_atendimento = models.ForeignKey(
        'fiscal.AlocacaoAtendimento',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    nfe_entrada = models.ForeignKey(
        'fiscal.NFeEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )
    cte_entrada = models.ForeignKey(
        'fiscal.CTeEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes',
    )

    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes_criadas',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expedicoes_atualizadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Expedição'
        verbose_name_plural = 'Expedições'
        indexes = [
            models.Index(fields=['status', '-criado_em']),
            models.Index(fields=['tipo_operacao', '-criado_em']),
            models.Index(fields=['data_prevista_entrega']),
            models.Index(fields=['data_prevista_retirada']),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.codigo or f'Expedição #{self.pk}'


class TipoEventoExpedicao(models.TextChoices):
    CRIADA = 'CRIADA', 'Expedição criada'
    ATUALIZADA = 'ATUALIZADA', 'Dados atualizados'
    STATUS_ALTERADO = 'STATUS_ALTERADO', 'Status alterado'
    OCORRENCIA = 'OCORRENCIA', 'Ocorrência registrada'
    CANCELADA = 'CANCELADA', 'Expedição cancelada'
    ITENS_CARREGADOS = 'ITENS_CARREGADOS', 'Itens carregados da origem'
    ITEM_CONFERIDO = 'ITEM_CONFERIDO', 'Conferência de item atualizada'
    CANHOTO_REGISTRADO = 'CANHOTO_REGISTRADO', 'Canhoto / comprovante registrado'
    MOTORISTA_SAIU = 'MOTORISTA_SAIU', 'Motorista saiu'
    MOTORISTA_CHEGOU = 'MOTORISTA_CHEGOU', 'Motorista chegou ao local'
    COLETA_REALIZADA = 'COLETA_REALIZADA', 'Coleta realizada'
    ENTREGA_ASSINADA = 'ENTREGA_ASSINADA', 'Entrega assinada na tela'
    AVISO_CLIENTE = 'AVISO_CLIENTE', 'Cliente avisado'
    CONFERENCIA_SEPARACAO = 'CONFERENCIA_SEPARACAO', 'Conferência do conferente'
    CONFERENCIA_MOTORISTA = 'CONFERENCIA_MOTORISTA', 'Conferência do motorista'
    REGISTRO_OFFLINE = 'REGISTRO_OFFLINE', 'Registro feito sem internet'


class ExpedicaoEvento(models.Model):
    """Trilha operacional append-only de eventos da Expedição (Fase 1B.1)."""

    expedicao = models.ForeignKey(
        Expedicao,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    tipo = models.CharField(
        max_length=24,
        choices=TipoEventoExpedicao.choices,
        db_index=True,
    )
    status_anterior = models.CharField(max_length=40, blank=True)
    status_novo = models.CharField(max_length=40, blank=True)
    descricao = models.TextField(blank=True)
    dados = models.JSONField(default=dict, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_expedicao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Evento de Expedição'
        verbose_name_plural = 'Eventos de Expedição'
        indexes = [
            models.Index(
                fields=['expedicao', '-criado_em', '-id'],
                name='exp_evento_timeline_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.get_tipo_display()} (Expedição #{self.expedicao_id})'


class ItemExpedicao(models.Model):
    """Checklist operacional de itens e conferência de separação da Expedição (Fase 1B.3).

    Apenas referencial/operacional: não altera saldos, reservas, kardex de estoque,
    títulos financeiros nem documentos fiscais.
    """

    expedicao = models.ForeignKey(
        Expedicao,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao',
    )
    item_nf_saida = models.ForeignKey(
        'fiscal.ItemNFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao',
    )
    item_pedido_venda = models.ForeignKey(
        'comercial.ItemPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao',
    )
    item_pedido_compra = models.ForeignKey(
        'comercial.ItemPedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao',
    )
    alocacao_atendimento = models.ForeignKey(
        'fiscal.AlocacaoAtendimento',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao',
    )

    codigo_produto = models.CharField(max_length=128, blank=True)
    descricao = models.CharField(max_length=512)
    unidade = models.CharField(max_length=16, blank=True, default='UN')
    lote_corrida = models.CharField(max_length=120, blank=True)
    pedido_cliente_numero = models.CharField(max_length=64, blank=True)
    pedido_cliente_item = models.CharField(max_length=64, blank=True)

    quantidade_prevista = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    quantidade_separada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    conferido = models.BooleanField(default=False, db_index=True)
    conferido_em = models.DateTimeField(null=True, blank=True)
    conferido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao_conferidos',
    )
    # Divergência apontada pelo conferente (separado != previsto).
    divergencia_separacao_motivo = models.CharField(max_length=255, blank=True)
    # Segunda conferência: o motorista confere a carga ao sair e, na
    # coleta, o que retira no fornecedor (Bruno, 26/12/2026).
    quantidade_motorista = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    motorista_conferido = models.BooleanField(default=False, db_index=True)
    motorista_conferido_em = models.DateTimeField(null=True, blank=True)
    motorista_conferido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_expedicao_conferidos_motorista',
    )
    divergencia_motorista_motivo = models.CharField(max_length=255, blank=True)
    observacao = models.CharField(max_length=255, blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Item de Expedição'
        verbose_name_plural = 'Itens de Expedição'
        indexes = [
            models.Index(fields=['expedicao', 'conferido'], name='exp_item_conf_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantidade_prevista__gte=Decimal('0')),
                name='item_exp_qtd_prevista_nao_neg',
            ),
            models.CheckConstraint(
                condition=Q(quantidade_separada__gte=Decimal('0')),
                name='item_exp_qtd_separada_nao_neg',
            ),
            models.CheckConstraint(
                condition=Q(quantidade_motorista__gte=Decimal('0')),
                name='item_exp_qtd_motorista_nao_neg',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.descricao[:60]} (Expedição #{self.expedicao_id})'


class MetodoCanhoto(models.TextChoices):
    TELA = 'TELA', 'Assinatura na tela'
    UPLOAD = 'UPLOAD', 'Upload de arquivo'
    MANUAL = 'MANUAL', 'Registro manual'


class StatusCanhoto(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente'
    RECEBIDO = 'RECEBIDO', 'Recebido'
    DIVERGENCIA = 'DIVERGENCIA', 'Divergência'


class CanhotoEntrega(models.Model):
    """Canhoto digital / comprovante de entrega (Onda 2, Módulo 5).

    Registro próprio e histórico: cada entrega pode ter vários canhotos
    (pendente, recebido, divergência) sem sobrescrever o anterior.
    Vínculos referenciais com expedição, pedido, faturamento, NF-e e
    cliente — sem efeitos em estoque/financeiro/fiscal. O registro
    rápido na expedição (campos ``canhoto_*`` da ``Expedicao``) continua
    existindo e também gera um ``CanhotoEntrega``.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega',
    )
    expedicao = models.ForeignKey(
        Expedicao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega',
    )
    faturamento = models.ForeignKey(
        'comercial.FaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega',
    )
    nfe_saida = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega',
    )

    status = models.CharField(
        max_length=16,
        choices=StatusCanhoto.choices,
        default=StatusCanhoto.PENDENTE,
        db_index=True,
    )
    recebedor_nome = models.CharField(max_length=120, blank=True)
    recebedor_documento = models.CharField(max_length=32, blank=True)
    data_hora_entrega = models.DateTimeField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    arquivo = models.FileField(
        upload_to='expedicao/canhotos/%Y/%m/',
        null=True,
        blank=True,
    )
    # Canhoto assinado na tela do entregador (Onda 2): assinatura PNG,
    # foto opcional da entrega e localização de quem recebeu.
    metodo = models.CharField(
        max_length=8, choices=MetodoCanhoto.choices, default=MetodoCanhoto.MANUAL, db_index=True,
    )
    local_tipo = models.CharField(
        max_length=16, choices=DestinoExpedicao.choices, blank=True,
    )
    assinatura = models.FileField(
        upload_to='expedicao/canhotos/assinaturas/%Y/%m/', null=True, blank=True,
    )
    foto = models.FileField(
        upload_to='expedicao/canhotos/fotos/%Y/%m/', null=True, blank=True,
    )
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='canhotos_entrega_registrados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Canhoto de entrega'
        verbose_name_plural = 'Canhotos de entrega'
        indexes = [
            models.Index(fields=['status', '-criado_em']),
            models.Index(fields=['nfe_saida', '-criado_em']),
            models.Index(fields=['pedido_venda', '-criado_em']),
        ]

    def __str__(self) -> str:
        return f'Canhoto #{self.pk} ({self.get_status_display()})'


class AvisoClienteExpedicao(models.Model):
    """Registro de aviso ao cliente na expedição (item 5, 25/12/2026).

    Só registra que o cliente foi avisado (saída/entrega/ocorrência),
    por qual canal e com qual mensagem. Nenhuma mensagem real é
    enviada pelo sistema nesta etapa.
    """

    class Tipo(models.TextChoices):
        SAIDA = 'SAIDA', 'Aviso de saída'
        ENTREGA = 'ENTREGA', 'Aviso de entrega'
        OCORRENCIA = 'OCORRENCIA', 'Aviso de ocorrência'
        OUTRO = 'OUTRO', 'Outro aviso'

    class Canal(models.TextChoices):
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        EMAIL = 'EMAIL', 'E-mail'
        TELEFONE = 'TELEFONE', 'Telefone'
        PESSOAL = 'PESSOAL', 'Pessoalmente'
        OUTRO = 'OUTRO', 'Outro canal'

    expedicao = models.ForeignKey(
        Expedicao, on_delete=models.CASCADE, related_name='avisos_cliente'
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='avisos_expedicao',
    )
    tipo = models.CharField(max_length=16, choices=Tipo.choices, default=Tipo.SAIDA, db_index=True)
    canal = models.CharField(max_length=16, choices=Canal.choices, default=Canal.WHATSAPP)
    destinatario = models.CharField(
        max_length=160, blank=True,
        help_text='Nome, telefone ou e-mail de quem foi avisado.',
    )
    mensagem = models.TextField(blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='avisos_cliente_expedicao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Aviso ao cliente (expedição)'
        verbose_name_plural = 'Avisos ao cliente (expedição)'

    def __str__(self) -> str:
        return f'{self.get_tipo_display()} — {self.expedicao.codigo}'


class RegistroMotoristaAparelho(models.Model):
    """Registro da rota feito no aparelho do motorista (27/12/2026).

    Cada ação da rota (Saí, Cheguei, ocorrência, conferência, assinatura,
    adicionar parada, reordenar) nasce no aparelho com uma chave única.
    Se o envio repetir (internet voltou no meio, botão de novo), o
    servidor reconhece a chave e não duplica canhoto nem conferência.
    ``ocorrido_em`` é o horário real do aparelho; ``recebido_em`` é
    quando chegou ao escritório. Conflito = a parada já tinha sido
    concluída/alterada no escritório: o registro fica guardado para o
    gestor conferir, sem sobrescrever o que já estava lá.
    """

    class Resultado(models.TextChoices):
        APLICADO = 'APLICADO', 'Aplicado'
        CONFLITO = 'CONFLITO', 'Guardado para conferir'

    chave = models.CharField(max_length=64, unique=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='registros_rota_aparelho',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='registros_rota_aparelho',
    )
    expedicao = models.ForeignKey(
        Expedicao, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='registros_aparelho',
    )
    tipo = models.CharField(max_length=32, db_index=True)
    ocorrido_em = models.DateTimeField()
    recebido_em = models.DateTimeField(auto_now_add=True, db_index=True)
    resultado = models.CharField(
        max_length=16, choices=Resultado.choices, default=Resultado.APLICADO,
        db_index=True,
    )
    mensagem = models.TextField(blank=True)
    dados = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-recebido_em', '-id']
        verbose_name = 'Registro da rota feito no aparelho'
        verbose_name_plural = 'Registros da rota feitos no aparelho'

    def __str__(self) -> str:
        return f'{self.tipo} ({self.get_resultado_display()})'


class FormaPagamentoRota(models.TextChoices):
    DINHEIRO = 'DINHEIRO', 'Dinheiro'
    CARTAO = 'CARTAO', 'Cartão'
    PIX = 'PIX', 'Pix'
    TAG = 'TAG', 'Tag'
    SEM_PARAR = 'SEM_PARAR', 'Sem Parar'
    OUTRO = 'OUTRO', 'Outro'


class _RegistroRotaDia(models.Model):
    """Base de pedágio/abastecimento/quilometragem do motorista.

    Não há cadastro de veículo no ERP hoje (só a placa na expedição),
    então a placa é texto simples no registro, preenchida a partir da
    parada quando houver — sem cadastro gigante. ``chave_registro`` é
    a chave única nascida no aparelho: reenvio não duplica.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='%(class)s_registros',
    )
    motorista = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='%(class)s_registros',
    )
    expedicao = models.ForeignKey(
        Expedicao, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='%(class)s_registros',
    )
    rota_data = models.DateField(db_index=True)
    placa = models.CharField(max_length=16, blank=True, db_index=True)
    ocorrido_em = models.DateTimeField(db_index=True)
    chave_registro = models.CharField(
        max_length=64, unique=True, null=True, blank=True, db_index=True,
    )
    feito_sem_internet = models.BooleanField(default=False)
    observacao = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ['-ocorrido_em', '-id']


class PedagioRota(_RegistroRotaDia):
    valor = models.DecimalField(max_digits=12, decimal_places=2)
    praca_local = models.CharField(max_length=160, blank=True)
    forma_pagamento = models.CharField(
        max_length=16, choices=FormaPagamentoRota.choices,
        default=FormaPagamentoRota.TAG,
    )
    comprovante = models.FileField(
        upload_to='expedicao/pedagios/%Y/%m/', null=True, blank=True,
    )

    class Meta(_RegistroRotaDia.Meta):
        verbose_name = 'Pedágio da rota'
        verbose_name_plural = 'Pedágios da rota'

    def __str__(self) -> str:
        return f'Pedágio R$ {self.valor} ({self.rota_data})'


class TipoCombustivel(models.TextChoices):
    DIESEL = 'DIESEL', 'Diesel'
    GASOLINA = 'GASOLINA', 'Gasolina'
    ETANOL = 'ETANOL', 'Etanol'
    ARLA = 'ARLA', 'Arla'
    OUTRO = 'OUTRO', 'Outro'


class AbastecimentoRota(_RegistroRotaDia):
    valor_total = models.DecimalField(max_digits=12, decimal_places=2)
    litros = models.DecimalField(max_digits=12, decimal_places=3)
    preco_litro = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True,
    )
    tipo_combustivel = models.CharField(
        max_length=16, choices=TipoCombustivel.choices,
        default=TipoCombustivel.DIESEL,
    )
    posto = models.CharField(max_length=160, blank=True)
    odometro_km = models.DecimalField(
        max_digits=12, decimal_places=1, null=True, blank=True,
    )
    forma_pagamento = models.CharField(
        max_length=16, choices=FormaPagamentoRota.choices,
        default=FormaPagamentoRota.CARTAO,
    )
    comprovante = models.FileField(
        upload_to='expedicao/abastecimentos/%Y/%m/', null=True, blank=True,
    )

    class Meta(_RegistroRotaDia.Meta):
        verbose_name = 'Abastecimento da rota'
        verbose_name_plural = 'Abastecimentos da rota'

    def __str__(self) -> str:
        return f'Abastecimento R$ {self.valor_total} ({self.rota_data})'


class QuilometragemRota(_RegistroRotaDia):
    class Momento(models.TextChoices):
        INICIO = 'INICIO', 'Ao sair'
        FIM = 'FIM', 'Ao voltar'

    momento = models.CharField(max_length=8, choices=Momento.choices, db_index=True)
    km = models.DecimalField(max_digits=12, decimal_places=1)
    # Km final menor que o inicial só entra com confirmação explícita do
    # motorista na tela — nunca em silêncio.
    confirmado_diferente = models.BooleanField(default=False)

    class Meta(_RegistroRotaDia.Meta):
        verbose_name = 'Quilometragem da rota'
        verbose_name_plural = 'Quilometragens da rota'

    def __str__(self) -> str:
        return f'{self.get_momento_display()}: {self.km} km ({self.rota_data})'


class CoordenadaEndereco(models.Model):
    """Coordenada guardada de um endereço (melhor rota, 27/12/2026).

    O endereço é localizado uma única vez (serviço gratuito do mapa
    aberto) e fica guardado aqui: nas próximas rotas a ordenação usa a
    coordenada guardada, inclusive sem internet no aparelho. ``fonte``
    diz o quanto confiar: endereço exato, centro do bairro ou estimativa
    pela faixa de CEP/cidade quando o mapa não conhece a rua. Linha sem
    coordenada = tentou e não achou (não pergunta de novo toda hora).
    """

    class Fonte(models.TextChoices):
        ENDERECO = 'endereco', 'Endereço localizado no mapa'
        BAIRRO = 'bairro', 'Centro do bairro'
        ESTIMATIVA = 'estimativa', 'Estimativa pela faixa de CEP/cidade'

    chave = models.CharField(max_length=64, unique=True, db_index=True)
    endereco = models.CharField(max_length=512)
    latitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True,
    )
    longitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True,
    )
    fonte = models.CharField(
        max_length=16, choices=Fonte.choices, blank=True,
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['endereco']
        verbose_name = 'Coordenada de endereço'
        verbose_name_plural = 'Coordenadas de endereços'

    def __str__(self) -> str:
        return self.endereco
