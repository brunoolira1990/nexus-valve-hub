from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.cadastros.models import Cliente, Colaborador
from apps.cadastros.utils import normalizar_cnpj


class Lead(models.Model):
    class Status(models.TextChoices):
        NOVO = 'NOVO', 'Novo'
        QUALIFICANDO = 'QUALIFICANDO', 'Em qualificação'
        CONVERTIDO = 'CONVERTIDO', 'Convertido'
        DESCARTADO = 'DESCARTADO', 'Descartado'

    class Origem(models.TextChoices):
        INDICACAO = 'INDICACAO', 'Indicação'
        SITE = 'SITE', 'Site'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        TELEFONE = 'TELEFONE', 'Telefone'
        EVENTO = 'EVENTO', 'Evento'
        OUTRA = 'OUTRA', 'Outra'

    nome = models.CharField(max_length=255)
    external_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    cnpj = models.CharField(max_length=20, blank=True)
    nome_contato = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=64, blank=True)
    cidade = models.CharField(max_length=128, blank=True)
    uf = models.CharField(max_length=2, blank=True)
    produto_interesse = models.CharField(max_length=255, blank=True)
    pagina_origem = models.CharField(max_length=500, blank=True)
    utm_source = models.CharField(max_length=120, blank=True)
    utm_medium = models.CharField(max_length=120, blank=True)
    utm_campaign = models.CharField(max_length=255, blank=True)
    utm_content = models.CharField(max_length=255, blank=True)
    utm_term = models.CharField(max_length=255, blank=True)
    origem = models.CharField(max_length=20, choices=Origem.choices, default=Origem.OUTRA)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOVO)
    responsavel = models.ForeignKey(
        Colaborador,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='leads_crm',
    )
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='leads_crm',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='leads_crm',
        help_text='Empresa do lead (escopo Multiempresa M1/M8); vazio = legado.',
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-atualizado_em', '-id']
        verbose_name = 'Lead CRM'
        verbose_name_plural = 'Leads CRM'
        indexes = [
            models.Index(fields=['status', '-atualizado_em'], name='crm_lead_status_upd_idx'),
            models.Index(fields=['responsavel', 'status'], name='crm_lead_resp_status_idx'),
            models.Index(fields=['origem', 'status', '-atualizado_em'], name='crm_lead_origin_status_idx'),
            models.Index(fields=['utm_campaign', '-atualizado_em'], name='crm_lead_campaign_updated_idx'),
            models.Index(fields=['-atualizado_em', '-id'], name='crm_lead_updated_id_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['cnpj'],
                condition=Q(cnpj__gt=''),
                name='crm_lead_cnpj_unique_nonblank',
            ),
        ]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        self.cnpj = normalizar_cnpj(self.cnpj or '')
        self.uf = (self.uf or '').strip().upper()
        super().save(*args, **kwargs)


class Oportunidade(models.Model):
    class Status(models.TextChoices):
        ABERTA = 'ABERTA', 'Aberta'
        GANHA = 'GANHA', 'Ganha'
        PERDIDA = 'PERDIDA', 'Perdida'

    class Etapa(models.TextChoices):
        QUALIFICACAO = 'QUALIFICACAO', 'Qualificação'
        ESPECIFICACAO = 'ESPECIFICACAO', 'Especificação técnica'
        PROPOSTA = 'PROPOSTA', 'Proposta'
        NEGOCIACAO = 'NEGOCIACAO', 'Negociação'
        FECHAMENTO = 'FECHAMENTO', 'Fechamento'

    titulo = models.CharField(max_length=255)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ABERTA)
    etapa = models.CharField(max_length=20, choices=Etapa.choices, default=Etapa.QUALIFICACAO)
    lead = models.ForeignKey(
        Lead,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='oportunidades',
    )
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='oportunidades_crm',
    )
    responsavel = models.ForeignKey(
        Colaborador,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='oportunidades_crm',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='oportunidades_crm',
        help_text='Empresa da oportunidade (escopo Multiempresa M1/M8); vazio = legado.',
    )
    origem = models.CharField(
        max_length=20,
        choices=Lead.Origem.choices,
        blank=True,
        default='',
        help_text='Origem do lead (snapshot na conversão, M8); vazio herda do lead.',
    )
    valor_estimado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    probabilidade = models.PositiveSmallIntegerField(default=0)
    previsao_fechamento = models.DateField(null=True, blank=True)
    proxima_acao = models.DateField(null=True, blank=True)
    motivo_perda = models.CharField(max_length=255, blank=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-atualizado_em', '-id']
        verbose_name = 'Oportunidade CRM'
        verbose_name_plural = 'Oportunidades CRM'
        indexes = [
            models.Index(fields=['status', 'etapa', '-atualizado_em'], name='crm_opp_status_stage_idx'),
            models.Index(fields=['responsavel', 'status', 'proxima_acao'], name='crm_opp_resp_action_idx'),
            models.Index(fields=['previsao_fechamento', 'status'], name='crm_opp_forecast_status_idx'),
            models.Index(fields=['-atualizado_em', '-id'], name='crm_opp_updated_id_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(probabilidade__gte=0) & Q(probabilidade__lte=100),
                name='crm_opp_probability_0_100',
            ),
        ]

    @property
    def origem_efetiva(self) -> str:
        if self.origem:
            return self.origem
        if self.lead_id and self.lead:
            return self.lead.origem or ''
        return ''

    def __str__(self):
        return self.titulo


class Atividade(models.Model):
    class Tipo(models.TextChoices):
        LIGACAO = 'LIGACAO', 'Ligação'
        EMAIL = 'EMAIL', 'E-mail'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        REUNIAO = 'REUNIAO', 'Reunião'
        VISITA = 'VISITA', 'Visita'
        TAREFA = 'TAREFA', 'Tarefa'
        NOTA = 'NOTA', 'Nota'
        OUTRA = 'OUTRA', 'Outra'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        CONCLUIDA = 'CONCLUIDA', 'Concluída'
        CANCELADA = 'CANCELADA', 'Cancelada'

    titulo = models.CharField(max_length=255)
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.TAREFA)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDENTE)
    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='atividades',
    )
    oportunidade = models.ForeignKey(
        Oportunidade,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='atividades',
    )
    proposta = models.ForeignKey(
        'comercial.Proposta',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='atividades_crm',
        help_text='Follow-up ligado à proposta comercial (M8).',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='atividades_crm',
        help_text='Empresa da atividade (escopo Multiempresa M1/M8); vazio = legado.',
    )
    responsavel = models.ForeignKey(
        Colaborador,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='atividades_crm',
    )
    descricao = models.TextField(blank=True)
    agendada_para = models.DateTimeField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['agendada_para', '-criado_em', '-id']
        verbose_name = 'Atividade CRM'
        verbose_name_plural = 'Atividades CRM'
        indexes = [
            models.Index(fields=['lead', 'status', 'agendada_para'], name='crm_activity_lead_due_idx'),
            models.Index(fields=['oportunidade', 'status', 'agendada_para'], name='crm_activity_opp_due_idx'),
            models.Index(fields=['responsavel', 'status', 'agendada_para'], name='crm_activity_resp_due_idx'),
            models.Index(fields=['proposta', 'status', 'agendada_para'], name='crm_activity_prop_due_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(lead__isnull=False)
                    | Q(oportunidade__isnull=False)
                    | Q(proposta__isnull=False)
                ),
                name='crm_activity_lead_or_opp_required',
            ),
        ]

    def __str__(self):
        return self.titulo


class HistoricoLead(models.Model):
    class Evento(models.TextChoices):
        CRIADO = 'CRIADO', 'Lead criado'
        STATUS_ALTERADO = 'STATUS_ALTERADO', 'Status alterado'
        RESPONSAVEL_ALTERADO = 'RESPONSAVEL_ALTERADO', 'Responsável alterado'
        ATIVIDADE_CRIADA = 'ATIVIDADE_CRIADA', 'Atividade criada'
        ATIVIDADE_ATUALIZADA = 'ATIVIDADE_ATUALIZADA', 'Atividade atualizada'
        NOTA = 'NOTA', 'Nota adicionada'
        CONVERSAO = 'CONVERSAO', 'Lead convertido'
        OUTRO = 'OUTRO', 'Outro evento'

    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name='historico')
    evento = models.CharField(max_length=24, choices=Evento.choices, default=Evento.OUTRO)
    titulo = models.CharField(max_length=255)
    descricao = models.TextField(blank=True)
    atividade = models.ForeignKey(
        Atividade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_historico',
    )
    realizado_por = models.ForeignKey(
        Colaborador,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historicos_crm',
    )
    dados = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Histórico de Lead'
        verbose_name_plural = 'Históricos de Leads'
        indexes = [
            models.Index(fields=['lead', '-criado_em'], name='crm_lead_history_created_idx'),
            models.Index(fields=['evento', '-criado_em'], name='crm_history_event_created_idx'),
        ]

    def __str__(self):
        return self.titulo


class HistoricoOportunidade(models.Model):
    class Tipo(models.TextChoices):
        CRIADO = 'CRIADO', 'Oportunidade criada'
        ETAPA_ALTERADA = 'ETAPA_ALTERADA', 'Etapa alterada'
        STATUS_ALTERADO = 'STATUS_ALTERADO', 'Status alterado'
        VALOR_ALTERADO = 'VALOR_ALTERADO', 'Valor alterado'
        PROPOSTA_VINCULADA = 'PROPOSTA_VINCULADA', 'Proposta vinculada'
        CONVERSAO = 'CONVERSAO', 'Conversão em pedido'
        PEDIDO_EXCLUIDO = 'PEDIDO_EXCLUIDO', 'Pedido excluído'
        ATIVIDADE = 'ATIVIDADE', 'Atividade'
        NOTA = 'NOTA', 'Nota rápida'
        OUTRO = 'OUTRO', 'Outro evento'

    oportunidade = models.ForeignKey(
        Oportunidade,
        on_delete=models.CASCADE,
        related_name='historicos',
    )
    tipo = models.CharField(
        max_length=24,
        choices=Tipo.choices,
        default=Tipo.OUTRO,
        db_index=True,
    )
    titulo = models.CharField(max_length=255, blank=True)
    descricao = models.TextField(blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historicos_oportunidade_crm',
    )
    chave_idempotencia = models.CharField(
        max_length=120,
        blank=True,
        default='',
        db_index=True,
    )
    dados = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Histórico de Oportunidade'
        verbose_name_plural = 'Históricos de Oportunidades'
        indexes = [
            models.Index(
                fields=['oportunidade', '-criado_em', '-id'],
                name='crm_opp_hist_timeline_idx',
            ),
            models.Index(
                fields=['oportunidade', 'tipo', '-criado_em'],
                name='crm_opp_hist_tipo_idx',
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['oportunidade', 'chave_idempotencia'],
                condition=Q(chave_idempotencia__gt=''),
                name='crm_opp_hist_idempotencia_uniq',
            ),
        ]

    def __str__(self):
        return self.titulo or f'{self.get_tipo_display()} (#{self.oportunidade_id})'


class ItemOportunidade(models.Model):
    oportunidade = models.ForeignKey(
        Oportunidade,
        on_delete=models.CASCADE,
        related_name='itens_escopo',
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_oportunidade_crm',
    )
    descricao_tecnica = models.CharField(max_length=255, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('1.000'))
    valor_unitario_estimado = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    observacao_tecnica = models.TextField(blank=True)
    ordem = models.PositiveIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ordem', 'id']
        verbose_name = 'Item de Escopo da Oportunidade'
        verbose_name_plural = 'Itens de Escopo da Oportunidade'
        indexes = [
            models.Index(
                fields=['oportunidade', 'ordem', 'id'],
                name='crm_opp_item_order_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantidade__gt=0),
                name='crm_opp_item_qty_gt_zero',
            ),
            models.CheckConstraint(
                condition=Q(valor_unitario_estimado__gte=0),
                name='crm_opp_item_unit_val_gte_zero',
            ),
        ]

    @property
    def valor_total_estimado(self) -> Decimal:
        qtd = self.quantidade or Decimal('0')
        unit = self.valor_unitario_estimado or Decimal('0')
        return (qtd * unit).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def __str__(self):
        if self.descricao_tecnica:
            return self.descricao_tecnica
        if self.produto_id and self.produto:
            return self.produto.descricao
        return f'Item #{self.pk or "novo"} (Opp #{self.oportunidade_id})'


class StakeholderOportunidade(models.Model):
    class Papel(models.TextChoices):
        DECISOR = 'DECISOR', 'Decisor'
        COMPRADOR = 'COMPRADOR', 'Comprador'
        ENGENHARIA_TECNICO = 'ENGENHARIA_TECNICO', 'Engenharia / Técnico'
        FINANCEIRO = 'FINANCEIRO', 'Financeiro'
        INFLUENCIADOR = 'INFLUENCIADOR', 'Influenciador'
        OUTRO = 'OUTRO', 'Outro'

    oportunidade = models.ForeignKey(
        Oportunidade,
        on_delete=models.CASCADE,
        related_name='stakeholders',
    )
    nome = models.CharField(max_length=160)
    cargo = models.CharField(max_length=120, blank=True)
    papel = models.CharField(
        max_length=24,
        choices=Papel.choices,
        default=Papel.COMPRADOR,
    )
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=64, blank=True)
    principal = models.BooleanField(default=False)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-principal', 'nome', 'id']
        verbose_name = 'Stakeholder da Oportunidade'
        verbose_name_plural = 'Stakeholders da Oportunidade'
        indexes = [
            models.Index(
                fields=['oportunidade', '-principal', 'nome'],
                name='crm_opp_stakeholder_idx',
            ),
        ]

    def __str__(self):
        return f'{self.nome} ({self.get_papel_display()})'


class ConversaoCrmComercial(models.Model):
    """Registro de conversão da ponte CRM↔Comercial (Onda 2, Módulo 8).

    Quem converteu, quando e de qual origem — para cada salto da cadeia
    lead → oportunidade → proposta → pedido. Idempotente por destino:
    uma proposta gera no máximo um registro de conversão da oportunidade
    e um pedido, um registro de conversão da proposta.
    """

    class Tipo(models.TextChoices):
        LEAD_OPORTUNIDADE = 'LEAD_OPORTUNIDADE', 'Lead → Oportunidade'
        OPORTUNIDADE_PROPOSTA = 'OPORTUNIDADE_PROPOSTA', 'Oportunidade → Proposta'
        PROPOSTA_PEDIDO = 'PROPOSTA_PEDIDO', 'Proposta → Pedido de venda'

    tipo = models.CharField(max_length=24, choices=Tipo.choices, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conversoes_crm_comercial',
    )
    lead = models.ForeignKey(
        Lead, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='conversoes_ponte',
    )
    oportunidade = models.ForeignKey(
        Oportunidade, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='conversoes_ponte',
    )
    proposta = models.ForeignKey(
        'comercial.Proposta', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='conversoes_ponte',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='conversoes_ponte',
    )
    origem_lead = models.CharField(
        max_length=20, choices=Lead.Origem.choices, blank=True, default='',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conversoes_crm_comercial',
    )
    valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    dados = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Conversão CRM↔Comercial'
        verbose_name_plural = 'Conversões CRM↔Comercial'
        indexes = [
            models.Index(fields=['tipo', '-criado_em'], name='crm_conv_tipo_created_idx'),
            models.Index(fields=['oportunidade', '-criado_em'], name='crm_conv_opp_created_idx'),
            models.Index(fields=['lead', '-criado_em'], name='crm_conv_lead_created_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['proposta'],
                condition=Q(tipo='OPORTUNIDADE_PROPOSTA', proposta__isnull=False),
                name='crm_conv_opp_proposta_unica',
            ),
            models.UniqueConstraint(
                fields=['pedido_venda'],
                condition=Q(tipo='PROPOSTA_PEDIDO', pedido_venda__isnull=False),
                name='crm_conv_proposta_pedido_unico',
            ),
            models.UniqueConstraint(
                fields=['oportunidade'],
                condition=Q(tipo='LEAD_OPORTUNIDADE', oportunidade__isnull=False),
                name='crm_conv_lead_opp_unica',
            ),
        ]

    def __str__(self):
        return f'{self.get_tipo_display()} (#{self.pk})'
