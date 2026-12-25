"""Serializers API financeiro operacional."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from apps.auditoria.servico import (
    registrar_categoria_financeira,
    registrar_centro_custo,
    registrar_conta_financeira,
    registrar_titulo_financeiro,
    snapshot_categoria_financeira,
    snapshot_centro_custo,
    snapshot_conta_financeira,
    snapshot_titulo_financeiro,
    usuario_do_contexto,
)

from apps.financeiro.constants import (
    FormaPagamentoCodigo,
    TipoMovimentoFinanceiro,
    label_forma_pagamento,
    label_tipo_movimento,
)
from apps.financeiro.operacional import (
    credito_operational_flags,
    titulo_exclusao_flags,
)
from apps.financeiro.status import CENTAVO
from apps.financeiro.models import (
    BaixaFinanceira,
    CategoriaFinanceira,
    CentroCusto,
    ConciliacaoVinculo,
    ContaFinanceira,
    CreditoFinanceiro,
    CreditoFinanceiroEvento,
    ExtratoBancario,
    FinanceiroEvento,
    LancamentoExtrato,
    ParcelaFinanceira,
    RateioFinanceiro,
    AcaoCobranca,
    AprovacaoPagamento,
    ConfiguracaoFinanceira,
    ContratoFinanceiro,
    PoliticaAprovacaoPagamento,
    TituloFinanceiro,
)

STATUS_LABELS = {
    TituloFinanceiro.Status.EM_ABERTO: 'Em aberto',
    TituloFinanceiro.Status.VENCIDO: 'Vencido',
    TituloFinanceiro.Status.PARCIALMENTE_RECEBIDO: 'Parcialmente recebido',
    TituloFinanceiro.Status.RECEBIDO: 'Recebido',
    TituloFinanceiro.Status.PARCIALMENTE_PAGO: 'Parcialmente pago',
    TituloFinanceiro.Status.PAGO: 'Pago',
    TituloFinanceiro.Status.CANCELADO: 'Cancelado',
}


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status.replace('_', ' ').title())


def _titulo_origem_exibicao(obj: TituloFinanceiro) -> str:
    if obj.origem_tipo == TituloFinanceiro.OrigemTipo.NFE_SAIDA:
        num = (obj.origem_numero or '').strip()
        if num:
            return f'NF-e nº {num}'
        return 'NF-e Saída'
    if obj.origem_tipo == TituloFinanceiro.OrigemTipo.FATURAMENTO:
        num = (obj.origem_numero or '').strip()
        if num:
            return f'Faturamento {num}'
        return 'Faturamento'
    if obj.origem_tipo == TituloFinanceiro.OrigemTipo.NFE_ENTRADA:
        num = (obj.origem_numero or '').strip()
        if num:
            return f'NF-e Entrada nº {num}'
        return 'NF-e Entrada'
    partes = []
    if (obj.origem_descricao or '').strip():
        partes.append(obj.origem_descricao.strip())
    if (obj.origem_numero or '').strip():
        partes.append(obj.origem_numero.strip())
    if not partes and obj.origem_tipo:
        partes.append(obj.get_origem_tipo_display())
    return ' · '.join(partes) if partes else 'Manual'


def titulo_operational_flags(obj: TituloFinanceiro) -> dict[str, bool]:
    baixas_ativas = obj.baixas.filter(estornada=False)
    possui_baixa_ativa = baixas_ativas.exists()
    valor_aberto = obj.valor_aberto or Decimal('0')
    valor_baixado = obj.valor_baixado or Decimal('0')
    cancelado = bool(obj.cancelado)
    pode_baixar = not cancelado and valor_aberto > CENTAVO
    pode_editar = not cancelado and valor_baixado <= CENTAVO
    pode_cancelar = not cancelado and valor_baixado <= CENTAVO
    pode_estornar_baixa = possui_baixa_ativa and not cancelado
    pode_abater = pode_baixar
    pode_aplicar_credito = pode_baixar
    possui_credito_aplicado = baixas_ativas.filter(
        tipo_movimento=TipoMovimentoFinanceiro.USO_CREDITO,
    ).exists()
    possui_abatimento = baixas_ativas.filter(
        tipo_movimento__in=(
            TipoMovimentoFinanceiro.ABATIMENTO,
            TipoMovimentoFinanceiro.ABATIMENTO_DEVOLUCAO,
        ),
    ).exists()
    exclusao = titulo_exclusao_flags(obj)
    return {
        'pode_editar': pode_editar,
        'pode_baixar': pode_baixar,
        'pode_cancelar': pode_cancelar,
        'possui_baixa_ativa': possui_baixa_ativa,
        'pode_estornar_baixa': pode_estornar_baixa,
        'pode_abater': pode_abater,
        'pode_aplicar_credito': pode_aplicar_credito,
        'possui_credito_aplicado': possui_credito_aplicado,
        'possui_abatimento': possui_abatimento,
        **exclusao,
    }


class _AuditoriaCadastroFinanceiroMixin:
    """CREATE/UPDATE na auditoria central (mesmo padrão dos serializers de cadastros)."""

    _auditoria_registrar = None
    _auditoria_snapshot = None
    _auditoria_param = ''
    _auditoria_acao_criacao = ''
    _auditoria_acao_edicao = ''

    def create(self, validated_data):
        usuario = usuario_do_contexto(self)
        with transaction.atomic():
            instance = super().create(validated_data)
            self._auditoria_registrar(
                usuario=usuario,
                operacao='CREATE',
                estado_anterior={},
                estado_posterior=self._auditoria_snapshot(instance),
                acao=self._auditoria_acao_criacao,
                **{self._auditoria_param: instance},
            )
            return instance

    def update(self, instance, validated_data):
        usuario = usuario_do_contexto(self)
        antes = self._auditoria_snapshot(instance)
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            self._auditoria_registrar(
                usuario=usuario,
                operacao='UPDATE',
                estado_anterior=antes,
                estado_posterior=self._auditoria_snapshot(instance),
                acao=self._auditoria_acao_edicao,
                **{self._auditoria_param: instance},
            )
            return instance


class ContaFinanceiraSerializer(_AuditoriaCadastroFinanceiroMixin, serializers.ModelSerializer):
    _auditoria_registrar = staticmethod(registrar_conta_financeira)
    _auditoria_snapshot = staticmethod(snapshot_conta_financeira)
    _auditoria_param = 'conta'
    _auditoria_acao_criacao = 'conta_financeira_criada'
    _auditoria_acao_edicao = 'conta_financeira_editada'
    tipo_label = serializers.SerializerMethodField()
    possui_saldo_inicial = serializers.SerializerMethodField()
    entradas_realizadas = serializers.SerializerMethodField()
    saidas_realizadas = serializers.SerializerMethodField()
    saldo_calculado = serializers.SerializerMethodField()
    saldo_inicial = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    data_saldo_inicial = serializers.DateField(required=False, allow_null=True)

    class Meta:
        model = ContaFinanceira
        fields = '__all__'

    def _saldo_resumo(self, obj) -> dict:
        cache = getattr(obj, '_saldo_resumo_cache', None)
        if cache is None:
            from apps.financeiro.fluxo_caixa import calcular_resumo_saldo_conta

            cache = calcular_resumo_saldo_conta(obj)
            setattr(obj, '_saldo_resumo_cache', cache)
        return cache

    def get_tipo_label(self, obj) -> str:
        return obj.get_tipo_display()

    def get_possui_saldo_inicial(self, obj) -> bool:
        return obj.saldo_inicial is not None

    def get_entradas_realizadas(self, obj) -> str:
        return self._saldo_resumo(obj)['entradas_realizadas']

    def get_saidas_realizadas(self, obj) -> str:
        return self._saldo_resumo(obj)['saidas_realizadas']

    def get_saldo_calculado(self, obj) -> str:
        return self._saldo_resumo(obj)['saldo_calculado']

    def to_internal_value(self, data):
        if isinstance(data, dict):
            mutable = dict(data)
            if mutable.get('saldo_inicial') == '':
                mutable['saldo_inicial'] = None
            if mutable.get('data_saldo_inicial') == '':
                mutable['data_saldo_inicial'] = None
            data = mutable
        return super().to_internal_value(data)

    def validate(self, attrs):
        tipo = attrs.get('tipo', getattr(self.instance, 'tipo', None))
        banco = attrs.get('banco', getattr(self.instance, 'banco', '') if self.instance else '')
        if tipo == ContaFinanceira.Tipo.BANCO and not (banco or '').strip():
            raise serializers.ValidationError(
                {'banco': 'Informe o banco para contas do tipo Banco.'},
            )
        return attrs


class CategoriaFinanceiraSerializer(_AuditoriaCadastroFinanceiroMixin, serializers.ModelSerializer):
    _auditoria_registrar = staticmethod(registrar_categoria_financeira)
    _auditoria_snapshot = staticmethod(snapshot_categoria_financeira)
    _auditoria_param = 'categoria'
    _auditoria_acao_criacao = 'categoria_financeira_criada'
    _auditoria_acao_edicao = 'categoria_financeira_editada'
    tipo_label = serializers.SerializerMethodField()
    grupo_dre_label = serializers.SerializerMethodField()
    grupo_dre = serializers.ChoiceField(
        choices=CategoriaFinanceira.GrupoDRE.choices,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    class Meta:
        model = CategoriaFinanceira
        fields = '__all__'

    def get_tipo_label(self, obj) -> str:
        return obj.get_tipo_display()

    def get_grupo_dre_label(self, obj) -> str | None:
        return obj.get_grupo_dre_display() if obj.grupo_dre else None

    def validate_grupo_dre(self, value):
        if value in ('', None):
            return None
        return value


class CentroCustoSerializer(_AuditoriaCadastroFinanceiroMixin, serializers.ModelSerializer):
    _auditoria_registrar = staticmethod(registrar_centro_custo)
    _auditoria_snapshot = staticmethod(snapshot_centro_custo)
    _auditoria_param = 'centro_custo'
    _auditoria_acao_criacao = 'centro_custo_criado'
    _auditoria_acao_edicao = 'centro_custo_editado'
    class Meta:
        model = CentroCusto
        fields = '__all__'


class FinanceiroEventoSerializer(serializers.ModelSerializer):
    acao_label = serializers.SerializerMethodField()
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = FinanceiroEvento
        fields = '__all__'

    def get_acao_label(self, obj) -> str:
        return obj.get_acao_display()

    def get_usuario_nome(self, obj) -> str:
        if not obj.usuario_id:
            return ''
        u = obj.usuario
        return (u.get_full_name() or u.username or '').strip()


class CreditoFinanceiroEventoSerializer(serializers.ModelSerializer):
    acao_label = serializers.SerializerMethodField()
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = CreditoFinanceiroEvento
        fields = '__all__'

    def get_acao_label(self, obj) -> str:
        return obj.get_acao_display()

    def get_usuario_nome(self, obj) -> str:
        if not obj.usuario_id:
            return ''
        u = obj.usuario
        return (u.get_full_name() or u.username or '').strip()


class BaixaFinanceiraSerializer(serializers.ModelSerializer):
    forma_pagamento_label = serializers.SerializerMethodField()
    forma_pagamento_nome = serializers.SerializerMethodField()
    tipo_movimento_label = serializers.SerializerMethodField()
    conta_financeira_nome = serializers.SerializerMethodField()
    pode_estornar = serializers.SerializerMethodField()

    class Meta:
        model = BaixaFinanceira
        fields = '__all__'

    def get_forma_pagamento_label(self, obj) -> str:
        return label_forma_pagamento(obj.forma_pagamento_codigo)

    def get_forma_pagamento_nome(self, obj) -> str:
        return label_forma_pagamento(obj.forma_pagamento_codigo)

    def get_tipo_movimento_label(self, obj) -> str:
        return label_tipo_movimento(obj.tipo_movimento)

    def get_conta_financeira_nome(self, obj) -> str:
        if not obj.conta_financeira_id:
            return ''
        return (obj.conta_financeira.nome or '').strip()

    def get_pode_estornar(self, obj) -> bool:
        return not obj.estornada


class ParcelaFinanceiraSerializer(serializers.ModelSerializer):
    status_label = serializers.SerializerMethodField()

    class Meta:
        model = ParcelaFinanceira
        fields = '__all__'

    def get_status_label(self, obj) -> str:
        return status_label(obj.status)


class RateioFinanceiroSerializer(serializers.ModelSerializer):
    categoria_nome = serializers.SerializerMethodField()
    centro_custo_nome = serializers.SerializerMethodField()

    class Meta:
        model = RateioFinanceiro
        fields = [
            'id',
            'empresa',
            'titulo',
            'categoria',
            'categoria_nome',
            'centro_custo',
            'centro_custo_nome',
            'percentual',
            'valor',
            'ordem',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = fields

    def get_categoria_nome(self, obj) -> str:
        return (obj.categoria.nome or '').strip() if obj.categoria_id else ''

    def get_centro_custo_nome(self, obj) -> str:
        return (obj.centro_custo.nome or '').strip() if obj.centro_custo_id else ''


class RateioFinanceiroInputSerializer(serializers.Serializer):
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    percentual = serializers.DecimalField(
        max_digits=7, decimal_places=4, required=False, allow_null=True
    )
    valor = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True
    )
    ordem = serializers.IntegerField(required=False, min_value=1)


class RateiosTituloSerializer(serializers.Serializer):
    rateios = RateioFinanceiroInputSerializer(many=True, required=False, default=list)


class TituloFinanceiroSerializer(serializers.ModelSerializer):
    forma_pagamento_prevista_label = serializers.SerializerMethodField()
    cliente_nome = serializers.SerializerMethodField()
    cliente_cnpj = serializers.SerializerMethodField()
    fornecedor_nome = serializers.SerializerMethodField()
    fornecedor_cnpj = serializers.SerializerMethodField()
    status_label = serializers.SerializerMethodField()
    tipo_lancamento_label = serializers.SerializerMethodField()
    origem_exibicao = serializers.SerializerMethodField()
    origem_nfe_detalhe = serializers.SerializerMethodField()
    origem_nfe_entrada_detalhe = serializers.SerializerMethodField()
    alerta_origem_cancelada = serializers.SerializerMethodField()
    categoria_nome = serializers.SerializerMethodField()
    pode_editar = serializers.SerializerMethodField()
    pode_baixar = serializers.SerializerMethodField()
    pode_cancelar = serializers.SerializerMethodField()
    possui_baixa_ativa = serializers.SerializerMethodField()
    pode_estornar_baixa = serializers.SerializerMethodField()
    pode_abater = serializers.SerializerMethodField()
    pode_aplicar_credito = serializers.SerializerMethodField()
    possui_credito_aplicado = serializers.SerializerMethodField()
    possui_abatimento = serializers.SerializerMethodField()
    pode_excluir = serializers.SerializerMethodField()
    origem_manual = serializers.SerializerMethodField()
    possui_movimento_financeiro = serializers.SerializerMethodField()
    possui_movimento_financeiro_ativo = serializers.SerializerMethodField()
    possui_apenas_movimentos_estornados = serializers.SerializerMethodField()
    possui_vinculo_origem = serializers.SerializerMethodField()
    motivo_bloqueio_exclusao = serializers.SerializerMethodField()
    saldo_integral_reaberto = serializers.SerializerMethodField()
    valor_movimentado_ativo_zero = serializers.SerializerMethodField()
    parcelas = ParcelaFinanceiraSerializer(many=True, read_only=True)
    rateios = RateioFinanceiroSerializer(many=True, read_only=True)
    baixas = BaixaFinanceiraSerializer(many=True, read_only=True)
    eventos = FinanceiroEventoSerializer(many=True, read_only=True)

    class Meta:
        model = TituloFinanceiro
        fields = '__all__'

    def _flags(self, obj: TituloFinanceiro) -> dict[str, bool]:
        cached = getattr(obj, '_operational_flags_cache', None)
        if cached is None:
            cached = titulo_operational_flags(obj)
            obj._operational_flags_cache = cached
        return cached

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get('detail'):
            data.pop('parcelas', None)
            data.pop('rateios', None)
            data.pop('baixas', None)
            data.pop('eventos', None)
        return data

    def get_origem_exibicao(self, obj) -> str:
        return _titulo_origem_exibicao(obj)

    def get_origem_nfe_detalhe(self, obj) -> dict | None:
        from apps.fiscal.nfe_saida_financeiro import montar_origem_nfe_detalhe

        return montar_origem_nfe_detalhe(obj)

    def get_origem_nfe_entrada_detalhe(self, obj) -> dict | None:
        from apps.fiscal.nfe_entrada_financeiro import montar_origem_nfe_entrada_detalhe

        return montar_origem_nfe_entrada_detalhe(obj)

    def get_alerta_origem_cancelada(self, obj) -> str:
        from apps.fiscal.nfe_entrada_financeiro import (
            MSG_ALERTA_NFE_CANCELADA as MSG_ENTRADA,
            titulo_origem_nfe_entrada_cancelada,
        )
        from apps.fiscal.nfe_saida_financeiro import MSG_ALERTA_NFE_CANCELADA as MSG_SAIDA, titulo_origem_nfe_cancelada

        if titulo_origem_nfe_cancelada(obj):
            return MSG_SAIDA
        if titulo_origem_nfe_entrada_cancelada(obj):
            return MSG_ENTRADA
        return ''

    def get_categoria_nome(self, obj) -> str:
        if not obj.categoria_id:
            return ''
        return (obj.categoria.nome or '').strip()

    def get_pode_editar(self, obj) -> bool:
        return self._flags(obj)['pode_editar']

    def get_pode_baixar(self, obj) -> bool:
        return self._flags(obj)['pode_baixar']

    def get_pode_cancelar(self, obj) -> bool:
        return self._flags(obj)['pode_cancelar']

    def get_possui_baixa_ativa(self, obj) -> bool:
        return self._flags(obj)['possui_baixa_ativa']

    def get_pode_estornar_baixa(self, obj) -> bool:
        return self._flags(obj)['pode_estornar_baixa']

    def get_pode_abater(self, obj) -> bool:
        return self._flags(obj)['pode_abater']

    def get_pode_aplicar_credito(self, obj) -> bool:
        return self._flags(obj)['pode_aplicar_credito']

    def get_possui_credito_aplicado(self, obj) -> bool:
        return self._flags(obj)['possui_credito_aplicado']

    def get_possui_abatimento(self, obj) -> bool:
        return self._flags(obj)['possui_abatimento']

    def get_pode_excluir(self, obj) -> bool:
        return self._flags(obj)['pode_excluir']

    def get_origem_manual(self, obj) -> bool:
        return self._flags(obj)['origem_manual']

    def get_possui_movimento_financeiro(self, obj) -> bool:
        return self._flags(obj)['possui_movimento_financeiro']

    def get_possui_vinculo_origem(self, obj) -> bool:
        return self._flags(obj)['possui_vinculo_origem']

    def get_possui_movimento_financeiro_ativo(self, obj) -> bool:
        return self._flags(obj)['possui_movimento_financeiro_ativo']

    def get_possui_apenas_movimentos_estornados(self, obj) -> bool:
        return self._flags(obj)['possui_apenas_movimentos_estornados']

    def get_motivo_bloqueio_exclusao(self, obj) -> str:
        return self._flags(obj)['motivo_bloqueio_exclusao']

    def get_saldo_integral_reaberto(self, obj) -> bool:
        return self._flags(obj)['saldo_integral_reaberto']

    def get_valor_movimentado_ativo_zero(self, obj) -> bool:
        return self._flags(obj)['valor_movimentado_ativo_zero']

    def get_forma_pagamento_prevista_label(self, obj) -> str:
        if not obj.forma_pagamento_prevista_codigo:
            return ''
        return label_forma_pagamento(obj.forma_pagamento_prevista_codigo)

    def get_cliente_nome(self, obj) -> str:
        if not obj.cliente_id:
            return ''
        c = obj.cliente
        return (c.razao_social or c.nome_fantasia or '').strip()

    def get_cliente_cnpj(self, obj) -> str:
        if not obj.cliente_id:
            return ''
        return (obj.cliente.cnpj or '').strip()

    def get_fornecedor_nome(self, obj) -> str:
        if not obj.fornecedor_id:
            return ''
        f = obj.fornecedor
        return (f.razao_social or f.nome_fantasia or '').strip()

    def get_fornecedor_cnpj(self, obj) -> str:
        if not obj.fornecedor_id:
            return ''
        return (obj.fornecedor.cnpj or '').strip()

    def get_status_label(self, obj) -> str:
        return status_label(obj.status)

    def get_tipo_lancamento_label(self, obj) -> str:
        if not obj.tipo_lancamento:
            return ''
        return obj.get_tipo_lancamento_display()

    def update(self, instance, validated_data):
        # Edição do título (PATCH) na auditoria central, mesmo padrão dos
        # serializers de cadastros: snapshot antes, registrar depois.
        usuario = usuario_do_contexto(self)
        antes = snapshot_titulo_financeiro(instance)
        with transaction.atomic():
            titulo = super().update(instance, validated_data)
            registrar_titulo_financeiro(
                usuario=usuario,
                titulo=titulo,
                operacao='UPDATE',
                estado_anterior=antes,
                estado_posterior=snapshot_titulo_financeiro(titulo),
                acao='titulo_editado',
            )
            return titulo


CREDITO_STATUS_LABELS = {
    CreditoFinanceiro.Status.DISPONIVEL: 'Disponível',
    CreditoFinanceiro.Status.PARCIALMENTE_UTILIZADO: 'Parcialmente utilizado',
    CreditoFinanceiro.Status.UTILIZADO: 'Utilizado',
    CreditoFinanceiro.Status.CANCELADO: 'Cancelado',
}


def credito_status_label(status: str) -> str:
    return CREDITO_STATUS_LABELS.get(status, status.replace('_', ' ').title())


class CreditoFinanceiroSerializer(serializers.ModelSerializer):
    eventos = CreditoFinanceiroEventoSerializer(many=True, read_only=True)
    status_label = serializers.SerializerMethodField()
    tipo_label = serializers.SerializerMethodField()
    origem_tipo_label = serializers.SerializerMethodField()
    cliente_nome = serializers.SerializerMethodField()
    cliente_cnpj = serializers.SerializerMethodField()
    fornecedor_nome = serializers.SerializerMethodField()
    fornecedor_cnpj = serializers.SerializerMethodField()
    contraparte_nome = serializers.SerializerMethodField()
    pode_aplicar = serializers.SerializerMethodField()
    pode_cancelar = serializers.SerializerMethodField()
    pode_editar = serializers.SerializerMethodField()
    pode_editar_completo = serializers.SerializerMethodField()
    pode_excluir = serializers.SerializerMethodField()
    possui_movimento = serializers.SerializerMethodField()
    possui_movimento_ativo = serializers.SerializerMethodField()
    possui_apenas_movimentos_estornados = serializers.SerializerMethodField()
    possui_aplicacao = serializers.SerializerMethodField()
    possui_aplicacao_ativa = serializers.SerializerMethodField()
    possui_estorno = serializers.SerializerMethodField()
    possui_vinculo_origem = serializers.SerializerMethodField()
    motivo_bloqueio_exclusao = serializers.SerializerMethodField()
    saldo_integral_reaberto = serializers.SerializerMethodField()
    movimentos = BaixaFinanceiraSerializer(many=True, read_only=True)

    class Meta:
        model = CreditoFinanceiro
        fields = '__all__'

    def _flags(self, obj: CreditoFinanceiro) -> dict[str, bool]:
        cached = getattr(obj, '_credito_operational_flags_cache', None)
        if cached is None:
            cached = credito_operational_flags(obj)
            obj._credito_operational_flags_cache = cached
        return cached

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get('detail'):
            data.pop('movimentos', None)
        return data

    def get_status_label(self, obj) -> str:
        return credito_status_label(obj.status)

    def get_tipo_label(self, obj) -> str:
        return obj.get_tipo_display()

    def get_origem_tipo_label(self, obj) -> str:
        return obj.get_origem_tipo_display()

    def get_cliente_nome(self, obj) -> str:
        if not obj.cliente_id:
            return ''
        c = obj.cliente
        return (c.razao_social or c.nome_fantasia or '').strip()

    def get_cliente_cnpj(self, obj) -> str:
        if not obj.cliente_id:
            return ''
        return (obj.cliente.cnpj or '').strip()

    def get_fornecedor_nome(self, obj) -> str:
        if not obj.fornecedor_id:
            return ''
        f = obj.fornecedor
        return (f.razao_social or f.nome_fantasia or '').strip()

    def get_fornecedor_cnpj(self, obj) -> str:
        if not obj.fornecedor_id:
            return ''
        return (obj.fornecedor.cnpj or '').strip()

    def get_contraparte_nome(self, obj) -> str:
        if obj.tipo == CreditoFinanceiro.Tipo.CLIENTE:
            return self.get_cliente_nome(obj)
        return self.get_fornecedor_nome(obj)

    def get_pode_aplicar(self, obj) -> bool:
        return self._flags(obj)['pode_aplicar']

    def get_pode_cancelar(self, obj) -> bool:
        return self._flags(obj)['pode_cancelar']

    def get_pode_editar(self, obj) -> bool:
        return self._flags(obj)['pode_editar']

    def get_pode_editar_completo(self, obj) -> bool:
        return self._flags(obj)['pode_editar_completo']

    def get_pode_excluir(self, obj) -> bool:
        return self._flags(obj)['pode_excluir']

    def get_possui_movimento(self, obj) -> bool:
        return self._flags(obj)['possui_movimento']

    def get_possui_aplicacao(self, obj) -> bool:
        return self._flags(obj)['possui_aplicacao']

    def get_possui_estorno(self, obj) -> bool:
        return self._flags(obj)['possui_estorno']

    def get_possui_movimento_ativo(self, obj) -> bool:
        return self._flags(obj)['possui_movimento_ativo']

    def get_possui_apenas_movimentos_estornados(self, obj) -> bool:
        return self._flags(obj)['possui_apenas_movimentos_estornados']

    def get_possui_aplicacao_ativa(self, obj) -> bool:
        return self._flags(obj)['possui_aplicacao_ativa']

    def get_possui_vinculo_origem(self, obj) -> bool:
        return self._flags(obj)['possui_vinculo_origem']

    def get_motivo_bloqueio_exclusao(self, obj) -> str:
        return self._flags(obj)['motivo_bloqueio_exclusao']

    def get_saldo_integral_reaberto(self, obj) -> bool:
        return self._flags(obj)['saldo_integral_reaberto']


class TituloFinanceiroCreateSerializer(serializers.Serializer):
    numero = serializers.CharField(required=False, allow_blank=True, max_length=40)
    cliente = serializers.IntegerField(required=False, allow_null=True)
    fornecedor = serializers.IntegerField(required=False, allow_null=True)
    tipo_lancamento = serializers.ChoiceField(choices=TituloFinanceiro.TipoLancamentoPagar.choices, required=False, allow_blank=True)
    descricao = serializers.CharField(required=False, allow_blank=True, max_length=255)
    competencia = serializers.DateField(required=False, allow_null=True)
    tipo_tributo = serializers.ChoiceField(choices=TituloFinanceiro.TipoTributo.choices, required=False, allow_blank=True)
    periodo_apuracao = serializers.CharField(required=False, allow_blank=True, max_length=80)
    numero_guia = serializers.CharField(required=False, allow_blank=True, max_length=80)
    codigo_receita = serializers.CharField(required=False, allow_blank=True, max_length=40)
    parcelas = serializers.ListField(required=False)
    documento_origem = serializers.CharField(required=False, allow_blank=True, max_length=80)
    origem_tipo = serializers.ChoiceField(choices=TituloFinanceiro.OrigemTipo.choices, required=False)
    origem_id = serializers.IntegerField(required=False, allow_null=True)
    origem_numero = serializers.CharField(required=False, allow_blank=True)
    origem_descricao = serializers.CharField(required=False, allow_blank=True)
    origem_data = serializers.DateField(required=False, allow_null=True)
    data_emissao = serializers.DateField()
    data_vencimento = serializers.DateField()
    valor_original = serializers.DecimalField(max_digits=14, decimal_places=2)
    forma_pagamento_prevista_codigo = serializers.ChoiceField(choices=FormaPagamentoCodigo.CHOICES, required=False, allow_blank=True)
    conta_financeira_prevista = serializers.IntegerField(required=False, allow_null=True)
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    rateios = RateioFinanceiroInputSerializer(many=True, required=False, default=list)
    observacoes = serializers.CharField(required=False, allow_blank=True)
    gerar_parcelas = serializers.BooleanField(default=False)
    quantidade_parcelas = serializers.IntegerField(default=1, min_value=1, max_value=120)
    intervalo_dias = serializers.IntegerField(default=30, min_value=0)
    primeiro_vencimento_dias = serializers.IntegerField(default=0, min_value=0)


class BaixaCreateSerializer(serializers.Serializer):
    data_baixa = serializers.DateField()
    valor = serializers.DecimalField(max_digits=14, decimal_places=2)
    conta_financeira = serializers.IntegerField(required=False, allow_null=True)
    forma_pagamento_codigo = serializers.ChoiceField(choices=FormaPagamentoCodigo.CHOICES)
    parcela = serializers.IntegerField(required=False, allow_null=True)
    juros = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    multa = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    desconto = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    tarifa = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    observacoes = serializers.CharField(required=False, allow_blank=True)


class AbatimentoCreateSerializer(serializers.Serializer):
    data = serializers.DateField()
    valor = serializers.DecimalField(max_digits=14, decimal_places=2)
    parcela = serializers.IntegerField(required=False, allow_null=True)
    motivo = serializers.CharField(max_length=255)
    observacoes = serializers.CharField(required=False, allow_blank=True)
    documento_referencia = serializers.CharField(required=False, allow_blank=True, max_length=80)


class CreditoCreateSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=CreditoFinanceiro.Tipo.choices)
    cliente = serializers.IntegerField(required=False, allow_null=True)
    fornecedor = serializers.IntegerField(required=False, allow_null=True)
    valor_original = serializers.DecimalField(max_digits=14, decimal_places=2)
    data_credito = serializers.DateField()
    motivo = serializers.CharField(max_length=255)
    origem_tipo = serializers.ChoiceField(choices=CreditoFinanceiro.OrigemTipo.choices, required=False)
    origem_descricao = serializers.CharField(required=False, allow_blank=True, max_length=255)
    origem_numero = serializers.CharField(required=False, allow_blank=True, max_length=80)
    observacoes = serializers.CharField(required=False, allow_blank=True)


class AplicarCreditoSerializer(serializers.Serializer):
    titulo = serializers.IntegerField()
    valor = serializers.DecimalField(max_digits=14, decimal_places=2)
    data = serializers.DateField()
    parcela = serializers.IntegerField(required=False, allow_null=True)
    motivo = serializers.CharField(required=False, allow_blank=True, max_length=255)
    observacoes = serializers.CharField(required=False, allow_blank=True)


class CancelarCreditoSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


class CreditoUpdateSerializer(serializers.Serializer):
    cliente = serializers.IntegerField(required=False, allow_null=True)
    fornecedor = serializers.IntegerField(required=False, allow_null=True)
    valor_original = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    origem_tipo = serializers.ChoiceField(choices=CreditoFinanceiro.OrigemTipo.choices, required=False)
    origem_numero = serializers.CharField(required=False, allow_blank=True, max_length=80)
    origem_descricao = serializers.CharField(required=False, allow_blank=True, max_length=255)
    data_credito = serializers.DateField(required=False)
    motivo = serializers.CharField(required=False, allow_blank=True, max_length=255)
    observacoes = serializers.CharField(required=False, allow_blank=True)


class ExcluirMotivoSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


class ReembolsoCreditoSerializer(serializers.Serializer):
    valor = serializers.DecimalField(max_digits=14, decimal_places=2)
    data = serializers.DateField()
    conta_financeira = serializers.IntegerField()
    forma_pagamento_codigo = serializers.ChoiceField(choices=FormaPagamentoCodigo.CHOICES)
    observacoes = serializers.CharField(max_length=500)


class EstornoBaixaSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


class CancelarTituloSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


# ---------------------------------------------------------------------------
# Conciliação bancária (Etapa 5, item 1)
# ---------------------------------------------------------------------------

class ConciliacaoVinculoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.SerializerMethodField()
    baixa_tipo_movimento_label = serializers.SerializerMethodField()
    baixa_data = serializers.SerializerMethodField()
    baixa_valor = serializers.SerializerMethodField()
    baixa_titulo_id = serializers.SerializerMethodField()
    baixa_titulo_descricao = serializers.SerializerMethodField()
    categoria_nome = serializers.SerializerMethodField()
    centro_custo_nome = serializers.SerializerMethodField()

    class Meta:
        model = ConciliacaoVinculo
        fields = '__all__'

    def get_tipo_label(self, obj) -> str:
        return obj.get_tipo_display()

    def get_baixa_tipo_movimento_label(self, obj) -> str:
        if not obj.baixa_id:
            return ''
        return label_tipo_movimento(obj.baixa.tipo_movimento)

    def get_baixa_data(self, obj):
        if not obj.baixa_id:
            return None
        return obj.baixa.data_baixa

    def get_baixa_valor(self, obj):
        if not obj.baixa_id:
            return None
        return str(obj.baixa.valor)

    def get_baixa_titulo_id(self, obj):
        if not obj.baixa_id or not obj.baixa.titulo_id:
            return None
        return obj.baixa.titulo_id

    def get_baixa_titulo_descricao(self, obj) -> str:
        if not obj.baixa_id or not obj.baixa.titulo_id:
            return ''
        return str(obj.baixa.titulo)

    def get_categoria_nome(self, obj) -> str:
        if not obj.categoria_id:
            return ''
        return (obj.categoria.nome or '').strip()

    def get_centro_custo_nome(self, obj) -> str:
        if not obj.centro_custo_id:
            return ''
        return (obj.centro_custo.nome or '').strip()


class LancamentoExtratoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.SerializerMethodField()
    status_label = serializers.SerializerMethodField()
    vinculo = ConciliacaoVinculoSerializer(read_only=True)

    class Meta:
        model = LancamentoExtrato
        fields = '__all__'

    def get_tipo_label(self, obj) -> str:
        return obj.get_tipo_display()

    def get_status_label(self, obj) -> str:
        return obj.get_status_display()


class ExtratoBancarioSerializer(serializers.ModelSerializer):
    status_label = serializers.SerializerMethodField()
    conta_financeira_nome = serializers.SerializerMethodField()
    total_lancamentos = serializers.SerializerMethodField()
    pendentes = serializers.SerializerMethodField()
    conciliados = serializers.SerializerMethodField()
    ignorados = serializers.SerializerMethodField()
    pontes = serializers.SerializerMethodField()
    total_entradas = serializers.SerializerMethodField()
    total_saidas = serializers.SerializerMethodField()

    class Meta:
        model = ExtratoBancario
        fields = '__all__'

    def get_status_label(self, obj) -> str:
        return obj.get_status_display()

    def get_conta_financeira_nome(self, obj) -> str:
        return (obj.conta_financeira.nome or '').strip()

    def _contagem(self, obj, status: str | None) -> int:
        anotado = getattr(obj, f'_contagem_{status or "total"}', None)
        if anotado is not None:
            return int(anotado)
        qs = obj.lancamentos.all()
        if status:
            qs = qs.filter(status=status)
        return qs.count()

    def _soma(self, obj, sinal: str) -> str:
        from django.db.models import Sum

        anotado = getattr(obj, f'_soma_{sinal}', None)
        if anotado is not None:
            return str(anotado or Decimal('0'))
        filtro = {'valor__gt': 0} if sinal == 'entradas' else {'valor__lt': 0}
        total = obj.lancamentos.filter(**filtro).aggregate(total=Sum('valor'))['total']
        return str(total or Decimal('0'))

    def get_total_lancamentos(self, obj) -> int:
        return self._contagem(obj, None)

    def get_pendentes(self, obj) -> int:
        return self._contagem(obj, LancamentoExtrato.Status.PENDENTE)

    def get_conciliados(self, obj) -> int:
        return self._contagem(obj, LancamentoExtrato.Status.CONCILIADO)

    def get_ignorados(self, obj) -> int:
        return self._contagem(obj, LancamentoExtrato.Status.IGNORADO)

    def get_pontes(self, obj) -> int:
        return self._contagem(obj, LancamentoExtrato.Status.PONTE)

    def get_total_entradas(self, obj) -> str:
        return self._soma(obj, 'entradas')

    def get_total_saidas(self, obj) -> str:
        return self._soma(obj, 'saidas')


class SugestaoVinculoSerializer(serializers.Serializer):
    baixa_id = serializers.IntegerField()
    baixa_tipo_movimento = serializers.CharField()
    baixa_tipo_movimento_label = serializers.CharField()
    baixa_data = serializers.DateField()
    baixa_valor = serializers.CharField()
    baixa_valor_efetivo = serializers.CharField()
    baixa_titulo_id = serializers.IntegerField(allow_null=True)
    baixa_titulo_descricao = serializers.CharField()
    pontuacao = serializers.CharField()
    pontuacao_label = serializers.CharField()
    diferenca_dias = serializers.IntegerField()
    base_valor = serializers.CharField()
    descricao_relacionada = serializers.BooleanField()


class ImportarExtratoSerializer(serializers.Serializer):
    conta_financeira = serializers.IntegerField()
    arquivo = serializers.FileField()


class VincularLancamentoSerializer(serializers.Serializer):
    baixa_id = serializers.IntegerField()


class IgnorarLancamentoSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


class PonteLancamentoSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=[
        ConciliacaoVinculo.Tipo.PONTE_TRANSITO,
        ConciliacaoVinculo.Tipo.PONTE_AJUSTE,
    ])
    motivo = serializers.CharField(max_length=500)
    categoria = serializers.IntegerField(required=False, allow_null=True)
    centro_custo = serializers.IntegerField(required=False, allow_null=True)
    observacoes = serializers.CharField(required=False, allow_blank=True, max_length=500)


class ConfiguracaoFinanceiraSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracaoFinanceira
        fields = '__all__'
        read_only_fields = ['id', 'criado_em', 'atualizado_em']


class AcaoCobrancaSerializer(serializers.ModelSerializer):
    titulo_numero = serializers.CharField(source='titulo.numero', read_only=True)
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    canal_label = serializers.CharField(source='get_canal_display', read_only=True)

    class Meta:
        model = AcaoCobranca
        fields = '__all__'
        read_only_fields = ['id', 'empresa', 'responsavel', 'criado_em']


class PoliticaAprovacaoPagamentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoliticaAprovacaoPagamento
        fields = '__all__'
        read_only_fields = ['id', 'criado_em', 'atualizado_em']


class AprovacaoPagamentoSerializer(serializers.ModelSerializer):
    titulo_numero = serializers.CharField(source='titulo.numero', read_only=True)
    titulo_descricao = serializers.CharField(source='titulo.descricao', read_only=True)
    fornecedor_nome = serializers.SerializerMethodField()
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    solicitado_por_nome = serializers.SerializerMethodField()
    decidido_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = AprovacaoPagamento
        fields = '__all__'
        read_only_fields = ['id', 'empresa', 'status', 'solicitado_por', 'decidido_por',
                            'decidido_em', 'criado_em', 'atualizado_em']

    def get_fornecedor_nome(self, obj):
        f = obj.titulo.fornecedor if obj.titulo_id else None
        return f.razao_social if f else ''

    def get_solicitado_por_nome(self, obj):
        u = obj.solicitado_por
        return (u.get_full_name() or u.username) if u else ''

    def get_decidido_por_nome(self, obj):
        u = obj.decidido_por
        return (u.get_full_name() or u.username) if u else ''


class ContratoFinanceiroSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    conta_nome = serializers.SerializerMethodField()

    class Meta:
        model = ContratoFinanceiro
        fields = '__all__'
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def get_conta_nome(self, obj):
        return obj.conta_financeira.nome if obj.conta_financeira_id else ''
