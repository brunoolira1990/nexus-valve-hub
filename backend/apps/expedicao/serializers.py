from __future__ import annotations

from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers

from apps.core.usuario_exibicao import resolver_nome_exibicao_usuario
from apps.expedicao.models import (
    AvisoClienteExpedicao,
    CanhotoEntrega,
    Expedicao,
    ExpedicaoEvento,
    ItemExpedicao,
    StatusExpedicao,
    TipoOperacaoExpedicao,
)
from apps.expedicao.services.expedicao_service import _nfe_autorizada, transicoes_permitidas_para
from apps.text_normalize import normalize_operational_fields


class ExpedicaoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(
        source='empresa.razao_social', read_only=True, default='',
    )
    cliente_nome = serializers.CharField(source='cliente.razao_social', read_only=True)
    fornecedor_nome = serializers.CharField(source='fornecedor.razao_social', read_only=True)
    transportadora_nome = serializers.CharField(source='transportadora.razao_social', read_only=True)
    pedido_venda_numero = serializers.CharField(source='pedido_venda.numero', read_only=True)
    pedido_compra_numero = serializers.CharField(source='pedido_compra.numero', read_only=True)
    faturamento_numero = serializers.CharField(source='faturamento.numero_faturamento', read_only=True)
    nfe_saida_numero = serializers.SerializerMethodField()
    nfe_saida_chave_acesso = serializers.SerializerMethodField()
    nfe_saida_status = serializers.SerializerMethodField()
    nfe_saida_autorizada = serializers.SerializerMethodField()
    nfe_saida_numeracao_volumes = serializers.SerializerMethodField()
    nfe_saida_modalidade_frete = serializers.SerializerMethodField()
    alocacao_atendimento_id_display = serializers.IntegerField(source='alocacao_atendimento_id', read_only=True)
    nfe_entrada_numero = serializers.CharField(source='nfe_entrada.numero', read_only=True)
    cte_entrada_numero = serializers.CharField(source='cte_entrada.numero', read_only=True)
    pedido_cliente_numero = serializers.SerializerMethodField()
    tipo_operacao_label = serializers.CharField(source='get_tipo_operacao_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    transicoes_permitidas = serializers.SerializerMethodField()
    criado_por_nome = serializers.SerializerMethodField()
    itens_total = serializers.SerializerMethodField()
    itens_conferidos = serializers.SerializerMethodField()
    itens_pendentes = serializers.SerializerMethodField()
    canhoto_registrado_por_nome = serializers.SerializerMethodField()
    canhoto_arquivo_nome = serializers.SerializerMethodField()
    canhoto_arquivo_url = serializers.SerializerMethodField()
    possui_canhoto = serializers.SerializerMethodField()
    em_atraso = serializers.SerializerMethodField()
    motorista_usuario_nome = serializers.SerializerMethodField()
    destino_tipo_label = serializers.CharField(
        source='get_destino_tipo_display', read_only=True, default='',
    )
    nfe_entregue_em = serializers.SerializerMethodField()

    class Meta:
        model = Expedicao
        fields = [
            'id',
            'codigo',
            'empresa',
            'empresa_nome',
            'tipo_operacao',
            'tipo_operacao_label',
            'status',
            'status_label',
            'transicoes_permitidas',
            'cliente',
            'cliente_nome',
            'fornecedor',
            'fornecedor_nome',
            'transportadora',
            'transportadora_nome',
            'motorista_nome',
            'motorista_documento',
            'telefone_motorista',
            'placa_veiculo',
            'motorista_usuario',
            'motorista_usuario_nome',
            'destino_tipo',
            'destino_tipo_label',
            'rota_data',
            'rota_ordem',
            'saiu_em',
            'chegou_em',
            'nfe_entregue_em',
            'volumes',
            'peso_bruto',
            'peso_liquido',
            'data_prevista_retirada',
            'data_prevista_entrega',
            'data_hora_retirada_real',
            'data_hora_entrega_real',
            'observacoes',
            'ocorrencia_descricao',
            'pedido_venda',
            'pedido_venda_numero',
            'pedido_compra',
            'pedido_compra_numero',
            'faturamento',
            'faturamento_numero',
            'nfe_saida',
            'nfe_saida_numero',
            'nfe_saida_chave_acesso',
            'nfe_saida_status',
            'nfe_saida_autorizada',
            'nfe_saida_numeracao_volumes',
            'nfe_saida_modalidade_frete',
            'alocacao_atendimento',
            'alocacao_atendimento_id_display',
            'nfe_entrada',
            'nfe_entrada_numero',
            'cte_entrada',
            'cte_entrada_numero',
            'pedido_cliente_numero',
            'itens_total',
            'itens_conferidos',
            'itens_pendentes',
            'recebedor_nome',
            'recebedor_documento',
            'canhoto_observacao',
            'canhoto_registrado_em',
            'canhoto_registrado_por',
            'canhoto_registrado_por_nome',
            'canhoto_arquivo_nome',
            'canhoto_arquivo_url',
            'possui_canhoto',
            'em_atraso',
            'criado_por',
            'criado_por_nome',
            'atualizado_por',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id',
            'codigo',
            'recebedor_nome',
            'recebedor_documento',
            'canhoto_observacao',
            'canhoto_registrado_em',
            'canhoto_registrado_por',
            'criado_por',
            'atualizado_por',
            'criado_em',
            'atualizado_em',
        ]

    def get_nfe_saida_numero(self, obj: Expedicao) -> str:
        if not obj.nfe_saida_id:
            return ''
        nf = obj.nfe_saida
        return str(getattr(nf, 'numero_nfe', None) or getattr(nf, 'numero', '') or nf.pk)

    def get_nfe_saida_chave_acesso(self, obj: Expedicao) -> str:
        if not obj.nfe_saida_id or not obj.nfe_saida:
            return ''
        return (getattr(obj.nfe_saida, 'chave_acesso', '') or '').strip()

    def get_nfe_saida_status(self, obj: Expedicao) -> str:
        if not obj.nfe_saida_id or not obj.nfe_saida:
            return ''
        nf = obj.nfe_saida
        return (getattr(nf, 'status_emissao_sefaz', '') or getattr(nf, 'status', '') or '').strip()

    def get_nfe_saida_autorizada(self, obj: Expedicao) -> bool:
        if not obj.nfe_saida_id or not obj.nfe_saida:
            return False
        return _nfe_autorizada(obj.nfe_saida)

    def get_nfe_saida_numeracao_volumes(self, obj: Expedicao) -> str:
        if not obj.nfe_saida_id or not obj.nfe_saida:
            return ''
        return (getattr(obj.nfe_saida, 'numeracao_volumes', '') or '').strip()

    def get_nfe_saida_modalidade_frete(self, obj: Expedicao) -> str:
        if not obj.nfe_saida_id or not obj.nfe_saida:
            return ''
        return (getattr(obj.nfe_saida, 'modalidade_frete', '') or '').strip()

    def get_criado_por_nome(self, obj: Expedicao) -> str:
        u = obj.criado_por
        if not u:
            return ''
        return (u.get_full_name() or u.username or '').strip()

    def get_transicoes_permitidas(self, obj: Expedicao) -> list[str]:
        return transicoes_permitidas_para(obj.status)

    def get_pedido_cliente_numero(self, obj: Expedicao) -> str:
        if obj.nfe_saida_id and obj.nfe_saida:
            val = (getattr(obj.nfe_saida, 'pedido_cliente_numero', '') or '').strip()
            if val:
                return val
        if obj.pedido_venda_id and obj.pedido_venda:
            val = (getattr(obj.pedido_venda, 'pedido_cliente_numero', '') or '').strip()
            if val:
                return val
        return ''

    def _contagem_itens(self, obj: Expedicao) -> tuple[int, int]:
        total = getattr(obj, '_itens_total', None)
        conferidos = getattr(obj, '_itens_conferidos', None)
        if total is not None and conferidos is not None:
            return int(total), int(conferidos)
        cache = getattr(obj, '_exp_itens_counts_cache', None)
        if cache is None:
            from django.db.models import Count, Q

            agg = obj.itens.aggregate(
                total=Count('id'),
                conferidos=Count('id', filter=Q(conferido=True)),
            )
            cache = (int(agg.get('total') or 0), int(agg.get('conferidos') or 0))
            obj._exp_itens_counts_cache = cache
        return cache

    def get_itens_total(self, obj: Expedicao) -> int:
        return self._contagem_itens(obj)[0]

    def get_itens_conferidos(self, obj: Expedicao) -> int:
        return self._contagem_itens(obj)[1]

    def get_itens_pendentes(self, obj: Expedicao) -> int:
        total, conferidos = self._contagem_itens(obj)
        return max(0, total - conferidos)

    def get_canhoto_registrado_por_nome(self, obj: Expedicao) -> str:
        u = obj.canhoto_registrado_por if obj.canhoto_registrado_por_id else None
        if not u:
            return ''
        return (u.get_full_name() or u.username or '').strip()

    def get_canhoto_arquivo_nome(self, obj: Expedicao) -> str:
        arq = getattr(obj, 'canhoto_arquivo', None)
        if not arq or not getattr(arq, 'name', ''):
            return ''
        return str(arq.name).rsplit('/', 1)[-1]

    def get_canhoto_arquivo_url(self, obj: Expedicao) -> str:
        arq = getattr(obj, 'canhoto_arquivo', None)
        if not arq or not getattr(arq, 'name', ''):
            return ''
        return f'/api/expedicoes/{obj.pk}/canhoto-arquivo/'

    def get_possui_canhoto(self, obj: Expedicao) -> bool:
        return bool(obj.canhoto_registrado_em or (obj.recebedor_nome or '').strip() or getattr(obj.canhoto_arquivo, 'name', ''))

    def get_em_atraso(self, obj: Expedicao) -> bool:
        prev = obj.data_prevista_entrega
        if not prev:
            return False
        if isinstance(prev, str):
            prev = parse_date(prev)
            if prev is None:
                return False
        if obj.status in (StatusExpedicao.ENTREGUE_CLIENTE, StatusExpedicao.CANCELADO):
            return False
        return prev < timezone.localdate()

    def get_motorista_usuario_nome(self, obj: Expedicao) -> str:
        if not obj.motorista_usuario_id:
            return ''
        return resolver_nome_exibicao_usuario(obj.motorista_usuario, None)

    def get_nfe_entregue_em(self, obj: Expedicao):
        if obj.nfe_saida_id and obj.nfe_saida.entregue_em:
            return obj.nfe_saida.entregue_em
        return None

    def validate(self, attrs):
        normalize_operational_fields(attrs, {'tipo_operacao', 'status', 'placa_veiculo'})
        status = attrs.get('status')
        if status and status not in StatusExpedicao.values:
            raise serializers.ValidationError({'status': 'Status inválido.'})
        tipo = attrs.get('tipo_operacao')
        if tipo and tipo not in TipoOperacaoExpedicao.values:
            raise serializers.ValidationError({'tipo_operacao': 'Tipo de operação inválido.'})
        return attrs


class ExpedicaoAlterarStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=StatusExpedicao.choices)
    ocorrencia_descricao = serializers.CharField(required=False, allow_blank=True, default='')


class ExpedicaoCancelarSerializer(serializers.Serializer):
    motivo = serializers.CharField(required=False, allow_blank=True, default='')


class ExpedicaoEventoSerializer(serializers.ModelSerializer):
    expedicao_id = serializers.IntegerField(read_only=True)
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    usuario_id = serializers.IntegerField(read_only=True, allow_null=True)
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = ExpedicaoEvento
        fields = (
            'id',
            'expedicao_id',
            'tipo',
            'tipo_label',
            'status_anterior',
            'status_novo',
            'descricao',
            'dados',
            'usuario_id',
            'usuario_nome',
            'criado_em',
        )
        read_only_fields = fields

    def get_usuario_nome(self, obj: ExpedicaoEvento) -> str:
        usuario = obj.usuario
        if not usuario:
            return ''
        cache = getattr(usuario, '_prefetched_objects_cache', None) or {}
        if 'colaborador_vinculado' in cache:
            colaboradores = list(cache['colaborador_vinculado'])
        else:
            colaboradores = list(usuario.colaborador_vinculado.order_by('-ativo', '-pk')[:1])
        colaborador = colaboradores[0] if colaboradores else None
        return resolver_nome_exibicao_usuario(usuario, colaborador)


class ItemExpedicaoSerializer(serializers.ModelSerializer):
    expedicao_id = serializers.IntegerField(read_only=True)
    conferido_por_id = serializers.IntegerField(read_only=True, allow_null=True)
    conferido_por_nome = serializers.SerializerMethodField()
    motorista_conferido_por_id = serializers.IntegerField(read_only=True, allow_null=True)
    motorista_conferido_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = ItemExpedicao
        fields = (
            'id',
            'expedicao_id',
            'produto',
            'item_nf_saida',
            'item_pedido_venda',
            'item_pedido_compra',
            'alocacao_atendimento',
            'codigo_produto',
            'descricao',
            'unidade',
            'lote_corrida',
            'pedido_cliente_numero',
            'pedido_cliente_item',
            'quantidade_prevista',
            'quantidade_separada',
            'conferido',
            'conferido_em',
            'conferido_por_id',
            'conferido_por_nome',
            'motorista_conferido_em',
            'motorista_conferido_por_id',
            'motorista_conferido_por_nome',
            'divergencia_separacao_motivo',
            'quantidade_motorista',
            'motorista_conferido',
            'motorista_conferido_em',
            'motorista_conferido_por_id',
            'motorista_conferido_por_nome',
            'divergencia_motorista_motivo',
            'observacao',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'expedicao_id',
            'item_nf_saida',
            'item_pedido_venda',
            'item_pedido_compra',
            'alocacao_atendimento',
            'pedido_cliente_numero',
            'pedido_cliente_item',
            'conferido_em',
            'conferido_por_id',
            'conferido_por_nome',
            'criado_em',
            'atualizado_em',
        )

    def get_motorista_conferido_por_nome(self, obj: ItemExpedicao) -> str:
        usuario = obj.motorista_conferido_por
        if not usuario:
            return ''
        return usuario.get_full_name() or usuario.username

    def get_conferido_por_nome(self, obj: ItemExpedicao) -> str:
        usuario = obj.conferido_por
        if not usuario:
            return ''
        cache = getattr(usuario, '_prefetched_objects_cache', None) or {}
        if 'colaborador_vinculado' in cache:
            colaboradores = list(cache['colaborador_vinculado'])
        else:
            colaboradores = list(usuario.colaborador_vinculado.order_by('-ativo', '-pk')[:1])
        colaborador = colaboradores[0] if colaboradores else None
        return resolver_nome_exibicao_usuario(usuario, colaborador)


class ExpedicaoCarregarItensSerializer(serializers.Serializer):
    origem = serializers.ChoiceField(
        choices=['auto', 'nfe_saida', 'pedido_venda', 'pedido_compra', 'alocacao_atendimento'],
        required=False,
        default='auto',
    )
    substituir = serializers.BooleanField(required=False, default=False)


class ExpedicaoRegistrarCanhotoSerializer(serializers.Serializer):
    recebedor_nome = serializers.CharField(max_length=120)
    recebedor_documento = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')
    canhoto_observacao = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    data_hora_entrega_real = serializers.DateTimeField(required=False, allow_null=True, default=None)
    marcar_entregue = serializers.BooleanField(required=False, default=False)


class CanhotoEntregaSerializer(serializers.ModelSerializer):
    """Canhoto digital (Onda 2, Módulo 5)."""

    status_label = serializers.CharField(source='get_status_display', read_only=True)
    cliente_nome = serializers.CharField(source='cliente.razao_social', read_only=True, default='')
    pedido_venda_numero = serializers.CharField(source='pedido_venda.numero', read_only=True, default='')
    faturamento_numero = serializers.CharField(
        source='faturamento.numero_faturamento', read_only=True, default='',
    )
    nfe_saida_numero = serializers.CharField(source='nfe_saida.numero', read_only=True, default='')
    expedicao_codigo = serializers.CharField(source='expedicao.codigo', read_only=True, default='')
    arquivo_nome = serializers.SerializerMethodField()
    arquivo_url = serializers.SerializerMethodField()
    registrado_por_nome = serializers.SerializerMethodField()
    metodo_label = serializers.CharField(source='get_metodo_display', read_only=True)
    local_tipo_label = serializers.CharField(
        source='get_local_tipo_display', read_only=True, default='',
    )
    assinatura_url = serializers.SerializerMethodField()
    foto_url = serializers.SerializerMethodField()

    class Meta:
        model = CanhotoEntrega
        fields = [
            'id', 'empresa', 'expedicao', 'expedicao_codigo', 'cliente', 'cliente_nome',
            'pedido_venda', 'pedido_venda_numero', 'faturamento', 'faturamento_numero',
            'nfe_saida', 'nfe_saida_numero', 'status', 'status_label',
            'recebedor_nome', 'recebedor_documento', 'data_hora_entrega',
            'observacao', 'arquivo', 'arquivo_nome', 'arquivo_url',
            'metodo', 'metodo_label', 'local_tipo', 'local_tipo_label',
            'assinatura_url', 'foto_url', 'latitude', 'longitude',
            'registrado_por', 'registrado_por_nome', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['id', 'registrado_por', 'criado_em', 'atualizado_em']

    def get_arquivo_nome(self, obj: CanhotoEntrega) -> str:
        if obj.arquivo and obj.arquivo.name:
            return obj.arquivo.name.rsplit('/', 1)[-1]
        return ''

    def get_arquivo_url(self, obj: CanhotoEntrega) -> str:
        if obj.arquivo and obj.arquivo.name:
            return f'/api/canhotos/{obj.pk}/arquivo/'
        return ''

    def get_assinatura_url(self, obj: CanhotoEntrega) -> str:
        if obj.assinatura and obj.assinatura.name:
            return f'/api/canhotos/{obj.pk}/assinatura/'
        return ''

    def get_foto_url(self, obj: CanhotoEntrega) -> str:
        if obj.foto and obj.foto.name:
            return f'/api/canhotos/{obj.pk}/foto/'
        return ''

    def get_registrado_por_nome(self, obj: CanhotoEntrega) -> str:
        usuario = obj.registrado_por
        if not usuario:
            return ''
        return resolver_nome_exibicao_usuario(usuario, None)

    def validate(self, attrs):
        status_valor = attrs.get('status', getattr(self.instance, 'status', None))
        recebedor = attrs.get(
            'recebedor_nome', getattr(self.instance, 'recebedor_nome', ''),
        ) or ''
        if status_valor == 'RECEBIDO' and not str(recebedor).strip():
            raise serializers.ValidationError(
                {'recebedor_nome': 'Informe quem recebeu a entrega.'},
            )
        arquivo = attrs.get('arquivo')
        if arquivo is not None:
            nome = str(getattr(arquivo, 'name', '') or '').lower()
            ext = f".{nome.rsplit('.', 1)[-1]}" if '.' in nome else ''
            if ext not in {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}:
                raise serializers.ValidationError(
                    {'arquivo': 'Formato inválido. Use PDF, PNG, JPG ou WEBP.'},
                )
            if int(getattr(arquivo, 'size', 0) or 0) > 10 * 1024 * 1024:
                raise serializers.ValidationError(
                    {'arquivo': 'O arquivo excede o limite de 10 MB.'},
                )
        return attrs


class AvisoClienteExpedicaoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    canal_label = serializers.CharField(source='get_canal_display', read_only=True)
    registrado_por_nome = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = AvisoClienteExpedicao
        fields = (
            'id', 'expedicao', 'cliente', 'tipo', 'tipo_label', 'canal',
            'canal_label', 'destinatario', 'mensagem', 'registrado_por',
            'registrado_por_nome', 'criado_em',
        )
        read_only_fields = ('id', 'expedicao', 'cliente', 'registrado_por', 'criado_em')

    def get_registrado_por_nome(self, obj) -> str:
        return resolver_nome_exibicao_usuario(obj.registrado_por, None) if obj.registrado_por else ''
