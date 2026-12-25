from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


def _default_dias_parcelas():
    return []


def _default_datas():
    return []


class Vendedor(models.Model):
    """Representante comercial; pode estar vinculado a um usuário do sistema.

    Onda 2, Módulo 4: ``tipo=EXTERNO`` marca o vendedor externo — com
    usuário vinculado, ele enxerga só as próprias propostas/pedidos,
    a própria carteira e as próprias comissões (ver
    ``apps/comercial/vendedor_externo.py``).
    """

    class Tipo(models.TextChoices):
        INTERNO = 'INTERNO', 'Interno'
        EXTERNO = 'EXTERNO', 'Externo'

    nome = models.CharField(max_length=255)
    tipo = models.CharField(
        max_length=16, choices=Tipo.choices, default=Tipo.INTERNO, db_index=True,
    )
    comissao_percentual = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0'),
        help_text='Percentual de comissão sobre o valor faturado (sem frete).',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vendedores',
        help_text='Empresa do vendedor (escopo M1); vazio = legado/sem recorte.',
    )
    codigo = models.CharField(max_length=32, blank=True, db_index=True)
    ativo = models.BooleanField(default=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vendedor_comercial',
    )
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=32, blank=True)
    observacoes = models.TextField(blank=True)
    colaborador = models.ForeignKey(
        'cadastros.Colaborador',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vendedores',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Vendedor'
        verbose_name_plural = 'Vendedores'

    def __str__(self):
        return self.nome or self.codigo or str(self.pk)


class CarteiraCliente(models.Model):
    """Cliente na carteira de um vendedor (Onda 2, Módulo 4)."""

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.CASCADE, related_name='carteira',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.CASCADE,
        related_name='carteira_vendedores',
    )
    ativo = models.BooleanField(default=True)
    desde = models.DateField(auto_now_add=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['cliente__razao_social']
        verbose_name = 'Cliente da carteira'
        verbose_name_plural = 'Carteiras de clientes'
        constraints = [
            models.UniqueConstraint(
                fields=['vendedor', 'cliente'], name='carteira_vendedor_cliente_unico',
            ),
        ]

    def __str__(self):
        return f'{self.vendedor} — {self.cliente}'


class Proposta(models.Model):
    class HomologacaoFiscalStatus(models.TextChoices):
        NAO_INICIADA = 'NAO_INICIADA', 'Não iniciada'
        EM_ANALISE = 'EM_ANALISE', 'Em análise'
        APROVADA = 'APROVADA', 'Aprovada'
        REPROVADA = 'REPROVADA', 'Reprovada'
        VOLTOU_LEGADO = 'VOLTOU_LEGADO', 'Voltou ao legado'

    # Multiempresa: numero unico POR EMPRESA (sequencia diaria por empresa);
    # a mesma numeracao pode existir em empresas diferentes.
    numero = models.CharField(max_length=32, db_index=True)
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        related_name='propostas',
        null=True,
        blank=True,
    )
    oportunidade = models.ForeignKey(
        'crm.Oportunidade',
        on_delete=models.SET_NULL,
        related_name='propostas',
        null=True,
        blank=True,
        help_text='Oportunidade de CRM vinculada a esta proposta comercial.',
    )
    cliente_avulso_nome = models.CharField(max_length=255, blank=True)
    empresa_emitente = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='propostas_emitidas',
        default=empresa_padrao_pk,
    )
    uf_origem = models.CharField(
        max_length=2,
        blank=True,
        help_text='Denormalizado a partir da UF da empresa emitente (uso em regra fiscal).',
    )
    uf_destino_avulso = models.CharField(
        max_length=2,
        blank=True,
        help_text='UF destino quando o cliente é avulso (sem cadastro com UF).',
    )
    operacao_fiscal = models.CharField(
        max_length=16,
        default='Saída',
        help_text='Fluxo comercial: sempre saída; preenchido automaticamente.',
    )
    usar_cenario_fiscal_saida = models.BooleanField(
        default=False,
        help_text='Quando ativo, tributos de saída usam o cenário fiscal novo (com fallback legado).',
    )
    cenario_fiscal_saida = models.ForeignKey(
        'regras_fiscais.CenarioFiscalSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='propostas',
        help_text='Cenário de saída desta proposta; vazio usa o cenário padrão ativo.',
    )
    data = models.DateField()
    validade = models.DateField()
    vendedor = models.CharField(max_length=255, blank=True)
    vendedor_ref = models.ForeignKey(
        'comercial.Vendedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='propostas',
    )
    status = models.CharField(max_length=64, blank=True)
    condicao_pagamento_texto = models.CharField(max_length=120, blank=True)
    dias_parcelas = ArrayField(models.IntegerField(), default=_default_dias_parcelas, blank=True)
    quantidade_parcelas = models.PositiveSmallIntegerField(default=0)
    vencimentos_previstos = ArrayField(models.DateField(), default=_default_datas, blank=True)
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_frete = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
        help_text='Valor de frete cobrado do cliente no cabeçalho da proposta.',
    )
    prazo_entrega_texto = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Prazo previsto de entrega (texto livre, ex.: 30 dias após aprovação).',
    )
    validade_dias = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text='Validade comercial em dias (a partir da data da proposta).',
    )
    frete_texto = models.CharField(
        max_length=255,
        blank=True,
        help_text='Frete / condição de frete comercial (texto livre; não altera NF-e).',
    )
    mensagem_comercial = models.TextField(
        blank=True,
        help_text='Mensagem comercial exibida ao cliente (PDF e proposta).',
    )
    observacoes_proposta = models.TextField(
        blank=True,
        help_text='Observações gerais da proposta comercial.',
    )
    referencia_cliente = models.CharField(
        max_length=128,
        blank=True,
        help_text='Nº da requisição ou cotação do cliente.',
    )
    homologacao_fiscal_status = models.CharField(
        max_length=32,
        choices=HomologacaoFiscalStatus.choices,
        default=HomologacaoFiscalStatus.NAO_INICIADA,
        help_text='Fluxo assistido de homologação do cenário fiscal de saída nesta proposta.',
    )
    homologacao_fiscal_em = models.DateTimeField(null=True, blank=True)
    homologacao_fiscal_observacao = models.TextField(blank=True)
    homologacao_fiscal_resumo = models.JSONField(null=True, blank=True)
    recuperada_em = models.DateTimeField(null=True, blank=True)
    recuperada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='propostas_recuperadas',
    )
    motivo_recuperacao = models.TextField(blank=True)
    status_anterior_recuperacao = models.CharField(max_length=64, blank=True)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_emitente_id:
            self.empresa_emitente_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-data', 'numero']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valor_frete__gte=Decimal('0')),
                name='prop_valor_frete_nao_negativo',
            ),
            models.UniqueConstraint(
                fields=['empresa_emitente', 'numero'],
                name='comercial_proposta_empresa_numero_uniq',
            ),
        ]


class ItemProposta(models.Model):
    class StatusComercial(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        CONVERTIDO_EM_PEDIDO = 'CONVERTIDO_EM_PEDIDO', 'Convertido em pedido'
        CANCELADO = 'CANCELADO', 'Cancelado'
        PERDIDO = 'PERDIDO', 'Perdido'
        MANTIDO_PARA_DEPOIS = 'MANTIDO_PARA_DEPOIS', 'Mantido para depois'

    proposta = models.ForeignKey(Proposta, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT, null=True, blank=True)
    descricao_avulsa = models.CharField(max_length=255, blank=True)
    ncm_avulso = models.CharField(
        max_length=16,
        blank=True,
        help_text='NCM informado manualmente quando o item não possui produto cadastrado (regra fiscal).',
    )
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    valor_unitario = models.DecimalField(max_digits=14, decimal_places=2)
    unidade_negociada = models.CharField(max_length=16, blank=True)
    quantidade_negociada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    unidade_estoque_calculada = models.CharField(max_length=16, blank=True)
    quantidade_estoque_calculada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    peso_total_kg = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    metros_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    barras_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    preco_por_unidade_negociada = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_kg = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_metro = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    fator_conversao = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal('0'))
    desconto = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    custo_utilizado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    despesas = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    ipi_entrada_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    ipi_custo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    st_custo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    outros_impostos_custo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    custo_final = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    icms_saida_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    pis_saida_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    cofins_saida_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    ipi_saida_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    regra_fiscal_id = models.PositiveIntegerField(null=True, blank=True)
    irpj_estimado_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    csll_estimada_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    comissao_percentual = models.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0'))
    frete_saida = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    outras_despesas_saida = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    modo_preco = models.CharField(max_length=16, default='sugerido')
    preco_sugerido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    preco_final = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    margem_resultante = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0'))
    lucro_resultante = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    snapshot_produto = models.JSONField(default=dict, blank=True)
    status_comercial = models.CharField(
        max_length=32,
        choices=StatusComercial.choices,
        default=StatusComercial.PENDENTE,
        db_index=True,
    )
    pedido_venda_gerado = models.ForeignKey(
        'PedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_proposta_convertidos',
    )
    item_pedido_venda_gerado = models.ForeignKey(
        'ItemPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='item_proposta_origem',
    )
    convertido_em = models.DateTimeField(null=True, blank=True)
    convertido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_proposta_convertidos',
    )
    cancelado_em = models.DateTimeField(null=True, blank=True)
    cancelado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_proposta_cancelados',
    )
    motivo_cancelamento_item = models.TextField(blank=True)


class HomologacaoFiscalPropostaEvento(models.Model):
    """Fase Saída 3.10 — trilha de auditoria da homologação fiscal por proposta."""

    class TipoEvento(models.TextChoices):
        INICIADA = 'INICIADA', 'Homologação iniciada'
        RECALCULADA = 'RECALCULADA', 'Homologação recalculada'
        APROVADA = 'APROVADA', 'Homologação aprovada'
        REPROVADA = 'REPROVADA', 'Homologação reprovada'
        VOLTOU_LEGADO = 'VOLTOU_LEGADO', 'Voltou para regra legada'
        ALTEROU_CENARIO = 'ALTEROU_CENARIO', 'Cenário fiscal alterado'

    proposta = models.ForeignKey(
        Proposta,
        on_delete=models.CASCADE,
        related_name='homologacao_fiscal_eventos',
    )
    tipo_evento = models.CharField(max_length=32, choices=TipoEvento.choices)
    status_resultante = models.CharField(max_length=32)
    usar_cenario_fiscal_saida = models.BooleanField(default=False)
    cenario_fiscal_saida = models.ForeignKey(
        'regras_fiscais.CenarioFiscalSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='homologacao_fiscal_eventos',
    )
    cenario_fiscal_saida_nome = models.CharField(max_length=255, blank=True)
    resumo = models.JSONField(null=True, blank=True)
    itens = models.JSONField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='homologacao_fiscal_proposta_eventos',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(fields=['proposta', '-criado_em']),
        ]


class PropostaComercialHistorico(models.Model):
    """Trilha de auditoria comercial da proposta (conversão parcial, recuperação, itens)."""

    class TipoEvento(models.TextChoices):
        PROPOSTA_RECUPERADA = 'PROPOSTA_RECUPERADA', 'Proposta recuperada'
        PEDIDO_GERADO = 'PEDIDO_GERADO', 'Pedido de venda gerado'
        ITEM_CONVERTIDO = 'ITEM_CONVERTIDO', 'Item convertido em pedido'
        ITEM_CANCELADO = 'ITEM_CANCELADO', 'Item cancelado'
        ITEM_MANTIDO_PENDENTE = 'ITEM_MANTIDO_PENDENTE', 'Item mantido pendente'
        PEDIDO_EXCLUIDO_STATUS_REVERTIDO = (
            'PEDIDO_EXCLUIDO_STATUS_REVERTIDO',
            'Pedido excluído — status revertido',
        )
        REPARO_STATUS_COMERCIAL_PEDIDO = (
            'REPARO_STATUS_COMERCIAL_PEDIDO',
            'Reparo de status comercial (pedido excluído)',
        )

    proposta = models.ForeignKey(
        Proposta,
        on_delete=models.CASCADE,
        related_name='historico_comercial',
    )
    tipo_evento = models.CharField(max_length=32, choices=TipoEvento.choices)
    descricao = models.TextField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_comerciais_proposta',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    dados_json = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(fields=['proposta', '-criado_em']),
        ]
        verbose_name = 'Histórico comercial da proposta'
        verbose_name_plural = 'Históricos comerciais das propostas'


class TipoDescontoCabecalho(models.TextChoices):
    VALOR = 'valor', 'R$'
    PERCENTUAL = 'percentual', '%'


class PedidoVenda(models.Model):
    # Multiempresa: numero unico POR EMPRESA (ver Proposta).
    numero = models.CharField(max_length=32, db_index=True)
    empresa_emitente = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='pedidos_venda_emitidos',
        null=True,
        blank=True,
        default=empresa_padrao_pk,
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        related_name='pedidos_venda',
    )
    data = models.DateField()
    status = models.CharField(max_length=64, blank=True)
    condicao_pagamento_texto = models.CharField(max_length=120, blank=True)
    dias_parcelas = ArrayField(models.IntegerField(), default=_default_dias_parcelas, blank=True)
    quantidade_parcelas = models.PositiveSmallIntegerField(default=0)
    vencimentos_previstos = ArrayField(models.DateField(), default=_default_datas, blank=True)
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    desconto_cabecalho_tipo = models.CharField(
        max_length=12,
        choices=TipoDescontoCabecalho.choices,
        default=TipoDescontoCabecalho.VALOR,
        help_text='Tipo do desconto do cabeçalho: valor em R$ ou percentual (%).',
    )
    desconto_cabecalho = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
        blank=True,
        null=True,
        help_text='Desconto aplicado no total do pedido (R$ ou % conforme desconto_cabecalho_tipo).',
    )
    valor_frete = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
        help_text='Valor de frete cobrado do cliente no cabeçalho do pedido.',
    )
    vendedor = models.CharField(max_length=255, blank=True)
    vendedor_ref = models.ForeignKey(
        'comercial.Vendedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_venda',
    )
    prazo_entrega = models.DateField(
        null=True,
        blank=True,
        help_text='Data prevista de entrega (legado/opcional); preferir prazo_entrega_texto.',
    )
    prazo_entrega_texto = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Prazo previsto de entrega herdado da proposta ou informado no pedido.',
    )
    observacoes_comerciais = models.TextField(blank=True)
    observacoes_internas = models.TextField(blank=True)
    pedido_cliente_numero = models.CharField(
        max_length=64,
        blank=True,
        default='',
        help_text='Número do pedido de compra / ordem de compra do cliente (herdado na NF-e como xPed).',
    )
    pedido_cliente_observacao = models.TextField(
        blank=True,
        default='',
        help_text='Observação ou referência complementar do pedido de compra do cliente.',
    )
    snapshot_conversao = models.JSONField(null=True, blank=True, help_text='Snapshot comercial/fiscal no momento da conversão.')
    proposta = models.ForeignKey(
        Proposta,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pedidos_gerados',
    )

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_emitente_id:
            if self.proposta_id:
                self.empresa_emitente_id = (
                    Proposta.objects.filter(pk=self.proposta_id)
                    .values_list('empresa_emitente_id', flat=True)
                    .first()
                )
            if not self.empresa_emitente_id:
                self.empresa_emitente_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-data', 'numero']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valor_frete__gte=Decimal('0')),
                name='pedv_valor_frete_nao_negativo',
            ),
            # empresa_emitente e nullable (legado): linhas sem empresa nao
            # colidem entre si no Postgres (NULLs distintos); registros novos
            # sempre recebem empresa no save().
            models.UniqueConstraint(
                fields=['empresa_emitente', 'numero'],
                name='comercial_pedidovenda_empresa_numero_uniq',
            ),
        ]


class ItemPedidoVenda(models.Model):
    class StatusItem(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        PARCIAL = 'PARCIAL', 'Parcialmente faturado'
        FATURADO = 'FATURADO', 'Faturado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    pedido = models.ForeignKey(PedidoVenda, on_delete=models.CASCADE, related_name='itens')
    item_proposta = models.ForeignKey(
        ItemProposta,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_pedido_venda',
    )
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    valor_unitario = models.DecimalField(max_digits=14, decimal_places=2)
    unidade_negociada = models.CharField(max_length=16, blank=True)
    quantidade_negociada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    unidade_estoque_calculada = models.CharField(max_length=16, blank=True)
    quantidade_estoque_calculada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    peso_total_kg = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    metros_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    barras_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    preco_por_unidade_negociada = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_kg = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_metro = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    fator_conversao = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal('0'))
    desconto = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    snapshot_fiscal = models.JSONField(null=True, blank=True, help_text='Impostos/origem fiscal herdados da proposta na conversão.')
    corrida = models.ForeignKey(
        'corridas.Corrida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    snapshot_produto = models.JSONField(default=dict, blank=True)
    quantidade_faturada = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal('0'),
        help_text='Quantidade já confirmada em faturamentos (não inclui rascunhos).',
    )
    status_item = models.CharField(
        max_length=16,
        choices=StatusItem.choices,
        default=StatusItem.PENDENTE,
    )
    pedido_cliente_numero = models.CharField(
        max_length=64,
        blank=True,
        default='',
        help_text='Override opcional do nº do pedido de compra do cliente neste item (vazio = herda do cabeçalho).',
    )
    pedido_cliente_item = models.CharField(
        max_length=64,
        blank=True,
        default='',
        help_text='Número do item/linha no pedido de compra do cliente (herdado na NF-e como nItemPed).',
    )

    class Meta:
        ordering = ['id']


class FaturamentoPedidoVenda(models.Model):
    """Solicitação de faturamento parcial/total — preparação para NF-e (sem emissão nesta fase)."""

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        PRONTO_PARA_NFE = 'PRONTO_PARA_NFE', 'Pronto para NF-e'
        GERADO_NFE = 'GERADO_NFE', 'NF-e gerada'
        CANCELADO = 'CANCELADO', 'Cancelado'

    pedido = models.ForeignKey(
        PedidoVenda,
        on_delete=models.CASCADE,
        related_name='faturamentos',
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.RASCUNHO,
    )
    numero_faturamento = models.CharField(max_length=32, blank=True, db_index=True)
    valor_frete = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
        help_text='Parcela do frete do pedido congelada neste faturamento.',
    )
    cliente_snapshot = models.JSONField(default=dict, blank=True)
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='faturamentos_pedido_venda_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    nfe_saida = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='faturamento_vinculado',
    )
    nfe_saida_gerada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valor_frete__gte=Decimal('0')),
                name='fatpv_valor_frete_nao_negativo',
            ),
        ]


class ItemFaturamentoPedidoVenda(models.Model):
    faturamento = models.ForeignKey(
        FaturamentoPedidoVenda,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    item_pedido = models.ForeignKey(
        ItemPedidoVenda,
        on_delete=models.PROTECT,
        related_name='itens_faturamento',
    )
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    valor_unitario = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    desconto = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    snapshot_fiscal = models.JSONField(null=True, blank=True)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ['id']


class SequenciaComercial(models.Model):
    """Sequência diária para proposta e pedido de venda (PROP/PV-AAAAMMDD-NNNN).

    Multiempresa: uma sequência por (empresa, tipo, dia). Linhas legadas
    pertencem à Nexus (backfill na migration) e continuam de onde estavam —
    a numeração existente da Nexus não reinicia nem muda de formato.
    """

    class Tipo(models.TextChoices):
        PROPOSTA = 'PROPOSTA', 'Proposta'
        PEDIDO_VENDA = 'PEDIDO_VENDA', 'Pedido de venda'
        FATURAMENTO = 'FATURAMENTO', 'Faturamento'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='sequencias_comerciais',
        default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=32, choices=Tipo.choices, db_index=True)
    data_referencia = models.DateField(db_index=True)
    proximo_numero = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = 'Sequência comercial'
        verbose_name_plural = 'Sequências comerciais'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'tipo', 'data_referencia'],
                name='comercial_sequenciacomercial_tipo_data_uniq',
            ),
        ]
        ordering = ['-data_referencia', 'tipo']

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.tipo} {self.data_referencia} → próximo {self.proximo_numero}'


class SequenciaPedidoCompra(models.Model):
    """Controle de sequência diária para numeração PC-AAAAMMDD-NNNN.

    Multiempresa: uma sequência por (empresa, dia); linhas legadas são da
    Nexus (backfill na migration), sem reiniciar a numeração dela.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='sequencias_pedido_compra',
        default=empresa_padrao_pk,
    )
    data_referencia = models.DateField(db_index=True)
    proximo_numero = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['-data_referencia']
        verbose_name = 'Sequência pedido de compra'
        verbose_name_plural = 'Sequências pedidos de compra'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'data_referencia'],
                name='comercial_sequenciapc_empresa_data_uniq',
            ),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.data_referencia} → próximo {self.proximo_numero}'


class PedidoCompra(models.Model):
    # Multiempresa: numero unico POR EMPRESA (sequencia PC por empresa/dia).
    numero = models.CharField(max_length=32, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='pedidos_compra',
        default=empresa_padrao_pk,
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        related_name='pedidos_compra',
    )
    data = models.DateField()
    status = models.CharField(max_length=64, blank=True)
    condicao_pagamento_texto = models.CharField(max_length=120, blank=True)
    dias_parcelas = ArrayField(models.IntegerField(), default=_default_dias_parcelas, blank=True)
    quantidade_parcelas = models.PositiveSmallIntegerField(default=0)
    vencimentos_previstos = ArrayField(models.DateField(), default=_default_datas, blank=True)
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    prazo_entrega_texto = models.CharField(max_length=255, blank=True)
    data_prevista_entrega = models.DateField(null=True, blank=True)
    observacoes = models.TextField(blank=True)
    desconto_cabecalho_tipo = models.CharField(
        max_length=12,
        choices=TipoDescontoCabecalho.choices,
        default=TipoDescontoCabecalho.VALOR,
        help_text='Tipo do desconto do cabeçalho: valor em R$ ou percentual (%).',
    )
    desconto_cabecalho = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0'),
        blank=True,
        null=True,
        help_text='Desconto aplicado no total do pedido (R$ ou % conforme desconto_cabecalho_tipo).',
    )

    def save(self, *args, **kwargs):
        if self._state.adding and not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-data', 'numero']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'],
                name='comercial_pedidocompra_empresa_numero_uniq',
            ),
        ]


class ItemPedidoCompra(models.Model):
    pedido = models.ForeignKey(PedidoCompra, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    quantidade_recebida = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    valor_unitario = models.DecimalField(max_digits=14, decimal_places=2)
    unidade_negociada = models.CharField(max_length=16, blank=True)
    quantidade_negociada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    unidade_estoque_calculada = models.CharField(max_length=16, blank=True)
    quantidade_estoque_calculada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    peso_total_kg = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    metros_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    barras_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    preco_por_unidade_negociada = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_kg = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    preco_por_metro = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    fator_conversao = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal('0'))
    snapshot_produto = models.JSONField(default=dict, blank=True)
    desconto_tipo = models.CharField(
        max_length=12,
        choices=TipoDescontoCabecalho.choices,
        default=TipoDescontoCabecalho.VALOR,
        help_text='Tipo do desconto do item: valor em R$ ou percentual (%).',
    )
    ipi_percentual = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal('0'))
    ipi_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    icms_st_percentual = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal('0'))
    icms_st_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    desconto_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    frete_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    outras_despesas_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_produtos = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_total_item = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))


class AnaliseFinanceiraProposta(models.Model):
    """Liberação financeira manual vinculada à Proposta Comercial (MVP)."""

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        EM_ANALISE = 'EM_ANALISE', 'Em análise'
        APROVADA = 'APROVADA', 'Aprovada'
        APROVADA_COM_AJUSTE = 'APROVADA_COM_AJUSTE', 'Aprovada com ajuste'
        DEVOLVIDA_PARA_AJUSTE = 'DEVOLVIDA_PARA_AJUSTE', 'Devolvida para ajuste'
        NAO_APROVADA = 'NAO_APROVADA', 'Não aprovada'
        EXPIRADA = 'EXPIRADA', 'Expirada'
        SUBSTITUIDA = 'SUBSTITUIDA', 'Substituída'

    proposta = models.ForeignKey(
        Proposta,
        on_delete=models.CASCADE,
        related_name='analises_financeiras',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        related_name='analises_financeiras_proposta',
    )
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDENTE, db_index=True)
    versao = models.PositiveIntegerField(default=1)
    solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analises_financeiras_solicitadas',
    )
    solicitada_em = models.DateTimeField(auto_now_add=True)
    iniciada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analises_financeiras_iniciadas',
    )
    iniciada_em = models.DateTimeField(null=True, blank=True)
    decidida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analises_financeiras_decididas',
    )
    decidida_em = models.DateTimeField(null=True, blank=True)
    observacao_vendedor = models.TextField(blank=True)
    justificativa_decisao = models.TextField(blank=True)
    valor_solicitado = models.DecimalField(max_digits=14, decimal_places=2)
    valor_maximo_aprovado = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valida_ate = models.DateField(null=True, blank=True)
    snapshot_proposta = models.JSONField(default=dict, blank=True)
    snapshot_indicadores = models.JSONField(default=dict, blank=True)
    condicao_solicitada = models.JSONField(default=dict, blank=True)
    condicao_aprovada = models.JSONField(default=dict, blank=True)
    substituida_por = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='substitui',
    )
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-solicitada_em', '-id']
        verbose_name = 'Análise financeira de proposta'
        verbose_name_plural = 'Análises financeiras de propostas'
        permissions = (
            ('solicitar_analisefinanceiraproposta', 'Pode solicitar análise financeira de proposta'),
            ('decidir_analisefinanceiraproposta', 'Pode decidir análise financeira de proposta'),
            ('ver_detalhe_financeiro_analisefinanceiraproposta', 'Pode ver detalhe financeiro da análise'),
        )
        constraints = [
            models.UniqueConstraint(
                fields=['proposta'],
                condition=models.Q(status__in=['PENDENTE', 'EM_ANALISE']),
                name='uniq_analise_fin_ativa_por_proposta',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'solicitada_em'], name='analise_fin_status_sol_idx'),
            models.Index(fields=['cliente', 'status'], name='analise_fin_cli_status_idx'),
        ]

    def __str__(self) -> str:
        return f'Análise #{self.pk} proposta={self.proposta_id} {self.status}'


class AnaliseFinanceiraPropostaEvento(models.Model):
    """Histórico append-only das análises financeiras de proposta."""

    class Tipo(models.TextChoices):
        SOLICITADA = 'SOLICITADA', 'Solicitada'
        INICIADA = 'INICIADA', 'Iniciada'
        APROVADA = 'APROVADA', 'Aprovada'
        APROVADA_COM_AJUSTE = 'APROVADA_COM_AJUSTE', 'Aprovada com ajuste'
        DEVOLVIDA = 'DEVOLVIDA', 'Devolvida'
        NAO_APROVADA = 'NAO_APROVADA', 'Não aprovada'
        EXPIRADA = 'EXPIRADA', 'Expirada'
        SUBSTITUIDA = 'SUBSTITUIDA', 'Substituída'
        PROTESTO_MANUAL_REGISTRADO = 'PROTESTO_MANUAL_REGISTRADO', 'Protesto manual registrado'

    analise = models.ForeignKey(
        AnaliseFinanceiraProposta,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    tipo = models.CharField(max_length=32, choices=Tipo.choices)
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_analise_financeira_proposta',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    dados = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        default_permissions = ('view',)
        verbose_name = 'Evento de análise financeira'
        verbose_name_plural = 'Eventos de análise financeira'


class ConsultaExternaAnaliseFinanceira(models.Model):
    """Consulta externa (cadastral/birô) vinculada à análise — append-oriented.

    Fundação B2/B3: sem provider real e sem dados simulados em produção.
    """

    class Tipo(models.TextChoices):
        CADASTRAL = 'CADASTRAL', 'Cadastral'
        BURO = 'BURO', 'Birô'
        PROTESTO_MANUAL = 'PROTESTO_MANUAL', 'Protesto manual'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        PROCESSANDO = 'PROCESSANDO', 'Processando'
        CONCLUIDA = 'CONCLUIDA', 'Concluída'
        ERRO = 'ERRO', 'Erro'
        INDISPONIVEL = 'INDISPONIVEL', 'Indisponível'
        EXPIRADA = 'EXPIRADA', 'Expirada'

    analise_financeira = models.ForeignKey(
        AnaliseFinanceiraProposta,
        on_delete=models.PROTECT,
        related_name='consultas_externas',
    )
    tipo = models.CharField(max_length=16, choices=Tipo.choices, db_index=True)
    provider = models.CharField(max_length=64, blank=True)
    produto = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDENTE,
        db_index=True,
    )
    solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='consultas_externas_analise_financeira',
    )
    solicitada_em = models.DateTimeField(auto_now_add=True)
    iniciada_em = models.DateTimeField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    expira_em = models.DateTimeField(null=True, blank=True, db_index=True)
    cnpj_mascarado = models.CharField(max_length=32, blank=True)
    resultado_normalizado = models.JSONField(default=dict, blank=True)
    erro_sanitizado = models.CharField(max_length=255, blank=True)
    hash_requisicao = models.CharField(max_length=64, blank=True, db_index=True)
    protocolo_mascarado = models.CharField(max_length=64, blank=True)
    custo_consulta = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    registro_anterior = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='correcoes',
    )
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-solicitada_em', '-id']
        verbose_name = 'Consulta externa da análise financeira'
        verbose_name_plural = 'Consultas externas da análise financeira'
        default_permissions = ('view',)
        permissions = (
            ('solicitar_consulta_cadastral_analise', 'Pode solicitar consulta cadastral na análise'),
            ('ver_resultado_cadastral_analise', 'Pode ver resultado cadastral da análise'),
            ('solicitar_consulta_buro_analise', 'Pode solicitar consulta de birô na análise'),
            ('ver_resultado_buro_analise', 'Pode ver resultado de birô da análise'),
            ('registrar_protesto_manual_analise', 'Pode registrar protesto manual na análise'),
            ('ver_protesto_manual_analise', 'Pode ver protesto manual da análise'),
        )
        indexes = [
            models.Index(
                fields=['analise_financeira', 'tipo', 'solicitada_em'],
                name='consulta_ext_analise_tipo_idx',
            ),
            models.Index(fields=['status'], name='consulta_ext_status_idx'),
            models.Index(fields=['expira_em'], name='consulta_ext_expira_idx'),
            models.Index(fields=['hash_requisicao'], name='consulta_ext_hash_idx'),
        ]

    def __str__(self) -> str:
        return f'ConsultaExterna#{self.pk} {self.tipo} {self.status}'


class CotacaoFornecedor(models.Model):
    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        EM_COTACAO = 'EM_COTACAO', 'Em cotação'
        PARCIAL = 'PARCIAL', 'Parcial'
        CONCLUIDA = 'CONCLUIDA', 'Concluída'
        CANCELADA = 'CANCELADA', 'Cancelada'

    numero = models.CharField(max_length=32, unique=True)
    proposta = models.ForeignKey(Proposta, on_delete=models.PROTECT, related_name='cotacoes_fornecedores', null=True, blank=True)
    data = models.DateField()
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='cotacoes_fornecedores_responsavel',
    )
    prazo_resposta = models.DateField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RASCUNHO, db_index=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data', '-id']
        permissions = (
            ('registrar_resposta_cotacaofornecedor', 'Pode registrar resposta de cotação com fornecedor'),
            ('selecionar_referencia_cotacaofornecedor', 'Pode selecionar referência de cotação com fornecedor'),
            ('cancel_cotacaofornecedor', 'Pode cancelar cotação com fornecedor'),
        )

    def __str__(self):
        return self.numero


class CotacaoFornecedorItem(models.Model):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        PARCIAL = 'PARCIAL', 'Parcial'
        COTADO = 'COTADO', 'Cotado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    cotacao = models.ForeignKey(CotacaoFornecedor, on_delete=models.CASCADE, related_name='itens')
    item_proposta = models.ForeignKey(ItemProposta, on_delete=models.PROTECT, related_name='cotacoes_fornecedores', null=True, blank=True)
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT, null=True, blank=True)
    produto_snapshot = models.JSONField(default=dict, blank=True)
    descricao_item = models.TextField(blank=True, default='')
    unidade = models.CharField(max_length=30, blank=True, default='')
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    observacao_tecnica = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDENTE)

    class Meta:
        ordering = ['id']
        constraints = (
            models.UniqueConstraint(
                fields=['cotacao', 'item_proposta'],
                condition=models.Q(item_proposta__isnull=False),
                name='uniq_cotacao_item_proposta',
            ),
            models.CheckConstraint(condition=models.Q(quantidade__gte=Decimal('0')), name='cot_item_quantidade_nao_neg'),
            models.CheckConstraint(
                condition=(
                    models.Q(item_proposta__isnull=False)
                    | (models.Q(descricao_item__gt='') & models.Q(unidade__gt='') & models.Q(quantidade__gt=Decimal('0')))
                ),
                name='cot_item_manual_estrutura_valida',
            ),
        )


class CotacaoFornecedorParticipante(models.Model):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        RESPONDIDO = 'RESPONDIDO', 'Respondido'
        RECUSADO = 'RECUSADO', 'Recusado'
        SEM_RETORNO = 'SEM_RETORNO', 'Sem retorno'

    cotacao = models.ForeignKey(CotacaoFornecedor, on_delete=models.CASCADE, related_name='participantes')
    fornecedor = models.ForeignKey('cadastros.Fornecedor', on_delete=models.PROTECT, related_name='cotacoes_fornecedores')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDENTE)
    enviado_em = models.DateTimeField(null=True, blank=True)
    respondido_em = models.DateTimeField(null=True, blank=True)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ['fornecedor__razao_social', 'id']
        constraints = (
            models.UniqueConstraint(fields=['cotacao', 'fornecedor'], name='uniq_cotacao_fornecedor_participante'),
        )


class CotacaoFornecedorHistorico(models.Model):
    cotacao = models.ForeignKey(CotacaoFornecedor, on_delete=models.CASCADE, related_name='historico')
    evento = models.CharField(max_length=64)
    descricao = models.TextField()
    dados_json = models.JSONField(default=dict, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historico_cotacoes_fornecedores',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']


class CotacaoFornecedorRespostaItem(models.Model):
    class StatusItem(models.TextChoices):
        RESPONDIDO = 'RESPONDIDO', 'Respondido'
        RECUSADO = 'RECUSADO', 'Recusado'
        SEM_RETORNO = 'SEM_RETORNO', 'Sem retorno'

    participante = models.ForeignKey(CotacaoFornecedorParticipante, on_delete=models.CASCADE, related_name='respostas')
    cotacao_item = models.ForeignKey(CotacaoFornecedorItem, on_delete=models.CASCADE, related_name='respostas')
    preco_unitario = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
    )
    preco_unitario_bruto = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    desconto = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    quantidade_atendida = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    unidade_cotada = models.CharField(max_length=30, blank=True)
    fator_conversao = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    prazo_entrega = models.CharField(max_length=120, blank=True)
    condicao_pagamento = models.CharField(max_length=120, blank=True)
    frete = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    frete_tipo = models.CharField(max_length=24, blank=True)
    frete_tipo_codigo = models.CharField(max_length=8, blank=True)
    ipi_custo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    icms_st_custo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    outros_tributos_custo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    despesas_adicionais = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    marca_fabricante = models.CharField(max_length=255, blank=True)
    validade = models.DateField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    status_item = models.CharField(max_length=16, choices=StatusItem.choices, default=StatusItem.RESPONDIDO)
    selecionada_como_referencia = models.BooleanField(default=False, db_index=True)
    selecionada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='respostas_cotacao_selecionadas',
    )
    selecionada_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        constraints = (
            models.UniqueConstraint(fields=['participante', 'cotacao_item'], name='uniq_cotacao_resposta_participante_item'),
            models.CheckConstraint(condition=models.Q(preco_unitario__isnull=True) | models.Q(preco_unitario__gte=Decimal('0')), name='cot_resp_preco_nao_neg'),
            models.CheckConstraint(condition=models.Q(quantidade_atendida__gte=Decimal('0')), name='cot_resp_qtd_atendida_nao_neg'),
            models.CheckConstraint(condition=models.Q(frete__isnull=True) | models.Q(frete__gte=Decimal('0')), name='cot_resp_frete_nao_neg'),
            models.CheckConstraint(condition=models.Q(preco_unitario_bruto__isnull=True) | models.Q(preco_unitario_bruto__gte=Decimal('0')), name='cot_resp_preco_bruto_nao_neg'),
            models.CheckConstraint(condition=models.Q(desconto__isnull=True) | models.Q(desconto__gte=Decimal('0')), name='cot_resp_desconto_nao_neg'),
            models.CheckConstraint(condition=models.Q(fator_conversao__isnull=True) | models.Q(fator_conversao__gt=Decimal('0')), name='cot_resp_fator_conversao_positivo'),
        )


class MetaVendedor(models.Model):
    """Meta mensal de faturamento (comissões/metas, Onda 2).

    ``vendedor`` preenchido = meta individual; vazio = meta da equipe
    na empresa/competência. ``competencia`` é sempre o dia 1 do mês.
    Percentuais e metas são cadastro (decisão do Bruno), nunca regra
    fixa no código.
    """

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.CASCADE, null=True, blank=True,
        related_name='metas',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='metas_vendedores',
    )
    competencia = models.DateField(help_text='Primeiro dia do mês da meta.')
    valor_meta = models.DecimalField(max_digits=14, decimal_places=2)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-competencia', 'vendedor__nome']
        constraints = [
            models.UniqueConstraint(
                fields=['vendedor', 'empresa', 'competencia'],
                condition=models.Q(vendedor__isnull=False),
                name='meta_vendedor_empresa_competencia_unica',
            ),
            models.UniqueConstraint(
                fields=['empresa', 'competencia'],
                condition=models.Q(vendedor__isnull=True),
                name='meta_equipe_empresa_competencia_unica',
            ),
            models.CheckConstraint(
                condition=models.Q(valor_meta__gte=Decimal('0')),
                name='meta_vendedor_valor_nao_negativo',
            ),
        ]

    def __str__(self):
        alvo = self.vendedor.nome if self.vendedor_id else 'Equipe'
        return f'Meta {alvo} {self.competencia:%m/%Y}: {self.valor_meta}'


class FaixaComissaoVendedor(models.Model):
    """Faixa de comissão por atingimento de meta (cadastro).

    Ex.: a partir de 100% da meta, comissão de 3%; a partir de 120%,
    4%. Sem faixa atingida (ou sem meta), vale o percentual base do
    cadastro do vendedor (``comissao_percentual``, M4).
    """

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.CASCADE, related_name='faixas_comissao',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT, null=True, blank=True,
        related_name='faixas_comissao_vendedores',
        help_text='Vazio = faixa vale em qualquer empresa.',
    )
    atingimento_minimo_percentual = models.DecimalField(
        max_digits=7, decimal_places=2,
        help_text='Percentual mínimo da meta atingido para a faixa valer.',
    )
    comissao_percentual = models.DecimalField(max_digits=5, decimal_places=2)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['vendedor__nome', 'atingimento_minimo_percentual']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(atingimento_minimo_percentual__gte=Decimal('0')),
                name='faixa_comissao_atingimento_nao_negativo',
            ),
            models.CheckConstraint(
                condition=models.Q(comissao_percentual__gte=Decimal('0')),
                name='faixa_comissao_percentual_nao_negativo',
            ),
        ]

    def __str__(self):
        return (
            f'{self.vendedor} ≥{self.atingimento_minimo_percentual}% '
            f'→ {self.comissao_percentual}%'
        )


class AjusteComissaoVendedor(models.Model):
    """Estorno/ajuste de comissão (devolução, cancelamento, manual).

    ``valor`` é assinado: estorno é negativo. Estorno automático de
    NF-e cancelada é idempotente por (faturamento, tipo) — a
    sincronização roda na leitura do painel/extrato e no fechamento.
    """

    class Tipo(models.TextChoices):
        ESTORNO_CANCELAMENTO = 'ESTORNO_CANCELAMENTO', 'Estorno — NF-e cancelada'
        ESTORNO_DEVOLUCAO = 'ESTORNO_DEVOLUCAO', 'Estorno — devolução'
        AJUSTE_MANUAL = 'AJUSTE_MANUAL', 'Ajuste manual'

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.PROTECT, related_name='ajustes_comissao',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='ajustes_comissao_vendedores',
    )
    competencia = models.DateField(help_text='Primeiro dia do mês do ajuste.')
    tipo = models.CharField(max_length=24, choices=Tipo.choices, db_index=True)
    valor = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text='Valor assinado (estorno negativo).',
    )
    base_referencia = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
        help_text='Base faturada estornada, quando aplicável.',
    )
    faturamento = models.ForeignKey(
        FaturamentoPedidoVenda, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ajustes_comissao',
    )
    descricao = models.CharField(max_length=255, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ajustes_comissao_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-competencia', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['faturamento', 'tipo'],
                condition=models.Q(faturamento__isnull=False),
                name='ajuste_comissao_faturamento_tipo_unico',
            ),
        ]

    def __str__(self):
        return f'{self.get_tipo_display()} {self.vendedor} {self.valor}'


class FechamentoComissaoVendedor(models.Model):
    """Fechamento mensal da comissão de um vendedor numa empresa.

    Congela base, percentual aplicado, comissão bruta, estornos e
    líquido da competência e gera o título a pagar no Financeiro.
    Fechar de novo a mesma competência devolve o fechamento existente
    (idempotente); reabrir é decisão manual registrada no doc.
    """

    class Status(models.TextChoices):
        FECHADO = 'FECHADO', 'Fechado'
        PAGO = 'PAGO', 'Pago'

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.PROTECT, related_name='fechamentos_comissao',
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='fechamentos_comissao_vendedores',
    )
    competencia = models.DateField(help_text='Primeiro dia do mês fechado.')
    base_faturada = models.DecimalField(max_digits=14, decimal_places=2)
    meta_valor = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
    )
    atingimento_percentual = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
    )
    comissao_percentual_aplicado = models.DecimalField(
        max_digits=5, decimal_places=2,
    )
    comissao_bruta = models.DecimalField(max_digits=14, decimal_places=2)
    total_estornos = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
        help_text='Soma assinada dos ajustes da competência (≤ 0 no estorno).',
    )
    comissao_liquida = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.FECHADO,
        db_index=True,
    )
    titulo_financeiro = models.ForeignKey(
        'financeiro.TituloFinanceiro', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='fechamentos_comissao_vendedor',
    )
    fechado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='fechamentos_comissao_realizados',
    )
    fechado_em = models.DateTimeField(auto_now_add=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['-competencia', 'vendedor__nome']
        constraints = [
            models.UniqueConstraint(
                fields=['vendedor', 'empresa', 'competencia'],
                name='fechamento_comissao_vendedor_empresa_comp_unico',
            ),
        ]

    def __str__(self):
        return (
            f'Comissão {self.vendedor} {self.competencia:%m/%Y}: '
            f'{self.comissao_liquida}'
        )


# Funções benchmark (leva 2): tabela de preço, venda triangular, alçada.
from apps.comercial.models_benchmark import (  # noqa: E402,F401
    AlcadaCompra,
    AprovacaoPedidoCompra,
    HistoricoAprovacaoCompra,
    ItemTabelaPreco,
    ItemVendaTriangular,
    TabelaPreco,
    VendaTriangular,
)
