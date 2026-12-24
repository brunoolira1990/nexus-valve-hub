from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone
from rest_framework import serializers

from apps.cadastros.models import Cliente, Colaborador, Empresa
from apps.cadastros.utils import normalizar_cnpj
from apps.core.usuario_exibicao import resolver_nome_exibicao_usuario
from apps.comercial.models import Proposta
from apps.produtos.models import Produto

from .models import (
    Atividade,
    ConversaoCrmComercial,
    HistoricoLead,
    HistoricoOportunidade,
    ItemOportunidade,
    Lead,
    Oportunidade,
    StakeholderOportunidade,
)


def _validar_empresa_do_request(serializer, empresa):
    """RBAC M2: empresa informada no corpo precisa ser permitida ao usuário."""
    if empresa is None:
        return
    request = serializer.context.get('request')
    user = getattr(request, 'user', None) if request is not None else None
    if user is None or not getattr(user, 'is_authenticated', False):
        return
    from apps.core.rbac import empresas_permitidas_ids

    permitidas = empresas_permitidas_ids(user)
    if permitidas is not None and empresa.pk not in permitidas:
        raise serializers.ValidationError(
            {'empresa_id': 'Você não tem acesso à empresa informada.'}
        )


class AtividadeSerializer(serializers.ModelSerializer):
    responsavel_id = serializers.PrimaryKeyRelatedField(
        source='responsavel',
        queryset=Colaborador.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    lead_id = serializers.PrimaryKeyRelatedField(
        source='lead',
        queryset=Lead.objects.all(),
        allow_null=True,
        required=False,
    )
    oportunidade_id = serializers.PrimaryKeyRelatedField(
        source='oportunidade',
        queryset=Oportunidade.objects.select_related('lead').all(),
        allow_null=True,
        required=False,
    )
    proposta_id = serializers.PrimaryKeyRelatedField(
        source='proposta',
        queryset=Proposta.objects.select_related('oportunidade', 'cliente').all(),
        allow_null=True,
        required=False,
    )
    empresa_id = serializers.PrimaryKeyRelatedField(
        source='empresa',
        queryset=Empresa.objects.all(),
        allow_null=True,
        required=False,
    )
    responsavel_nome = serializers.SerializerMethodField()
    lead_nome = serializers.SerializerMethodField()
    oportunidade_titulo = serializers.SerializerMethodField()
    proposta_numero = serializers.SerializerMethodField()
    proposta_cliente_nome = serializers.SerializerMethodField()

    class Meta:
        model = Atividade
        fields = (
            'id',
            'titulo',
            'tipo',
            'status',
            'lead_id',
            'lead_nome',
            'oportunidade_id',
            'oportunidade_titulo',
            'proposta_id',
            'proposta_numero',
            'proposta_cliente_nome',
            'empresa_id',
            'responsavel_id',
            'responsavel_nome',
            'descricao',
            'agendada_para',
            'concluida_em',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'lead_nome',
            'oportunidade_titulo',
            'proposta_numero',
            'proposta_cliente_nome',
            'responsavel_nome',
            'criado_em',
            'atualizado_em',
        )

    def validate(self, attrs):
        instance = self.instance
        lead = attrs.get('lead', instance.lead if instance else None)
        oportunidade = attrs.get('oportunidade', instance.oportunidade if instance else None)
        proposta = attrs.get('proposta', instance.proposta if instance else None)
        _validar_empresa_do_request(
            self, attrs.get('empresa', instance.empresa if instance else None),
        )
        status = attrs.get('status', instance.status if instance else Atividade.Status.PENDENTE)
        titulo = attrs.get('titulo', instance.titulo if instance else '')
        errors = {}
        if not str(titulo or '').strip():
            errors['titulo'] = 'Informe o título da atividade.'
        if not lead and not oportunidade and not proposta:
            errors['lead_id'] = 'Informe um lead, uma oportunidade ou uma proposta para a atividade.'
        if lead and oportunidade and oportunidade.lead_id and oportunidade.lead_id != lead.id:
            errors['oportunidade_id'] = 'A oportunidade deve pertencer ao lead informado.'
        if (
            proposta and oportunidade
            and proposta.oportunidade_id
            and proposta.oportunidade_id != oportunidade.id
        ):
            errors['proposta_id'] = 'A proposta deve pertencer à oportunidade informada.'
        if errors:
            raise serializers.ValidationError(errors)
        if status == Atividade.Status.CONCLUIDA and not attrs.get('concluida_em') and not getattr(instance, 'concluida_em', None):
            from django.utils import timezone

            attrs['concluida_em'] = timezone.now()
        if status != Atividade.Status.CONCLUIDA and 'status' in attrs:
            attrs['concluida_em'] = None
        # Follow-up de proposta herda oportunidade/lead/empresa da proposta.
        if proposta is not None:
            if not oportunidade and proposta.oportunidade_id:
                attrs['oportunidade'] = proposta.oportunidade
                oportunidade = proposta.oportunidade
            if not lead and oportunidade is not None and oportunidade.lead_id:
                attrs['lead'] = oportunidade.lead
            if not attrs.get('empresa') and not getattr(instance, 'empresa_id', None):
                attrs['empresa'] = proposta.empresa_emitente
        return attrs

    def get_responsavel_nome(self, obj):
        return obj.responsavel.nome if obj.responsavel else ''

    def get_lead_nome(self, obj):
        return obj.lead.nome if obj.lead else ''

    def get_oportunidade_titulo(self, obj):
        return obj.oportunidade.titulo if obj.oportunidade else ''

    def get_proposta_numero(self, obj):
        return obj.proposta.numero if obj.proposta_id and obj.proposta else ''

    def get_proposta_cliente_nome(self, obj):
        if obj.proposta_id and obj.proposta:
            if obj.proposta.cliente_id and obj.proposta.cliente:
                return obj.proposta.cliente.razao_social
            return obj.proposta.cliente_avulso_nome or ''
        return ''


class HistoricoLeadSerializer(serializers.ModelSerializer):
    lead_id = serializers.IntegerField(source='lead.id', read_only=True)
    lead_nome = serializers.SerializerMethodField()
    atividade_id = serializers.IntegerField(source='atividade.id', read_only=True)
    realizado_por_id = serializers.IntegerField(source='realizado_por.id', read_only=True)
    realizado_por_nome = serializers.SerializerMethodField()

    class Meta:
        model = HistoricoLead
        fields = (
            'id',
            'lead_id',
            'lead_nome',
            'evento',
            'titulo',
            'descricao',
            'atividade_id',
            'realizado_por_id',
            'realizado_por_nome',
            'dados',
            'criado_em',
        )
        read_only_fields = fields

    def get_lead_nome(self, obj):
        return obj.lead.nome if obj.lead else ''

    def get_realizado_por_nome(self, obj):
        return obj.realizado_por.nome if obj.realizado_por else ''


class HistoricoOportunidadeSerializer(serializers.ModelSerializer):
    oportunidade_id = serializers.IntegerField(read_only=True)
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    usuario_id = serializers.IntegerField(read_only=True, allow_null=True)
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = HistoricoOportunidade
        fields = (
            'id',
            'oportunidade_id',
            'tipo',
            'tipo_label',
            'titulo',
            'descricao',
            'usuario_id',
            'usuario_nome',
            'dados',
            'criado_em',
        )
        read_only_fields = fields

    def get_usuario_nome(self, obj):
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


class NotaOportunidadeCreateSerializer(serializers.Serializer):
    titulo = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    descricao = serializers.CharField(max_length=5000)

    def validate_titulo(self, value):
        return (value or '').strip()

    def validate_descricao(self, value):
        limpa = (value or '').strip()
        if not limpa:
            raise serializers.ValidationError('Informe o conteúdo da nota.')
        return limpa


class ItemOportunidadeSerializer(serializers.ModelSerializer):
    oportunidade_id = serializers.IntegerField(read_only=True)
    produto_id = serializers.PrimaryKeyRelatedField(
        source='produto',
        queryset=Produto.objects.all(),
        allow_null=True,
        required=False,
    )
    produto_codigo = serializers.SerializerMethodField()
    produto_descricao = serializers.SerializerMethodField()
    produto_unidade = serializers.SerializerMethodField()
    produto_ncm = serializers.SerializerMethodField()
    valor_total_estimado = serializers.SerializerMethodField()

    class Meta:
        model = ItemOportunidade
        fields = (
            'id',
            'oportunidade_id',
            'produto_id',
            'produto_codigo',
            'produto_descricao',
            'produto_unidade',
            'produto_ncm',
            'descricao_tecnica',
            'quantidade',
            'valor_unitario_estimado',
            'valor_total_estimado',
            'observacao_tecnica',
            'ordem',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'oportunidade_id',
            'produto_codigo',
            'produto_descricao',
            'produto_unidade',
            'produto_ncm',
            'valor_total_estimado',
            'criado_em',
            'atualizado_em',
        )

    def validate(self, attrs):
        instance = self.instance
        produto = attrs.get('produto', instance.produto if instance else None)
        descricao_tecnica = attrs.get(
            'descricao_tecnica',
            instance.descricao_tecnica if instance else '',
        )
        descricao_limpa = (descricao_tecnica or '').strip()
        if not descricao_limpa and produto is not None:
            descricao_limpa = (getattr(produto, 'descricao', '') or '').strip()[:255]
        attrs['descricao_tecnica'] = descricao_limpa

        if 'observacao_tecnica' in attrs:
            attrs['observacao_tecnica'] = (attrs.get('observacao_tecnica') or '').strip()

        quantidade = attrs.get('quantidade', instance.quantidade if instance else Decimal('1.000'))
        valor_unitario = attrs.get(
            'valor_unitario_estimado',
            instance.valor_unitario_estimado if instance else Decimal('0.00'),
        )
        errors = {}
        if produto is None and not descricao_limpa:
            errors['descricao_tecnica'] = 'Informe um produto ou uma descrição técnica para o item.'
        if quantidade is None or quantidade <= 0:
            errors['quantidade'] = 'A quantidade deve ser maior que zero.'
        if valor_unitario is None or valor_unitario < 0:
            errors['valor_unitario_estimado'] = 'O valor unitário estimado não pode ser negativo.'
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def get_produto_codigo(self, obj):
        return obj.produto.codigo_completo if obj.produto_id and obj.produto else ''

    def get_produto_descricao(self, obj):
        return obj.produto.descricao if obj.produto_id and obj.produto else ''

    def get_produto_unidade(self, obj):
        return obj.produto.unidade if obj.produto_id and obj.produto else ''

    def get_produto_ncm(self, obj):
        return obj.produto.ncm if obj.produto_id and obj.produto else ''

    def get_valor_total_estimado(self, obj):
        return float(obj.valor_total_estimado)


class StakeholderOportunidadeSerializer(serializers.ModelSerializer):
    oportunidade_id = serializers.IntegerField(read_only=True)
    papel_label = serializers.CharField(source='get_papel_display', read_only=True)

    class Meta:
        model = StakeholderOportunidade
        fields = (
            'id',
            'oportunidade_id',
            'nome',
            'cargo',
            'papel',
            'papel_label',
            'email',
            'telefone',
            'principal',
            'observacoes',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'oportunidade_id',
            'papel_label',
            'criado_em',
            'atualizado_em',
        )

    def validate(self, attrs):
        instance = self.instance
        nome = attrs.get('nome', instance.nome if instance else '')
        nome_limpo = (nome or '').strip()
        if not nome_limpo:
            raise serializers.ValidationError({'nome': 'Informe o nome do stakeholder/contato.'})
        attrs['nome'] = nome_limpo
        for field in ('cargo', 'email', 'telefone', 'observacoes'):
            if field in attrs:
                attrs[field] = (attrs.get(field) or '').strip()
        return attrs


class LeadSerializer(serializers.ModelSerializer):
    responsavel_id = serializers.PrimaryKeyRelatedField(
        source='responsavel',
        queryset=Colaborador.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    cliente_id = serializers.PrimaryKeyRelatedField(
        source='cliente',
        queryset=Cliente.objects.all(),
        allow_null=True,
        required=False,
    )
    empresa_id = serializers.PrimaryKeyRelatedField(
        source='empresa',
        queryset=Empresa.objects.all(),
        allow_null=True,
        required=False,
    )
    responsavel_nome = serializers.SerializerMethodField()
    cliente_nome = serializers.SerializerMethodField()
    oportunidades_count = serializers.SerializerMethodField()
    oportunidades_resumo = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        fields = (
            'id',
            'external_id',
            'nome',
            'cnpj',
            'nome_contato',
            'email',
            'telefone',
            'cidade',
            'uf',
            'produto_interesse',
            'pagina_origem',
            'utm_source',
            'utm_medium',
            'utm_campaign',
            'utm_content',
            'utm_term',
            'origem',
            'status',
            'responsavel_id',
            'responsavel_nome',
            'cliente_id',
            'cliente_nome',
            'empresa_id',
            'observacoes',
            'oportunidades_count',
            'oportunidades_resumo',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'external_id',
            'responsavel_nome',
            'cliente_nome',
            'oportunidades_count',
            'oportunidades_resumo',
            'criado_em',
            'atualizado_em',
        )

    def validate(self, attrs):
        _validar_empresa_do_request(
            self, attrs.get('empresa', self.instance.empresa if self.instance else None),
        )
        return attrs

    def validate_cnpj(self, value):
        return normalizar_cnpj(value or '')

    def validate_uf(self, value):
        return (value or '').strip().upper()

    def get_responsavel_nome(self, obj):
        return obj.responsavel.nome if obj.responsavel else ''

    def get_cliente_nome(self, obj):
        return obj.cliente.razao_social if obj.cliente else ''

    def _oportunidades_ordenadas(self, obj):
        if not obj.pk:
            return []
        return sorted(obj.oportunidades.all(), key=lambda opp: opp.pk, reverse=True)

    def get_oportunidades_count(self, obj):
        return len(self._oportunidades_ordenadas(obj))

    def get_oportunidades_resumo(self, obj):
        return [
            {
                'id': opp.pk,
                'titulo': opp.titulo,
                'status': opp.status,
                'etapa': opp.etapa,
                'valor_estimado': str(opp.valor_estimado or '0.00'),
                'probabilidade': opp.probabilidade,
            }
            for opp in self._oportunidades_ordenadas(obj)
        ]


class OportunidadeSerializer(serializers.ModelSerializer):
    responsavel_id = serializers.PrimaryKeyRelatedField(
        source='responsavel',
        queryset=Colaborador.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    cliente_id = serializers.PrimaryKeyRelatedField(
        source='cliente',
        queryset=Cliente.objects.all(),
        allow_null=True,
        required=False,
    )
    lead_id = serializers.PrimaryKeyRelatedField(
        source='lead',
        queryset=Lead.objects.all(),
        allow_null=True,
        required=False,
    )
    empresa_id = serializers.PrimaryKeyRelatedField(
        source='empresa',
        queryset=Empresa.objects.all(),
        allow_null=True,
        required=False,
    )
    origem_label = serializers.SerializerMethodField()
    responsavel_nome = serializers.SerializerMethodField()
    cliente_nome = serializers.SerializerMethodField()
    lead_nome = serializers.SerializerMethodField()
    lead_uf = serializers.SerializerMethodField()
    lead_cliente_id = serializers.SerializerMethodField()
    lead_cliente_nome = serializers.SerializerMethodField()
    vendedor_sugerido_id = serializers.SerializerMethodField()
    vendedor_sugerido_nome = serializers.SerializerMethodField()
    propostas_count = serializers.SerializerMethodField()
    propostas_resumo = serializers.SerializerMethodField()
    pedidos_venda_resumo = serializers.SerializerMethodField()
    itens_escopo = serializers.SerializerMethodField()
    itens_escopo_count = serializers.SerializerMethodField()
    valor_escopo_estimado = serializers.SerializerMethodField()
    stakeholders = serializers.SerializerMethodField()
    stakeholders_count = serializers.SerializerMethodField()
    ultima_movimentacao_em = serializers.SerializerMethodField()
    dias_sem_movimentacao = serializers.SerializerMethodField()
    estagnada = serializers.SerializerMethodField()

    class Meta:
        model = Oportunidade
        fields = (
            'id',
            'titulo',
            'status',
            'etapa',
            'lead_id',
            'lead_nome',
            'lead_uf',
            'lead_cliente_id',
            'lead_cliente_nome',
            'cliente_id',
            'cliente_nome',
            'responsavel_id',
            'responsavel_nome',
            'empresa_id',
            'origem',
            'origem_label',
            'vendedor_sugerido_id',
            'vendedor_sugerido_nome',
            'valor_estimado',
            'probabilidade',
            'previsao_fechamento',
            'proxima_acao',
            'motivo_perda',
            'observacoes',
            'propostas_count',
            'propostas_resumo',
            'pedidos_venda_resumo',
            'itens_escopo',
            'itens_escopo_count',
            'valor_escopo_estimado',
            'stakeholders',
            'stakeholders_count',
            'ultima_movimentacao_em',
            'dias_sem_movimentacao',
            'estagnada',
            'criado_em',
            'atualizado_em',
        )
        read_only_fields = (
            'id',
            'lead_nome',
            'lead_uf',
            'lead_cliente_id',
            'lead_cliente_nome',
            'cliente_nome',
            'responsavel_nome',
            'origem_label',
            'vendedor_sugerido_id',
            'vendedor_sugerido_nome',
            'propostas_count',
            'propostas_resumo',
            'pedidos_venda_resumo',
            'itens_escopo',
            'itens_escopo_count',
            'valor_escopo_estimado',
            'stakeholders',
            'stakeholders_count',
            'ultima_movimentacao_em',
            'dias_sem_movimentacao',
            'estagnada',
            'criado_em',
            'atualizado_em',
        )

    def validate(self, attrs):
        instance = self.instance
        lead = attrs.get('lead', instance.lead if instance else None)
        cliente = attrs.get('cliente', instance.cliente if instance else None)
        status = attrs.get('status', instance.status if instance else Oportunidade.Status.ABERTA)
        motivo_perda = attrs.get('motivo_perda', instance.motivo_perda if instance else '')
        errors = {}
        if not lead and not cliente:
            errors['cliente_id'] = 'Informe um cliente ou um lead para a oportunidade.'
        if status == Oportunidade.Status.PERDIDA and not (motivo_perda or '').strip():
            errors['motivo_perda'] = 'Informe o motivo da perda.'
        if errors:
            raise serializers.ValidationError(errors)
        _validar_empresa_do_request(
            self, attrs.get('empresa', instance.empresa if instance else None),
        )
        # Origem: snapshot do lead quando não informada (M8).
        origem_atual = attrs.get('origem', instance.origem if instance else '')
        if not origem_atual and lead is not None:
            attrs['origem'] = lead.origem or ''
        if not attrs.get('empresa') and not getattr(instance, 'empresa_id', None) and lead is not None and lead.empresa_id:
            attrs['empresa'] = lead.empresa
        return attrs

    def get_origem_label(self, obj):
        origem = obj.origem_efetiva
        return dict(Lead.Origem.choices).get(origem, '') if origem else ''

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['origem'] = instance.origem_efetiva
        return data

    def get_responsavel_nome(self, obj):
        return obj.responsavel.nome if obj.responsavel else ''

    def get_cliente_nome(self, obj):
        return obj.cliente.razao_social if obj.cliente else ''

    def get_lead_nome(self, obj):
        return obj.lead.nome if obj.lead else ''

    def get_lead_uf(self, obj):
        return (obj.lead.uf or '').strip().upper() if obj.lead else ''

    def get_lead_cliente_id(self, obj):
        return obj.lead.cliente_id if obj.lead else None

    def get_lead_cliente_nome(self, obj):
        if obj.lead and obj.lead.cliente_id and obj.lead.cliente:
            return obj.lead.cliente.razao_social
        return ''

    def _vendedor_sugerido(self, obj):
        if not obj.responsavel_id or not obj.responsavel:
            return None
        ativos = [v for v in obj.responsavel.vendedores.all() if v.ativo]
        if not ativos:
            return None
        return sorted(ativos, key=lambda v: v.pk)[0]

    def get_vendedor_sugerido_id(self, obj):
        vendedor = self._vendedor_sugerido(obj)
        return vendedor.pk if vendedor else None

    def get_vendedor_sugerido_nome(self, obj):
        vendedor = self._vendedor_sugerido(obj)
        return vendedor.nome if vendedor else ''

    def _propostas_ordenadas(self, obj):
        if not obj.pk:
            return []
        return sorted(obj.propostas.all(), key=lambda p: (p.data, p.pk), reverse=True)

    def get_propostas_count(self, obj):
        return len(self._propostas_ordenadas(obj))

    def get_propostas_resumo(self, obj):
        resumo = []
        for proposta in self._propostas_ordenadas(obj):
            pedidos = sorted(proposta.pedidos_gerados.all(), key=lambda pv: pv.pk)
            resumo.append(
                {
                    'id': proposta.pk,
                    'numero': proposta.numero,
                    'status': proposta.status,
                    'data': proposta.data.isoformat() if proposta.data else None,
                    'valor_total': float(proposta.valor_total or 0),
                    'pedidos_gerados_resumo': [
                        {
                            'id': pedido.pk,
                            'numero': pedido.numero,
                            'status': pedido.status,
                            'valor_total': float(pedido.valor_total or 0),
                        }
                        for pedido in pedidos
                    ],
                },
            )
        return resumo

    def get_pedidos_venda_resumo(self, obj):
        pedidos_por_id = {}
        for proposta in self._propostas_ordenadas(obj):
            for pedido in proposta.pedidos_gerados.all():
                if pedido.pk in pedidos_por_id:
                    continue
                pedidos_por_id[pedido.pk] = {
                    'id': pedido.pk,
                    'numero': pedido.numero,
                    'status': pedido.status,
                    'data': pedido.data.isoformat() if pedido.data else None,
                    'valor_total': float(pedido.valor_total or 0),
                    'proposta_id': proposta.pk,
                    'proposta_numero': proposta.numero,
                }
        return [pedidos_por_id[pid] for pid in sorted(pedidos_por_id)]

    def _itens_escopo_ordenados(self, obj):
        if not obj.pk:
            return []
        cache = getattr(obj, '_prefetched_objects_cache', None) or {}
        if 'itens_escopo' not in cache:
            return []
        return sorted(cache['itens_escopo'], key=lambda it: (it.ordem, it.pk))

    def get_itens_escopo(self, obj):
        return ItemOportunidadeSerializer(self._itens_escopo_ordenados(obj), many=True).data

    def get_itens_escopo_count(self, obj):
        return len(self._itens_escopo_ordenados(obj))

    def get_valor_escopo_estimado(self, obj):
        total = sum(
            (it.valor_total_estimado for it in self._itens_escopo_ordenados(obj)),
            Decimal('0.00'),
        )
        return float(total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

    def _stakeholders_ordenados(self, obj):
        if not obj.pk:
            return []
        cache = getattr(obj, '_prefetched_objects_cache', None) or {}
        if 'stakeholders' not in cache:
            return []
        return sorted(cache['stakeholders'], key=lambda st: (not st.principal, (st.nome or '').lower(), st.pk))

    def get_stakeholders(self, obj):
        return StakeholderOportunidadeSerializer(self._stakeholders_ordenados(obj), many=True).data

    def get_stakeholders_count(self, obj):
        return len(self._stakeholders_ordenados(obj))

    def _dias_estagnacao_limite(self) -> int:
        request = self.context.get('request')
        raw = request.query_params.get('dias_estagnacao') if request is not None else None
        try:
            valor = int(str(raw).strip())
            if 1 <= valor <= 365:
                return valor
        except (TypeError, ValueError):
            pass
        return 14

    def _ultima_movimentacao(self, obj):
        candidatos = [getattr(obj, 'atualizado_em', None)]
        if hasattr(obj, 'ultima_atividade_em') and obj.ultima_atividade_em:
            candidatos.append(obj.ultima_atividade_em)
        if hasattr(obj, 'ultimo_historico_em') and obj.ultimo_historico_em:
            candidatos.append(obj.ultimo_historico_em)
        validos = [dt for dt in candidatos if dt is not None]
        return max(validos) if validos else None

    def get_ultima_movimentacao_em(self, obj):
        dt = self._ultima_movimentacao(obj)
        return dt.isoformat() if dt else None

    def get_dias_sem_movimentacao(self, obj):
        dt = self._ultima_movimentacao(obj)
        if not dt:
            return 0
        delta = timezone.now() - dt
        return max(0, delta.days)

    def get_estagnada(self, obj):
        if obj.status != Oportunidade.Status.ABERTA:
            return False
        return self.get_dias_sem_movimentacao(obj) >= self._dias_estagnacao_limite()


class ConversaoCrmComercialSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    origem_lead_label = serializers.SerializerMethodField()
    lead_nome = serializers.SerializerMethodField()
    oportunidade_titulo = serializers.SerializerMethodField()
    proposta_numero = serializers.SerializerMethodField()
    pedido_venda_numero = serializers.SerializerMethodField()
    usuario_nome = serializers.SerializerMethodField()

    class Meta:
        model = ConversaoCrmComercial
        fields = (
            'id', 'tipo', 'tipo_label', 'empresa_id', 'lead_id', 'lead_nome',
            'oportunidade_id', 'oportunidade_titulo', 'proposta_id',
            'proposta_numero', 'pedido_venda_id', 'pedido_venda_numero',
            'origem_lead', 'origem_lead_label', 'usuario_id', 'usuario_nome',
            'valor', 'dados', 'criado_em',
        )
        read_only_fields = fields

    def get_origem_lead_label(self, obj):
        return obj.get_origem_lead_display() if obj.origem_lead else ''

    def get_lead_nome(self, obj):
        return obj.lead.nome if obj.lead_id and obj.lead else ''

    def get_oportunidade_titulo(self, obj):
        return obj.oportunidade.titulo if obj.oportunidade_id and obj.oportunidade else ''

    def get_proposta_numero(self, obj):
        return obj.proposta.numero if obj.proposta_id and obj.proposta else ''

    def get_pedido_venda_numero(self, obj):
        return obj.pedido_venda.numero if obj.pedido_venda_id and obj.pedido_venda else ''

    def get_usuario_nome(self, obj):
        if obj.usuario_id and obj.usuario:
            return obj.usuario.get_full_name().strip() or getattr(obj.usuario, 'username', '')
        return ''


class SiteLeadCaptureSerializer(serializers.Serializer):
    external_id = serializers.CharField(max_length=64)
    nome = serializers.CharField(max_length=160)
    empresa = serializers.CharField(max_length=255, required=False, allow_blank=True)
    email = serializers.EmailField()
    telefone = serializers.CharField(max_length=64, required=False, allow_blank=True)
    assunto = serializers.CharField(max_length=255)
    mensagem = serializers.CharField(max_length=10000, min_length=10)
    produto_interesse = serializers.CharField(max_length=255, required=False, allow_blank=True)
    pagina_origem = serializers.CharField(max_length=500, required=False, allow_blank=True)
    utm_source = serializers.CharField(max_length=120, required=False, allow_blank=True)
    utm_medium = serializers.CharField(max_length=120, required=False, allow_blank=True)
    utm_campaign = serializers.CharField(max_length=255, required=False, allow_blank=True)
    utm_content = serializers.CharField(max_length=255, required=False, allow_blank=True)
    utm_term = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate(self, attrs):
        for field in ('external_id', 'nome', 'assunto', 'mensagem'):
            attrs[field] = attrs[field].strip()
        if not attrs['external_id']:
            raise serializers.ValidationError({'external_id': 'Identificador da submissão é obrigatório.'})
        if not attrs['nome']:
            raise serializers.ValidationError({'nome': 'Nome do contato é obrigatório.'})
        if not attrs['assunto']:
            raise serializers.ValidationError({'assunto': 'Assunto é obrigatório.'})
        if len(attrs['mensagem']) < 10:
            raise serializers.ValidationError({'mensagem': 'Mensagem deve ter pelo menos 10 caracteres.'})
        return attrs
