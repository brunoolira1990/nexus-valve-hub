from decimal import Decimal

from django.db import IntegrityError, models, transaction
from rest_framework import serializers

from apps.produtos.codigo_produto import (
    DescricaoExcedeLimiteXProdError,
    analisar_limite_descricao_xprod,
    codigo_interno_valido,
    corrigir_ortografia_descricao_molde,
    familia_usa_molde_manometro_legado,
    montar_codigo_interno,
    montar_complemento_descricao_sugerido,
    montar_descricao_sugerida,
    montar_dimensoes_efetivas_produto,
    polegadas_efetivas_produto,
    validar_limite_descricao_xprod,
)
from apps.produtos.dimensional_regra import (
    comprimento_mm_efetivo,
    familia_espigao_x_flange_nps,
    requisitos_efetivos_produto,
    tipo_medida_esperado_por_campo,
    validar_campos_obrigatorios_produto_interno,
    validar_tipo_dimensional_x_regra,
)
from apps.produtos.familia_regra import aplicar_flags_derivadas_no_dict
from apps.produtos.familia_codigo import (
    FamiliaCodigoConfigError,
    FamiliaCodigoEsgotadoError,
    reservar_codigo_figura,
    validar_codigo_manual_contra_politica,
)
from apps.produtos.manometro_sku import (
    MENSAGEM_ALTERACAO_ESTRUTURAL,
    familia_e_manometro,
    montar_codigo_base_manometro,
    proximo_codigo_manometro_sugerido,
)
from apps.produtos.familia_duplicidade import (
    buscar_familia_duplicada_descricao_modelo,
    chave_descricao_duplicidade_familia,
    garantir_unicidade_descricao_modelo_na_tx,
    payload_erro_duplicidade_descricao_modelo,
)
from apps.produtos.conversao_medidas import ConversaoErro, converter_quantidade_produto
from apps.produtos.polegadas import aliases_for_polegada, normalize_polegada_label, parse_polegada_to_decimal
from apps.produtos.precos_praticados import (
    ultimo_preco_compra_produto,
    ultimo_preco_venda_produto,
)
from apps.produtos.estoque_atual import estoque_atual_produto
from apps.text_normalize import normalize_operational_fields, to_operational_upper
from apps.auditoria.servico import (
    registrar_familia,
    registrar_produto,
    snapshot_familia,
    snapshot_produto,
    usuario_do_contexto,
)
from apps.produtos.descricao_norm import normalizar_descricao_produto
from apps.produtos.material import (
    material_canonico_de_entrada,
    material_label_de_valor,
)
from apps.produtos.rotulos import nome_familia_produto, rotulo_de_choices, rotulo_polegada
from apps.produtos.models import (
    FamiliaProdutoPolegadaPermitida,
    FamiliaProdutoRoscaConexaoPermitida,
    FamiliaProdutoSchedulePermitido,
    FamiliaProduto,
    Material,
    Ncm,
    Polegada,
    Produto,
    RoscaConexao,
    ScheduleEspessura,
)


def _material_resumo(material: Material | None) -> dict | None:
    if material is None:
        return None
    return {
        'id': material.id,
        'codigo': material.codigo,
        'nome': material.nome,
        'nome_curto': material.nome_curto,
        'categoria': material.categoria,
        'norma_astm': material.norma_astm,
        'ncm_sugerido': material.ncm_sugerido,
    }


def _msg_polegada_tipo_incompativel(esperado: str) -> str:
    return f'Use uma polegada da tabela oficial com tipo {esperado} neste campo.'


def _familia_resumo(familia: FamiliaProduto | None) -> dict | None:
    if familia is None:
        return None
    return {
        'id': familia.id,
        'codigo_figura': familia.codigo_figura,
        'descricao_base': familia.descricao_base,
        'nome': nome_familia_produto(familia),
    }


def _familia_completa(familia: FamiliaProduto | None) -> dict | None:
    """Resumo + a família inteira, para a ficha que espelha os cards da Edição.

    Só no retrieve: os cards 'Padrões da Família/Figura', 'Requisitos da Família/Figura',
    'Polegadas de referência' e 'Qualidade' dependem de requisitos_produto, tipo_dimensional,
    material_vedacao e unidades da família, que não cabem no payload da listagem.
    """
    if familia is None:
        return None
    data = dict(FamiliaProdutoSerializer(familia).data)
    data.update(_familia_resumo(familia) or {})
    return data


def _rosca_resumo(rosca: RoscaConexao | None) -> dict | None:
    if rosca is None:
        return None
    return {'id': rosca.id, 'codigo': rosca.codigo, 'descricao': rosca.descricao}


def _schedule_resumo(schedule: ScheduleEspessura | None) -> dict | None:
    if schedule is None:
        return None
    return {
        'id': schedule.id,
        'codigo_schedule': schedule.codigo_schedule,
        'codigo': schedule.codigo,
        'descricao': schedule.descricao,
    }


def _polegada_resumo(polegada: Polegada | None) -> dict | None:
    if polegada is None:
        return None
    return {
        'id': polegada.id,
        'codigo': polegada.codigo,
        'codigo_oficial': polegada.codigo_oficial,
        'descricao': polegada.descricao,
        'tipo_medida': polegada.tipo_medida,
        'nome': rotulo_polegada(polegada),
    }


def _material_nome_produto(produto: Produto) -> str | None:
    """Nome exibido: catálogo (FK) > rótulo do texto legado > texto cru."""
    if produto.material_ref_id and produto.material_ref:
        return produto.material_ref.nome
    bruto = (produto.material or '').strip()
    if not bruto:
        return None
    return material_label_de_valor(bruto) or bruto


def _decimal_from_dim(raw):
    if raw in (None, ''):
        return None
    if isinstance(raw, str):
        raw = raw.strip().replace(',', '.')
    try:
        return Decimal(str(raw))
    except Exception:
        return None


_AUSENTE = object()


def _preco_praticado(produto: Produto, campo: str, consultor) -> float | None:
    """O queryset anota o preço; instância fora dele (create/PATCH, painel) consulta sob demanda."""
    valor = getattr(produto, campo, _AUSENTE)
    if valor is _AUSENTE:
        valor = consultor(produto.pk)
    return None if valor is None else float(valor)


def _validar_dimensional_materiais(familia: FamiliaProduto, dims: dict) -> dict[str, str]:
    td = familia.tipo_dimensional
    errs: dict[str, str] = {}
    reqs: dict[str, list[str]] = {
        FamiliaProduto.TipoDimensional.CHAPA_MM: ['espessura_mm', 'largura_mm', 'comprimento_mm'],
        FamiliaProduto.TipoDimensional.CHAPA_FURO_MM: ['furo_mm', 'espessura_mm', 'largura_mm', 'comprimento_mm'],
        FamiliaProduto.TipoDimensional.METALON_MM: ['altura_mm', 'largura_mm', 'espessura_mm'],
        FamiliaProduto.TipoDimensional.PERFIL_RETANGULAR_MM: ['altura_mm', 'largura_mm', 'espessura_mm'],
        FamiliaProduto.TipoDimensional.BARRA_CHATA_MM: ['largura_mm', 'espessura_mm'],
        FamiliaProduto.TipoDimensional.CANTONEIRA_MM: ['aba_mm', 'espessura_mm'],
    }
    labels = {
        'furo_mm': 'Informe o Furo em mm.',
        'espessura_mm': 'Informe a Espessura em mm.',
        'largura_mm': 'Informe a Largura em mm.',
        'comprimento_mm': 'Informe o Comprimento em mm.',
        'altura_mm': 'Informe a Altura em mm.',
        'aba_mm': 'Informe a Aba em mm.',
    }
    for key in reqs.get(td, []):
        if _decimal_from_dim((dims or {}).get(key)) is None:
            errs[f'dimensoes_json.{key}'] = labels[key]
    if td == FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA:
        if not (dims or {}).get('aba_polegada_ref_id'):
            errs['dim_aba_polegada_ref_id'] = 'Informe a Aba em polegada.'
        if not (dims or {}).get('espessura_polegada_ref_id'):
            errs['dim_espessura_polegada_ref_id'] = 'Informe a Espessura em polegada.'
    if td == FamiliaProduto.TipoDimensional.DIMENSIONAL_LIVRE_CONTROLADO:
        codigo = to_operational_upper(str((dims or {}).get('dimensao_codigo') or '').strip())
        desc = to_operational_upper(str((dims or {}).get('dimensao_descricao') or '').strip())
        if not codigo:
            errs['dimensao_codigo'] = 'Informe o código dimensional.'
        elif not all(c.isalnum() or c in {'_', '-', '.', 'X', 'P'} for c in codigo):
            errs['dimensao_codigo'] = 'Use apenas letras, números, X, P, ponto, hífen ou underscore.'
        if not desc:
            errs['dimensao_descricao'] = 'Informe a descrição dimensional.'
    return errs


def _validar_e_montar_interno_produto(
    familia: FamiliaProduto,
    *,
    rosca: RoscaConexao | None,
    schedule: ScheduleEspessura | None,
    schedule_sec: ScheduleEspessura | None,
    pp: Polegada | None,
    ps: Polegada | None,
    dim_aba_pol: Polegada | None,
    dim_esp_pol: Polegada | None,
    od_mm: Decimal | None,
    esp_mm: Decimal | None,
    comp_in: Decimal | None,
    id_mm: Decimal | None,
    mostrador_mm: Decimal | None,
    dimensoes_json: dict | None,
    dim_espessura_mm: Decimal | None,
    dim_largura_mm: Decimal | None,
    dim_comprimento_mm: Decimal | None,
    dim_altura_mm: Decimal | None,
    dim_furo_mm: Decimal | None,
    dim_aba_mm: Decimal | None,
    dimensao_codigo: str | None,
    dimensao_descricao: str | None,
    escala: str | None,
    unidade_escala: str | None,
    fluido: str | None,
    colunas_manometro_mandam: bool = True,
) -> dict:
    """Helper compartilhado entre ProdutoSerializer e PreviewCodigoSerializer.

    Normaliza reduções mm (maior × menor), mescla todas as dimensões efetivas,
    resolve polegadas de CANTONEIRA_POLEGADA, valida obrigatoriedade/proibição/tipos
    e monta o código interno canônico.
    """
    req = requisitos_efetivos_produto(familia)
    td_f = familia.tipo_dimensional
    trocou_reducao = False
    if (
        td_f in (FamiliaProduto.TipoDimensional.DN_MM_REDUCAO, FamiliaProduto.TipoDimensional.OD_MM_REDUCAO)
        and od_mm is not None
        and esp_mm is not None
        and od_mm != esp_mm
    ):
        a, b = (od_mm, esp_mm) if od_mm >= esp_mm else (esp_mm, od_mm)
        trocou_reducao = a != od_mm or b != esp_mm
        od_mm, esp_mm = a, b

    dimensoes_efetivas = montar_dimensoes_efetivas_produto(
        dimensoes_json=dimensoes_json,
        dim_espessura_mm=dim_espessura_mm,
        dim_largura_mm=dim_largura_mm,
        dim_comprimento_mm=dim_comprimento_mm,
        dim_altura_mm=dim_altura_mm,
        dim_furo_mm=dim_furo_mm,
        dim_aba_mm=dim_aba_mm,
        dim_aba_polegada_ref=dim_aba_pol,
        dim_espessura_polegada_ref=dim_esp_pol,
        dimensao_codigo=dimensao_codigo,
        dimensao_descricao=dimensao_descricao,
        escala=escala,
        unidade_escala=unidade_escala,
        fluido=fluido,
        colunas_manometro_mandam=colunas_manometro_mandam,
    )
    pp_eff, ps_eff = polegadas_efetivas_produto(
        familia,
        polegada_principal=pp,
        polegada_secundaria=ps,
        dim_aba_polegada=dim_aba_pol,
        dim_espessura_polegada=dim_esp_pol,
    )
    if td_f == FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA:
        if pp_eff is not None and not dimensoes_efetivas.get('aba_polegada_ref_id'):
            dimensoes_efetivas['aba_polegada_ref_id'] = pp_eff.id
        if ps_eff is not None and not dimensoes_efetivas.get('espessura_polegada_ref_id'):
            dimensoes_efetivas['espessura_polegada_ref_id'] = ps_eff.id

    comp_resolved = comprimento_mm_efetivo(comprimento_mm=comp_in, familia=familia)

    ferr = validar_campos_obrigatorios_produto_interno(
        familia,
        rosca=rosca,
        schedule=schedule,
        schedule_secundario=schedule_sec,
        polegada_principal=pp_eff,
        polegada_secundaria=ps_eff,
        od_mm=od_mm,
        espessura_mm=esp_mm,
        comprimento_mm_resolvido=comp_resolved,
        diametro_interno_mm=id_mm,
        diametro_mostrador_mm=mostrador_mm,
        dimensoes=dimensoes_efetivas,
    )
    if ferr:
        raise serializers.ValidationError({k: [v] for k, v in ferr.items()})
    ferr_dim = _validar_dimensional_materiais(familia, dimensoes_efetivas)
    if ferr_dim:
        raise serializers.ValidationError({k: [v] for k, v in ferr_dim.items()})

    if not req['usa_rosca_conexao'] and rosca is not None:
        raise serializers.ValidationError({'rosca_conexao_id': 'Esta família não utiliza rosca / conexão.'})
    if not req['usa_schedule'] and schedule is not None:
        raise serializers.ValidationError({'schedule_ref_id': 'Esta família não utiliza schedule (OD não é NPS/SCH).'})
    if not req['usa_schedule_secundario'] and schedule_sec is not None:
        raise serializers.ValidationError({'schedule_secundario_ref_id': 'Esta família não utiliza schedule secundário.'})
    if not req['usa_polegada_principal'] and pp is not None:
        raise serializers.ValidationError({'polegada_principal_ref_id': 'Esta família não utiliza esta medida como polegada principal.'})
    if not req['usa_polegada_secundaria'] and ps is not None:
        raise serializers.ValidationError({'polegada_secundaria_ref_id': 'Esta família não utiliza polegada secundária.'})
    if not req['exige_od_mm'] and od_mm is not None:
        raise serializers.ValidationError({'od_mm': 'Esta família não utiliza OD em mm no produto.'})
    if not req['exige_espessura_mm'] and esp_mm is not None:
        raise serializers.ValidationError({'espessura_mm': 'Esta família não utiliza espessura em mm no produto.'})
    if not req['exige_comprimento_mm'] and comp_in is not None:
        raise serializers.ValidationError({'comprimento_mm': 'Esta família não utiliza comprimento em mm no produto.'})
    if not req['exige_diametro_interno_mm'] and id_mm is not None:
        raise serializers.ValidationError({'diametro_interno_mm': 'Esta família não utiliza diâmetro interno (ID) em mm no produto.'})
    if not req['exige_diametro_mostrador_mm'] and mostrador_mm is not None:
        raise serializers.ValidationError({'diametro_mostrador_mm': 'Esta família não utiliza diâmetro do mostrador em mm no produto.'})

    expected_types = tipo_medida_esperado_por_campo(familia)
    eh_cantoneira_pol = td_f == FamiliaProduto.TipoDimensional.CANTONEIRA_POLEGADA
    if pp_eff is not None:
        expected_principal = expected_types.get('polegada_principal_ref_id')
        if expected_principal and pp_eff.tipo_medida != expected_principal:
            if familia_espigao_x_flange_nps(familia):
                msg = 'Informe a medida do espigão.'
            elif expected_principal == Polegada.TipoMedida.OD:
                msg = _msg_polegada_tipo_incompativel('OD')
            else:
                msg = _msg_polegada_tipo_incompativel('NPS')
            campo_err = 'dim_aba_polegada_ref' if eh_cantoneira_pol and dim_aba_pol is not None else 'polegada_principal_ref_id'
            raise serializers.ValidationError({campo_err: msg})
    if ps_eff is not None:
        expected_sec = expected_types.get('polegada_secundaria_ref_id')
        if expected_sec and ps_eff.tipo_medida != expected_sec:
            if familia_espigao_x_flange_nps(familia):
                msg = 'Informe a medida da flange.'
            elif td_f == FamiliaProduto.TipoDimensional.OD_POLEGADA_X_ROSCA:
                msg = 'Informe a medida da rosca.'
            elif expected_sec == Polegada.TipoMedida.OD:
                msg = _msg_polegada_tipo_incompativel('OD')
            else:
                msg = _msg_polegada_tipo_incompativel('NPS')
            campo_err = 'dim_espessura_polegada_ref' if eh_cantoneira_pol and dim_esp_pol is not None else 'polegada_secundaria_ref_id'
            raise serializers.ValidationError({campo_err: msg})

    codigo = montar_codigo_interno(
        familia,
        rosca=rosca,
        schedule=schedule,
        schedule_secundario=schedule_sec,
        polegada_principal=pp_eff,
        polegada_secundaria=ps_eff,
        od_mm=od_mm,
        espessura_mm=esp_mm,
        comprimento_mm=comp_resolved,
        diametro_interno_mm=id_mm,
        diametro_mostrador_mm=mostrador_mm,
        dimensoes=dimensoes_efetivas,
    )
    return {
        'codigo': codigo,
        'req': req,
        'od_mm': od_mm,
        'espessura_mm': esp_mm,
        'comp_resolved': comp_resolved,
        'pp_eff': pp_eff,
        'ps_eff': ps_eff,
        'dimensoes_efetivas': dimensoes_efetivas,
        'trocou_reducao': trocou_reducao,
    }


class NcmSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ncm
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        normalize_operational_fields(attrs, {'codigo', 'descricao'})
        return attrs


class PolegadaSerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Polegada
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        normalize_operational_fields(attrs, {'codigo', 'codigo_oficial', 'descricao', 'origem', 'observacoes', 'tipo_medida'})
        desc = attrs.get('descricao', getattr(self.instance, 'descricao', ''))
        normalized_desc = normalize_polegada_label(desc)
        if normalized_desc:
            attrs['descricao'] = normalized_desc
        valor_decimal = attrs.get('valor_decimal', getattr(self.instance, 'valor_decimal', None))
        if not valor_decimal:
            parsed = parse_polegada_to_decimal(attrs.get('descricao', ''))
            if parsed is not None:
                attrs['valor_decimal'] = parsed
                valor_decimal = parsed
        if valor_decimal and not attrs.get('valor_mm'):
            attrs['valor_mm'] = (valor_decimal * Decimal('25.4')).quantize(Decimal('0.001'))
        if valor_decimal and attrs.get('valor_mm') and attrs['valor_mm'] > Decimal('2540'):
            raise serializers.ValidationError({'valor_mm': 'Medida acima do limite operacional de 100".'})
        if not attrs.get('aliases'):
            mm = attrs.get('valor_mm') or getattr(self.instance, 'valor_mm', Decimal('0'))
            attrs['aliases'] = aliases_for_polegada(attrs.get('descricao', ''), valor_decimal or Decimal('0'), mm)
        if not attrs.get('codigo_oficial'):
            attrs['codigo_oficial'] = attrs.get('codigo') or getattr(self.instance, 'codigo', '')
        if not attrs.get('codigo'):
            attrs['codigo'] = attrs.get('codigo_oficial')
        return attrs

    def get_label(self, obj: Polegada):
        return rotulo_polegada(obj)


class RoscaConexaoSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoscaConexao
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        normalize_operational_fields(attrs, {'codigo', 'descricao', 'observacao'})
        return attrs


class ScheduleEspessuraSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleEspessura
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        normalize_operational_fields(attrs, {'codigo_schedule', 'codigo', 'descricao', 'aplicacao', 'observacoes'})
        if not attrs.get('codigo_schedule'):
            attrs['codigo_schedule'] = attrs.get('codigo') or getattr(self.instance, 'codigo_schedule', '')
        if not attrs.get('codigo'):
            attrs['codigo'] = attrs.get('codigo_schedule') or getattr(self.instance, 'codigo_schedule', '')
        return attrs


class FamiliaProdutoSerializer(serializers.ModelSerializer):
    """
    Contrato de criação (modo_codigo não é persistido):
    - modo_codigo=AUTOMATICO: gera NNNN; código enviado é ignorado.
    - modo_codigo=MANUAL: exige codigo_figura; não altera o contador.
    - modo_codigo ausente: fallback AUTOMATICO (compatível com a UI atual).
      Se codigo_figura vier preenchido sem modo_codigo → erro explícito
      (não interpreta silenciosamente o código como automático nem como manual).
    """

    MODO_CODIGO_AUTOMATICO = 'AUTOMATICO'
    MODO_CODIGO_MANUAL = 'MANUAL'
    MSG_CODIGO_DUPLICADO = 'Já existe uma Família/Figura com este código.'
    MSG_CODIGO_MANUAL_OBRIGATORIO = 'Informe o código da Família/Figura.'
    MSG_MODO_COM_CODIGO = (
        'Informe modo_codigo=MANUAL para cadastrar com o código informado, '
        'ou omita codigo_figura para gerar automaticamente (modo_codigo=AUTOMATICO).'
    )

    ncm_padrao_id = serializers.PrimaryKeyRelatedField(
        queryset=Ncm.objects.all(),
        source='ncm_padrao',
        allow_null=True,
        required=False,
    )
    ncm_padrao_info = serializers.SerializerMethodField(read_only=True)
    material_base_ref_detalhes = serializers.SerializerMethodField(read_only=True)
    polegadas_permitidas = serializers.SerializerMethodField(read_only=True)
    roscas_permitidas = serializers.SerializerMethodField(read_only=True)
    schedules_permitidos = serializers.SerializerMethodField(read_only=True)
    rosca_padrao_id = serializers.SerializerMethodField(read_only=True)
    schedule_padrao_id = serializers.SerializerMethodField(read_only=True)
    # Decisão de cadastro apenas — não é campo do model.
    modo_codigo = serializers.ChoiceField(
        choices=[('AUTOMATICO', 'AUTOMATICO'), ('MANUAL', 'MANUAL')],
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = FamiliaProduto
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Garante que o DRF ChoiceField use sempre as choices atuais do model (evita lista defasada em reload).
        tr = self.fields.get('tipo_regra_codigo')
        if tr is not None and hasattr(tr, 'choices'):
            tr.choices = FamiliaProduto.TipoRegraCodigo.choices
        td = self.fields.get('tipo_dimensional')
        if td is not None and hasattr(td, 'choices'):
            td.choices = FamiliaProduto.TipoDimensional.choices
        if self.instance is None:
            codigo = self.fields.get('codigo_figura')
            if codigo is not None:
                codigo.required = False
                codigo.allow_blank = True
                # Unicidade tratada em validate()/create() com mensagem amigável.
                codigo.validators = [
                    v
                    for v in getattr(codigo, 'validators', [])
                    if not v.__class__.__name__.endswith('UniqueValidator')
                ]

    def to_internal_value(self, data):
        if hasattr(data, 'copy') and hasattr(data, 'get'):
            data = data.copy()
            tr = data.get('tipo_regra_codigo')
            if isinstance(tr, str):
                data['tipo_regra_codigo'] = tr.strip()
            modo = data.get('modo_codigo')
            if isinstance(modo, str):
                data['modo_codigo'] = modo.strip().upper()
        return super().to_internal_value(data)

    def validate(self, attrs):
        inst = self.instance
        normalize_operational_fields(
            attrs,
            {
                'codigo_figura',
                'descricao_base',
                'ncm_padrao',
                'unidade_padrao',
                'material_base',
                'pressao_base',
                'norma_base',
                'conexao_base',
                'tipo_fisico',
                'tipo_controle_unidade',
                'unidade_estoque_padrao',
                'unidade_venda_padrao',
                'unidade_compra_padrao',
                'unidade_fiscal_padrao',
                'observacoes_conversao',
                'tipo_dimensional',
                'categoria_produto',
            },
        )
        if attrs.get('descricao_base'):
            # Persistido e comparado com a mesma chave operacional.
            attrs['descricao_base'] = chave_descricao_duplicidade_familia(attrs['descricao_base'])
        if 'complemento_descricao_padrao' in attrs and attrs['complemento_descricao_padrao']:
            attrs['complemento_descricao_padrao'] = corrigir_ortografia_descricao_molde(
                attrs['complemento_descricao_padrao'],
            )[:500]

        tipo = attrs.get('tipo_regra_codigo')
        if tipo is None and inst is not None:
            tipo = inst.tipo_regra_codigo
        if tipo is None:
            tipo = FamiliaProduto.TipoRegraCodigo.BASE_POLEGADA
            attrs['tipo_regra_codigo'] = tipo
        aplicar_flags_derivadas_no_dict(attrs, tipo)

        td = attrs.get('tipo_dimensional')
        if td is None and inst is not None:
            td = inst.tipo_dimensional
        if td is None:
            td = FamiliaProduto.TipoDimensional.SIMPLES
            attrs['tipo_dimensional'] = td

        msg = validar_tipo_dimensional_x_regra(tipo_dimensional=td, tipo_regra_codigo=tipo)
        if msg:
            raise serializers.ValidationError({'tipo_dimensional': msg})
        if attrs.get('controla_composicao_fisica'):
            tipo_comp = (
                (attrs.get('tipo_composicao_fisica') or getattr(inst, 'tipo_composicao_fisica', '') or '')
                .strip()
                .upper()
            ) or FamiliaProduto.TipoComposicaoFisica.BARRA_M
            unidade_base = 'KG' if tipo_comp == FamiliaProduto.TipoComposicaoFisica.PECA_KG else 'M'
            unidade_est = (
                (attrs.get('unidade_estoque_padrao') or getattr(inst, 'unidade_estoque_padrao', '') or '')
                .strip()
                .upper()
            )
            if unidade_est and unidade_est != unidade_base:
                raise serializers.ValidationError(
                    {
                        'unidade_estoque_padrao': (
                            f'Composição física {tipo_comp} exige unidade de estoque {unidade_base}.'
                        ),
                    },
                )
            if not unidade_est:
                attrs['unidade_estoque_padrao'] = unidade_base
            if tipo_comp == FamiliaProduto.TipoComposicaoFisica.BARRA_M:
                attrs['usa_conversao_dimensional'] = True

        if self.instance is None:
            modo = attrs.get('modo_codigo')
            codigo_bruto = attrs.get('codigo_figura')
            codigo_enviado = (str(codigo_bruto).strip() if codigo_bruto is not None else '')
            if modo is None:
                if codigo_enviado:
                    raise serializers.ValidationError({'modo_codigo': self.MSG_MODO_COM_CODIGO})
                attrs['modo_codigo'] = self.MODO_CODIGO_AUTOMATICO
            elif modo == self.MODO_CODIGO_MANUAL:
                if not codigo_enviado:
                    raise serializers.ValidationError({'codigo_figura': self.MSG_CODIGO_MANUAL_OBRIGATORIO})
                if any(ord(ch) < 32 for ch in codigo_enviado):
                    raise serializers.ValidationError(
                        {
                            'codigo_figura': (
                                'O código da Família/Figura não pode conter '
                                'caracteres de controle ou quebras de linha.'
                            ),
                        },
                    )
                if len(codigo_enviado) > 32:
                    raise serializers.ValidationError(
                        {'codigo_figura': 'O código da Família/Figura deve ter no máximo 32 caracteres.'},
                    )
                # Normalização operacional: strip + upper (não é salvamento byte a byte).
                # Sem acrescentar/remover OD, STD ou outros complementos.
                attrs['codigo_figura'] = codigo_enviado
                if FamiliaProduto.objects.filter(codigo_figura=codigo_enviado).exists():
                    raise serializers.ValidationError({'codigo_figura': self.MSG_CODIGO_DUPLICADO})
                erro_politica = validar_codigo_manual_contra_politica(
                    codigo_enviado,
                    tipo_regra_codigo=tipo,
                )
                if erro_politica:
                    raise serializers.ValidationError({'codigo_figura': erro_politica})
            else:
                # AUTOMATICO: valor enviado de codigo_figura será descartado em create().
                attrs.pop('codigo_figura', None)
        else:
            attrs.pop('modo_codigo', None)

        # Duplicidade descrição+modelo: antes de reservar código automático (create).
        desc_eff = attrs.get('descricao_base')
        if desc_eff is None and inst is not None:
            desc_eff = inst.descricao_base
        tipo_eff = attrs.get('tipo_regra_codigo')
        if tipo_eff is None and inst is not None:
            tipo_eff = inst.tipo_regra_codigo
        if desc_eff:
            existente = buscar_familia_duplicada_descricao_modelo(
                descricao_base=desc_eff,
                tipo_regra_codigo=tipo_eff,
                excluir_id=inst.pk if inst is not None else None,
            )
            if existente is not None:
                raise serializers.ValidationError(payload_erro_duplicidade_descricao_modelo(existente))

        return attrs

    def get_ncm_padrao_info(self, obj: FamiliaProduto):
        if not obj.ncm_padrao_id:
            return None
        return {
            'id': obj.ncm_padrao_id,
            'codigo': obj.ncm_padrao.codigo,
            'descricao': obj.ncm_padrao.descricao,
        }

    def get_material_base_ref_detalhes(self, obj: FamiliaProduto):
        return _material_resumo(obj.material_base_ref)

    def get_polegadas_permitidas(self, obj: FamiliaProduto):
        # Itera sobre `.all()` para aproveitar `prefetch_related('polegadas_permitidas__polegada')`
        # sem disparar N+1 por família.
        return [
            {
                'permitida_id': rel.id,
                'id': rel.polegada_id,
                'polegada_id': rel.polegada_id,
                'codigo': rel.polegada.codigo,
                'descricao': rel.polegada.descricao,
                'tipo_medida': rel.polegada.tipo_medida,
                'tipo': rel.tipo,
            }
            for rel in obj.polegadas_permitidas.all()
            if rel.ativo
        ]

    def get_roscas_permitidas(self, obj: FamiliaProduto):
        return [
            {
                'id': rel.rosca_conexao_id,
                'codigo': rel.rosca_conexao.codigo,
                'descricao': rel.rosca_conexao.descricao,
                'padrao_da_familia': rel.padrao_da_familia,
            }
            for rel in obj.roscas_permitidas.all()
            if rel.ativo
        ]

    def get_schedules_permitidos(self, obj: FamiliaProduto):
        return [
            {
                'permitido_id': rel.id,
                'id': rel.schedule_id,
                'schedule_id': rel.schedule_id,
                'codigo_schedule': rel.schedule.codigo_schedule,
                'codigo': rel.schedule.codigo,
                'descricao': rel.schedule.descricao,
                'aplicacao': rel.schedule.aplicacao,
                'padrao_da_familia': rel.padrao_da_familia,
            }
            for rel in obj.schedules_permitidos.all()
            if rel.ativo
        ]

    def get_rosca_padrao_id(self, obj: FamiliaProduto):
        for rel in obj.roscas_permitidas.all():
            if rel.ativo and rel.padrao_da_familia:
                return rel.rosca_conexao_id
        return None

    def get_schedule_padrao_id(self, obj: FamiliaProduto):
        for rel in obj.schedules_permitidos.all():
            if rel.ativo and rel.padrao_da_familia:
                return rel.schedule_id
        return None

    def get_requisitos_produto(self, obj: FamiliaProduto):
        return requisitos_efetivos_produto(obj)

    def create(self, validated_data):
        usuario = usuario_do_contexto(self)
        modo = validated_data.pop('modo_codigo', self.MODO_CODIGO_AUTOMATICO) or self.MODO_CODIGO_AUTOMATICO
        with transaction.atomic():
            # Lock + recheck sob a mesma TX do INSERT/reserva (evita corrida).
            garantir_unicidade_descricao_modelo_na_tx(
                descricao_base=validated_data.get('descricao_base'),
                tipo_regra_codigo=validated_data.get('tipo_regra_codigo'),
                excluir_id=None,
            )
            if modo == self.MODO_CODIGO_MANUAL:
                codigo = (validated_data.get('codigo_figura') or '').strip()
                if not codigo:
                    raise serializers.ValidationError({'codigo_figura': self.MSG_CODIGO_MANUAL_OBRIGATORIO})
                validated_data['codigo_figura'] = codigo
                try:
                    # Savepoint: IntegrityError no PG não derruba a TX externa.
                    with transaction.atomic():
                        familia = super().create(validated_data)
                except IntegrityError as exc:
                    raise serializers.ValidationError({'codigo_figura': self.MSG_CODIGO_DUPLICADO}) from exc
                registrar_familia(
                    usuario=usuario,
                    familia=familia,
                    operacao='CREATE',
                    estado_anterior={},
                    estado_posterior=snapshot_familia(familia),
                )
                return familia

            # AUTOMATICO — só reserva depois do lock/recheck (perdedor não consome código).
            validated_data.pop('codigo_figura', None)
            ultimo_erro: Exception | None = None
            for _ in range(3):
                try:
                    # Cada tentativa em savepoint: retry após colisão de codigo_figura.
                    with transaction.atomic():
                        dados = dict(validated_data)
                        dados['codigo_figura'] = reservar_codigo_figura()
                        familia = super().create(dados)
                except (FamiliaCodigoEsgotadoError, FamiliaCodigoConfigError) as exc:
                    raise serializers.ValidationError({'codigo_figura': str(exc)}) from exc
                except IntegrityError as exc:
                    ultimo_erro = exc
                    continue
                registrar_familia(
                    usuario=usuario,
                    familia=familia,
                    operacao='CREATE',
                    estado_anterior={},
                    estado_posterior=snapshot_familia(familia),
                )
                return familia
            raise serializers.ValidationError({'codigo_figura': self.MSG_CODIGO_DUPLICADO}) from ultimo_erro

    def update(self, instance, validated_data):
        usuario = usuario_do_contexto(self)
        validated_data.pop('codigo_figura', None)
        validated_data.pop('modo_codigo', None)
        antes = snapshot_familia(instance)
        with transaction.atomic():
            desc_eff = validated_data.get('descricao_base', instance.descricao_base)
            tipo_eff = validated_data.get('tipo_regra_codigo', instance.tipo_regra_codigo)
            if desc_eff:
                # Bloqueia o par de destino (e a origem se diferente), em ordem determinística.
                garantir_unicidade_descricao_modelo_na_tx(
                    descricao_base=desc_eff,
                    tipo_regra_codigo=tipo_eff,
                    excluir_id=instance.pk,
                    descricao_origem=instance.descricao_base,
                    tipo_regra_origem=instance.tipo_regra_codigo,
                )
            familia = super().update(instance, validated_data)
            registrar_familia(
                usuario=usuario,
                familia=familia,
                operacao='UPDATE',
                estado_anterior=antes,
                estado_posterior=snapshot_familia(familia),
            )
            return familia

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['ncm_padrao'] = instance.ncm_padrao_id
        data['ncm_padrao_id'] = instance.ncm_padrao_id
        data['ncm_padrao_info'] = self.get_ncm_padrao_info(instance)
        data['requisitos_produto'] = self.get_requisitos_produto(instance)
        return data


class FamiliaProdutoPolegadaPermitidaSerializer(serializers.ModelSerializer):
    class Meta:
        model = FamiliaProdutoPolegadaPermitida
        fields = '__all__'

    def validate(self, attrs):
        attrs = super().validate(attrs)
        familia = attrs.get('familia') or getattr(self.instance, 'familia', None)
        polegada = attrs.get('polegada') or getattr(self.instance, 'polegada', None)
        tipo = attrs.get('tipo') or (getattr(self.instance, 'tipo', None) if self.instance else None)
        if not familia or not polegada or not tipo:
            return attrs
        expected = tipo_medida_esperado_por_campo(familia)
        exp_p = expected.get('polegada_principal_ref_id')
        exp_s = expected.get('polegada_secundaria_ref_id')
        pm = polegada.tipo_medida or Polegada.TipoMedida.NPS
        if tipo in ('principal', 'ambas') and exp_p and pm != exp_p:
            raise serializers.ValidationError(
                {
                    'polegada': (
                        f'Para esta família a medida principal deve ser {exp_p}; '
                        f'a polegada selecionada está como {pm}.'
                    ),
                },
            )
        if tipo in ('secundaria', 'ambas') and exp_s and pm != exp_s:
            raise serializers.ValidationError(
                {
                    'polegada': (
                        f'Para esta família a medida secundária deve ser {exp_s}; '
                        f'a polegada selecionada está como {pm}.'
                    ),
                },
            )
        if tipo == 'ambas' and exp_p and exp_s and exp_p != exp_s:
            raise serializers.ValidationError(
                {
                    'tipo': (
                        'Para este tipo dimensional use cadastros separados (principal e secundária) '
                        'ou apenas polegadas compatíveis com ambos os campos.'
                    ),
                },
            )
        return attrs


class FamiliaProdutoRoscaConexaoPermitidaSerializer(serializers.ModelSerializer):
    class Meta:
        model = FamiliaProdutoRoscaConexaoPermitida
        fields = '__all__'


class FamiliaProdutoSchedulePermitidoSerializer(serializers.ModelSerializer):
    class Meta:
        model = FamiliaProdutoSchedulePermitido
        fields = '__all__'


def carregar_mapa_ncm_por_codigo(produtos) -> dict[str, Ncm]:
    """Carrega em uma única query todos os NCMs próprios referenciados por código na coleção."""
    codigos: set[str] = set()
    for p in produtos:
        codigo = (getattr(p, 'ncm', '') or '').strip() or (getattr(p, 'ncm_especifico', '') or '').strip()
        if codigo:
            codigos.add(codigo)
    if not codigos:
        return {}
    mapa: dict[str, Ncm] = {}
    for ncm_obj in Ncm.objects.filter(codigo__in=codigos).order_by('id'):
        mapa.setdefault(ncm_obj.codigo, ncm_obj)
    return mapa


class ProdutoListSerializer(serializers.ListSerializer):
    """Pré-carrega NCMs próprios em lote para eliminar N+1 em ProdutoSerializer(many=True)."""

    def to_representation(self, data):
        iterable = data.all() if isinstance(data, models.Manager) else list(data)
        child_ctx = self.child.context
        if 'ncm_por_codigo' not in child_ctx:
            mapa = carregar_mapa_ncm_por_codigo(iterable)
            child_ctx['ncm_por_codigo'] = mapa
            try:
                return [self.child.to_representation(item) for item in iterable]
            finally:
                child_ctx.pop('ncm_por_codigo', None)
        return [self.child.to_representation(item) for item in iterable]


class ProdutoSerializer(serializers.ModelSerializer):
    preco_custo = serializers.DecimalField(max_digits=14, decimal_places=2, coerce_to_string=False)
    preco_venda = serializers.DecimalField(max_digits=14, decimal_places=2, coerce_to_string=False)
    estoque_minimo = serializers.DecimalField(max_digits=14, decimal_places=3, coerce_to_string=False)
    ultimo_preco_compra = serializers.SerializerMethodField(read_only=True)
    ultimo_preco_venda = serializers.SerializerMethodField(read_only=True)
    estoque_atual = serializers.SerializerMethodField(read_only=True)
    foto_url = serializers.SerializerMethodField(read_only=True)

    familia_id = serializers.PrimaryKeyRelatedField(
        queryset=FamiliaProduto.objects.filter(ativo=True).exclude(
            tipo_regra_codigo=FamiliaProduto.TipoRegraCodigo.MANUAL_FABRICANTE,
        ),
        source='familia',
        allow_null=True,
        required=False,
    )
    rosca_conexao_id = serializers.PrimaryKeyRelatedField(
        queryset=RoscaConexao.objects.filter(ativo=True),
        source='rosca_conexao',
        allow_null=True,
        required=False,
    )
    schedule_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=ScheduleEspessura.objects.filter(ativo=True),
        source='schedule_ref',
        allow_null=True,
        required=False,
    )
    schedule_secundario_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=ScheduleEspessura.objects.filter(ativo=True),
        source='schedule_secundario_ref',
        allow_null=True,
        required=False,
    )
    polegada_principal_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=Polegada.objects.all(),
        source='polegada_principal_ref',
        allow_null=True,
        required=False,
    )
    polegada_secundaria_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=Polegada.objects.all(),
        source='polegada_secundaria_ref',
        allow_null=True,
        required=False,
    )
    material_ref = serializers.PrimaryKeyRelatedField(
        queryset=Material.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    material_ref_detalhes = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Produto
        list_serializer_class = ProdutoListSerializer
        fields = (
            'id',
            'modo_codigo',
            'familia_id',
            'rosca_conexao_id',
            'schedule_ref_id',
            'schedule_secundario_ref_id',
            'polegada_principal_ref_id',
            'polegada_secundaria_ref_id',
            'figura',
            'sufixo',
            'schedule',
            'polegada_principal',
            'polegada_secundaria',
            'descricao',
            'complemento_descricao',
            'material',
            'material_ref',
            'material_ref_detalhes',
            'tipo_peca',
            'pressao_nominal',
            'norma',
            'conexao',
            'ncm',
            'unidade',
            'ncm_especifico',
            'unidade_especifica',
            'preco_custo',
            'preco_venda',
            'ultimo_preco_compra',
            'ultimo_preco_venda',
            'estoque_minimo',
            'estoque_atual',
            'foto',
            'foto_url',
            'codigo_completo',
            'tipo_controle_unidade',
            'tipo_fisico',
            'unidade_estoque',
            'unidade_venda_padrao',
            'unidade_compra_padrao',
            'unidade_fiscal',
            'unidades_venda_permitidas',
            'unidades_compra_permitidas',
            'observacoes_conversao',
            'comprimento_padrao_barra_m',
            'peso_por_metro_kg',
            'peso_por_peca_kg',
            'peso_por_chapa_kg',
            'densidade',
            'usa_conversao_dimensional',
            'controla_composicao_fisica',
            'tipo_composicao_fisica',
            'exige_certificado_qualidade',
            'od_mm',
            'diametro_interno_mm',
            'espessura_mm',
            'comprimento_mm',
            'diametro_mostrador_mm',
            'escala',
            'unidade_escala',
            'fluido',
            'dimensoes_json',
            'dim_espessura_mm',
            'dim_largura_mm',
            'dim_comprimento_mm',
            'dim_altura_mm',
            'dim_furo_mm',
            'dim_aba_mm',
            'dim_aba_polegada_ref',
            'dim_espessura_polegada_ref',
            'dimensao_codigo',
            'dimensao_descricao',
        )

    def get_material_ref_detalhes(self, obj: Produto):
        return _material_resumo(obj.material_ref)

    def get_ultimo_preco_compra(self, obj: Produto) -> float | None:
        return _preco_praticado(obj, 'ultimo_preco_compra', ultimo_preco_compra_produto)

    def get_ultimo_preco_venda(self, obj: Produto) -> float | None:
        return _preco_praticado(obj, 'ultimo_preco_venda', ultimo_preco_venda_produto)

    def get_foto_url(self, obj: Produto) -> str:
        if not getattr(obj, 'foto', None):
            return ''
        try:
            url = obj.foto.url
        except Exception:
            return ''
        request = self.context.get('request') if hasattr(self, 'context') else None
        return request.build_absolute_uri(url) if request else url

    def get_estoque_atual(self, obj: Produto) -> float:
        """O queryset anota a soma das corridas; instância avulsa (painel, create/PATCH) soma sob demanda."""
        valor = getattr(obj, 'estoque_atual', _AUSENTE)
        if valor is _AUSENTE:
            valor = estoque_atual_produto(obj.pk)
        return float(valor or 0)

    def to_internal_value(self, data):
        if hasattr(data, 'copy') and hasattr(data, 'get'):
            data = data.copy()
            if 'dim_aba_polegada_ref' not in data and 'dim_aba_polegada_ref_id' in data:
                data['dim_aba_polegada_ref'] = data.get('dim_aba_polegada_ref_id')
            if 'dim_espessura_polegada_ref' not in data and 'dim_espessura_polegada_ref_id' in data:
                data['dim_espessura_polegada_ref'] = data.get('dim_espessura_polegada_ref_id')
        return super().to_internal_value(data)

    def validate(self, attrs):
        inst = self.instance
        normalize_operational_fields(
            attrs,
            {
                'modo_codigo',
                'figura',
                'sufixo',
                'schedule',
                'polegada_principal',
                'polegada_secundaria',
                'descricao',
                'material',
                'tipo_peca',
                'pressao_nominal',
                'norma',
                'conexao',
                'ncm',
                'unidade',
                'ncm_especifico',
                'unidade_especifica',
                'codigo_completo',
                'tipo_controle_unidade',
                'tipo_fisico',
                'unidade_estoque',
                'unidade_venda_padrao',
                'unidade_compra_padrao',
                'unidade_fiscal',
                'observacoes_conversao',
                'dimensao_codigo',
                'dimensao_descricao',
            },
        )
        for _k in ('descricao', 'dimensao_descricao'):
            if attrs.get(_k):
                attrs[_k] = normalizar_descricao_produto(attrs[_k])
        if attrs.get('complemento_descricao'):
            attrs['complemento_descricao'] = corrigir_ortografia_descricao_molde(
                attrs['complemento_descricao'],
            )[:500]

        # Sincronia entre material_ref (catálogo FK) e material (campo texto legado):
        # - Se material_ref foi informado explicitamente:
        #     * com objeto Material -> espelha seu nome em `material` quando material não foi informado/veio vazio
        #     * com None -> permite limpar `material` explicitamente (sem a trava legada)
        # - Se apenas `material=''` veio em PATCH parcial (sem `material_ref`), preserva valor anterior
        #   para não apagar material acidentalmente em clientes legados.
        if 'material_ref' in attrs:
            mat_ref_in = attrs.get('material_ref')
            if mat_ref_in is not None:
                mat_in = (attrs.get('material') or '').strip() if 'material' in attrs else ''
                attrs['material'] = material_canonico_de_entrada(mat_in or mat_ref_in.nome)
            else:
                mat_in = (attrs.get('material') or '').strip() if 'material' in attrs else ''
                attrs['material'] = material_canonico_de_entrada(mat_in) if mat_in else ''
        elif inst and 'material' in attrs and not (attrs.get('material') or '').strip():
            attrs.pop('material', None)
        elif 'material' in attrs:
            attrs['material'] = material_canonico_de_entrada(attrs.get('material'))

        def pick(name: str):
            if name in attrs:
                return attrs[name]
            return getattr(inst, name, None) if inst else None

        # Sincroniza campos legados (ncm_especifico / unidade_especifica) em TODOS os modos
        # (MANUAL, LEGADO e INTERNO) para manter paridade entre persistência, filtros e leitura.
        ncm_m_all = (attrs['ncm'] if 'ncm' in attrs else (inst.ncm if inst else '')) or ''
        ncm_esp_all = (
            attrs['ncm_especifico'] if 'ncm_especifico' in attrs else (inst.ncm_especifico if inst else '')
        ) or ''
        if ncm_esp_all.strip() and not ncm_m_all.strip():
            attrs['ncm'] = ncm_esp_all.strip()
        unidade_esp_all = (
            attrs['unidade_especifica'] if 'unidade_especifica' in attrs else (inst.unidade_especifica if inst else '')
        ) or ''
        if unidade_esp_all.strip():
            attrs['unidade'] = unidade_esp_all.strip()

        modo = pick('modo_codigo') or Produto.ModoCodigo.LEGADO
        familia = pick('familia')
        codigo_in = to_operational_upper(pick('codigo_completo')) or ''
        familia_anterior = getattr(inst, 'familia', None) if inst else None
        if inst and familia_e_manometro(familia_anterior):
            if (
                getattr(familia, 'pk', None) != inst.familia_id
                or getattr(pick('rosca_conexao'), 'pk', None) != inst.rosca_conexao_id
                or getattr(pick('polegada_principal_ref'), 'pk', None) != inst.polegada_principal_ref_id
            ):
                raise serializers.ValidationError({'non_field_errors': [MENSAGEM_ALTERACAO_ESTRUTURAL]})

        if modo == Produto.ModoCodigo.MANUAL:
            if not codigo_in:
                raise serializers.ValidationError(
                    {'codigo_completo': 'Informe o código manual / fabricante.'},
                )
            if '...' in codigo_in or '..' in codigo_in:
                raise serializers.ValidationError({'codigo_completo': 'Código inválido (evite reticências ou segmentos vazios).'})
            qs = Produto.objects.exclude(pk=inst.pk) if inst else Produto.objects.all()
            if qs.filter(codigo_completo__iexact=codigo_in).exists():
                raise serializers.ValidationError(
                    {'codigo_completo': f'Já existe produto com o código "{codigo_in}".'},
                )
            attrs['codigo_completo'] = codigo_in
            if attrs.get('descricao'):
                attrs['descricao'] = normalizar_descricao_produto(attrs['descricao'])
            self._validar_limite_descricao_xprod(attrs, inst, familia)
            self._validar_composicao_fisica_produto(attrs, inst)
            return attrs

        if modo == Produto.ModoCodigo.LEGADO:
            if attrs.get('descricao'):
                attrs['descricao'] = normalizar_descricao_produto(attrs['descricao'])
            codigo_legado = Produto(
                figura=pick('figura') or '',
                sufixo=pick('sufixo') or '',
                schedule=pick('schedule') or '',
                polegada_principal=pick('polegada_principal') or '',
                polegada_secundaria=pick('polegada_secundaria') or '',
            ).gerar_codigo_legado()
            if codigo_legado:
                qs = Produto.objects.exclude(pk=inst.pk) if inst else Produto.objects.all()
                if qs.filter(codigo_completo__iexact=codigo_legado).exists():
                    raise serializers.ValidationError(
                        {'codigo_completo': f'Já existe produto com o código "{codigo_legado}".'},
                    )
                attrs['codigo_completo'] = codigo_legado
            self._validar_limite_descricao_xprod(attrs, inst, familia)
            self._validar_composicao_fisica_produto(attrs, inst)
            return attrs

        # INTERNO
        if not familia:
            raise serializers.ValidationError({'familia_id': 'Selecione a família / figura para código interno.'})

        if not familia.ativo:
            raise serializers.ValidationError({'familia_id': 'Família inativa.'})

        if familia.tipo_regra_codigo == FamiliaProduto.TipoRegraCodigo.MANUAL_FABRICANTE:
            raise serializers.ValidationError(
                {
                    'familia_id': 'Esta família é apenas para orientação; não gera código automático. '
                    'Use o modo "Código manual / fabricante" no produto.',
                },
            )

        rosca = pick('rosca_conexao')
        schedule = pick('schedule_ref')
        schedule_sec = pick('schedule_secundario_ref')
        pp = pick('polegada_principal_ref')
        ps = pick('polegada_secundaria_ref')
        dim_aba_pol = pick('dim_aba_polegada_ref')
        dim_esp_pol = pick('dim_espessura_polegada_ref')
        od_mm = pick('od_mm')
        esp_mm = pick('espessura_mm')
        id_mm = pick('diametro_interno_mm')
        mostrador_mm = pick('diametro_mostrador_mm')
        comp_in = pick('comprimento_mm')
        dimensoes_json = pick('dimensoes_json') or {}

        f = familia
        ctx = _validar_e_montar_interno_produto(
            f,
            rosca=rosca,
            schedule=schedule,
            schedule_sec=schedule_sec,
            pp=pp,
            ps=ps,
            dim_aba_pol=dim_aba_pol,
            dim_esp_pol=dim_esp_pol,
            od_mm=od_mm,
            esp_mm=esp_mm,
            comp_in=comp_in,
            id_mm=id_mm,
            mostrador_mm=mostrador_mm,
            dimensoes_json=dimensoes_json,
            dim_espessura_mm=pick('dim_espessura_mm'),
            dim_largura_mm=pick('dim_largura_mm'),
            dim_comprimento_mm=pick('dim_comprimento_mm'),
            dim_altura_mm=pick('dim_altura_mm'),
            dim_furo_mm=pick('dim_furo_mm'),
            dim_aba_mm=pick('dim_aba_mm'),
            dimensao_codigo=pick('dimensao_codigo'),
            dimensao_descricao=pick('dimensao_descricao'),
            escala=attrs['escala'] if 'escala' in attrs else (inst.escala if inst is not None else None),
            unidade_escala=(
                attrs['unidade_escala']
                if 'unidade_escala' in attrs
                else (inst.unidade_escala if inst is not None else None)
            ),
            fluido=attrs['fluido'] if 'fluido' in attrs else (inst.fluido if inst is not None else None),
            colunas_manometro_mandam=False,
        )
        od_mm = ctx['od_mm']
        esp_mm = ctx['espessura_mm']
        comp_resolved = ctx['comp_resolved']
        pp_eff = ctx['pp_eff']
        ps_eff = ctx['ps_eff']
        dimensoes_eff = ctx['dimensoes_efetivas']
        codigo = ctx['codigo']

        if ctx['trocou_reducao']:
            attrs['od_mm'] = od_mm
            attrs['espessura_mm'] = esp_mm

        if comp_in is None and comp_resolved is not None and familia.comprimento_padrao_barra_m:
            attrs['comprimento_mm'] = comp_resolved

        if not codigo_interno_valido(codigo):
            raise serializers.ValidationError(
                {'non_field_errors': ['Código será gerado após preencher os campos obrigatórios da família.']},
            )

        if familia_e_manometro(familia):
            if inst and modo == Produto.ModoCodigo.INTERNO and familia_e_manometro(familia_anterior):
                codigo = inst.codigo_completo
            else:
                codigo = proximo_codigo_manometro_sugerido(codigo, excluir_pk=inst.pk if inst else None)

        qs = Produto.objects.exclude(pk=inst.pk) if inst else Produto.objects.all()
        if qs.filter(codigo_completo__iexact=codigo).exists():
            raise serializers.ValidationError({'non_field_errors': [f'Já existe produto com o código "{codigo}".']})

        attrs['codigo_completo'] = codigo
        # espelha nos campos texto para listagens / legado futuro
        attrs['figura'] = (f.codigo_figura or '').strip()
        attrs['sufixo'] = (rosca.codigo or '').strip() if rosca else ''
        sch1_txt = (schedule.codigo_schedule or '').strip() if schedule else ''
        sch2_txt = (schedule_sec.codigo_schedule or '').strip() if schedule_sec else ''
        attrs['schedule'] = f'{sch1_txt}X{sch2_txt}' if (sch1_txt and sch2_txt) else sch1_txt
        attrs['polegada_principal'] = pp_eff.descricao if pp_eff else ''
        attrs['polegada_secundaria'] = ps_eff.descricao if ps_eff else ''

        desc_merged = (attrs['descricao'] if 'descricao' in attrs else None)
        if desc_merged is None and inst:
            desc_merged = inst.descricao
        desc_merged = (desc_merged or '').strip()
        if not desc_merged:
            try:
                sug = montar_descricao_sugerida(
                    f,
                    rosca=rosca,
                    schedule=schedule,
                    schedule_secundario=schedule_sec,
                    polegada_principal=pp_eff,
                    polegada_secundaria=ps_eff,
                    od_mm=od_mm,
                    espessura_mm=esp_mm,
                    comprimento_mm=comp_resolved,
                    diametro_interno_mm=id_mm,
                    diametro_mostrador_mm=mostrador_mm,
                    dimensoes=dimensoes_eff,
                )
            except DescricaoExcedeLimiteXProdError as exc:
                raise serializers.ValidationError({'descricao': exc.mensagem}) from exc
            if sug:
                attrs['descricao'] = sug

        ncm_m = (attrs['ncm'] if 'ncm' in attrs else (inst.ncm if inst else '')) or ''
        ncm_especifico = (attrs['ncm_especifico'] if 'ncm_especifico' in attrs else (inst.ncm_especifico if inst else '')) or ''
        if ncm_especifico.strip() and not ncm_m.strip():
            attrs['ncm'] = ncm_especifico.strip()
        # Herança de material da família: prioriza FK `material_base_ref` -> `material_ref`
        # (sem sobrescrever quando o usuário limpou `material_ref=None` explicitamente).
        mat_ref_m = pick('material_ref')
        if mat_ref_m is None and 'material_ref' not in attrs and familia.material_base_ref_id:
            attrs['material_ref'] = familia.material_base_ref
            mat_ref_m = familia.material_base_ref
        mat_m = (attrs['material'] if 'material' in attrs else (inst.material if inst else '')) or ''
        if not mat_m.strip():
            if mat_ref_m is not None and (getattr(mat_ref_m, 'nome', '') or '').strip():
                attrs['material'] = material_canonico_de_entrada(mat_ref_m.nome)
            elif 'material_ref' not in attrs and (familia.material_base or '').strip():
                attrs['material'] = material_canonico_de_entrada(familia.material_base.strip())
        press_m = (attrs['pressao_nominal'] if 'pressao_nominal' in attrs else (inst.pressao_nominal if inst else '')) or ''
        if not press_m.strip() and (familia.pressao_base or '').strip():
            attrs['pressao_nominal'] = familia.pressao_base.strip()
        norma_m = (attrs['norma'] if 'norma' in attrs else (inst.norma if inst else '')) or ''
        if not norma_m.strip() and (familia.norma_base or '').strip():
            attrs['norma'] = familia.norma_base.strip()
        unidade_m = (attrs['unidade'] if 'unidade' in attrs else (inst.unidade if inst else '')) or ''
        unidade_eff = (attrs['unidade_especifica'] if 'unidade_especifica' in attrs else (inst.unidade_especifica if inst else '')) or ''
        if unidade_eff.strip():
            attrs['unidade'] = unidade_eff.strip()
        elif not unidade_m.strip() and (familia.unidade_padrao or '').strip():
            attrs['unidade'] = familia.unidade_padrao.strip()
        if not (attrs.get('conexao') or '').strip() and (familia.conexao_base or '').strip():
            attrs['conexao'] = familia.conexao_base.strip()
        comp_m = (
            attrs['complemento_descricao']
            if 'complemento_descricao' in attrs
            else (inst.complemento_descricao if inst else '')
        ) or ''
        if not comp_m.strip():
            comp_sug = montar_complemento_descricao_sugerido(
                familia,
                schedule=schedule,
                schedule_secundario=schedule_sec,
                dimensoes=dimensoes_eff,
            )
            if comp_sug:
                attrs['complemento_descricao'] = comp_sug
        elif 'complemento_descricao' in attrs and attrs['complemento_descricao']:
            attrs['complemento_descricao'] = corrigir_ortografia_descricao_molde(
                attrs['complemento_descricao'],
            )[:500]

        # Molde de medidas/unidades (Sprint 3.6): mesmo tratamento dado a material e norma.
        # Sem isso, o produto gravaria vazio e a tela dependeria só do fallback de leitura
        # (get_*_efetivo), que não existe em quem lê o objeto diretamente.
        for _campo, _valor_familia in (
            ('tipo_fisico', familia.tipo_fisico),
            ('tipo_controle_unidade', familia.tipo_controle_unidade),
            ('unidade_estoque', familia.unidade_estoque_padrao or familia.unidade_padrao),
            ('unidade_venda_padrao', familia.unidade_venda_padrao or familia.unidade_padrao),
            ('unidade_compra_padrao', familia.unidade_compra_padrao or familia.unidade_padrao),
            ('unidade_fiscal', familia.unidade_fiscal_padrao or familia.unidade_padrao),
            ('tipo_composicao_fisica', familia.tipo_composicao_fisica),
            ('observacoes_conversao', familia.observacoes_conversao),
        ):
            if not str(pick(_campo) or '').strip() and str(_valor_familia or '').strip():
                attrs[_campo] = str(_valor_familia).strip()
        for _campo, _valor_familia in (
            ('unidades_venda_permitidas', familia.unidades_venda_permitidas),
            ('unidades_compra_permitidas', familia.unidades_compra_permitidas),
        ):
            if not (pick(_campo) or []) and (_valor_familia or []):
                attrs[_campo] = list(_valor_familia)
        for _campo, _valor_familia in (
            ('comprimento_padrao_barra_m', familia.comprimento_padrao_barra_m),
            ('peso_por_metro_kg', familia.peso_por_metro_kg),
            ('peso_por_peca_kg', familia.peso_por_peca_kg),
            ('peso_por_chapa_kg', familia.peso_por_chapa_kg),
            ('densidade', familia.densidade),
        ):
            if pick(_campo) is None and _valor_familia is not None:
                attrs[_campo] = _valor_familia
        if not pick('usa_conversao_dimensional') and familia.usa_conversao_dimensional:
            attrs['usa_conversao_dimensional'] = True
        if not pick('controla_composicao_fisica') and familia.controla_composicao_fisica:
            attrs['controla_composicao_fisica'] = True
        if not pick('exige_certificado_qualidade') and familia.exige_certificado_qualidade:
            attrs['exige_certificado_qualidade'] = True

        # Sempre persiste descrição comercial sem acento (merge payload + instância + sugestão acima).
        eff_desc = (attrs.get('descricao') or '').strip()
        if not eff_desc and inst:
            eff_desc = (getattr(inst, 'descricao', None) or '').strip()
        if eff_desc:
            attrs['descricao'] = normalizar_descricao_produto(eff_desc)
        self._validar_limite_descricao_xprod(attrs, inst, familia)
        eff_dim = (attrs.get('dimensao_descricao') or '').strip()
        if not eff_dim and inst:
            eff_dim = (getattr(inst, 'dimensao_descricao', None) or '').strip()
        if eff_dim:
            attrs['dimensao_descricao'] = normalizar_descricao_produto(eff_dim)

        self._validar_composicao_fisica_produto(attrs, inst)
        return attrs

    @staticmethod
    def _validar_limite_descricao_xprod(attrs: dict, inst, familia: FamiliaProduto | None) -> None:
        """Guarda fiscal de 120 chars de <xProd> na origem (cadastro).

        O corte [:120] em apps/fiscal/nfe_saida_xml_nfelib.py permanece como rede de segurança.
        Famílias de manômetro legado (test_descricao_posicionavel) mantêm retrocompatibilidade aqui
        e seguem sinalizadas pelo preview e pela auditoria/propagação.
        """
        if inst is not None and 'descricao' not in attrs:
            return
        if familia_usa_molde_manometro_legado(familia):
            return
        desc = (attrs.get('descricao') or '').strip()
        if not desc:
            return
        try:
            validar_limite_descricao_xprod(desc)
        except DescricaoExcedeLimiteXProdError as exc:
            raise serializers.ValidationError({'descricao': exc.mensagem}) from exc

    @staticmethod
    def _validar_composicao_fisica_produto(attrs: dict, inst) -> None:
        controla = attrs.get('controla_composicao_fisica')
        if controla is None and inst is not None:
            controla = inst.controla_composicao_fisica
        if not controla and inst is not None and inst.familia_id and inst.familia.controla_composicao_fisica:
            if 'controla_composicao_fisica' not in attrs:
                controla = True
        if not controla:
            return
        tipo_comp = (
            (attrs.get('tipo_composicao_fisica') or getattr(inst, 'tipo_composicao_fisica', '') or '')
            .strip()
            .upper()
        )
        if not tipo_comp and inst and inst.familia_id:
            tipo_comp = (inst.familia.tipo_composicao_fisica or '').strip().upper()
        tipo_comp = tipo_comp or FamiliaProduto.TipoComposicaoFisica.BARRA_M
        unidade_base = 'KG' if tipo_comp == FamiliaProduto.TipoComposicaoFisica.PECA_KG else 'M'
        unidade_est = (
            (attrs.get('unidade_estoque') or getattr(inst, 'unidade_estoque', '') or '')
            .strip()
            .upper()
        )
        if not unidade_est and inst and inst.familia_id:
            unidade_est = (
                (inst.familia.unidade_estoque_padrao or inst.familia.unidade_padrao or '')
                .strip()
                .upper()
            )
        if unidade_est and unidade_est != unidade_base:
            raise serializers.ValidationError(
                {
                    'unidade_estoque': (
                        f'Composição física {tipo_comp} exige unidade de estoque {unidade_base}.'
                    ),
                },
            )
        if not (attrs.get('unidade_estoque') or getattr(inst, 'unidade_estoque', '')).strip():
            attrs['unidade_estoque'] = unidade_base
        if tipo_comp == FamiliaProduto.TipoComposicaoFisica.BARRA_M:
            attrs['usa_conversao_dimensional'] = True

    def create(self, validated_data):
        usuario = usuario_do_contexto(self)
        try:
            with transaction.atomic():
                produto = super().create(validated_data)
                registrar_produto(
                    usuario=usuario,
                    produto=produto,
                    operacao='CREATE',
                    estado_anterior={},
                    estado_posterior=snapshot_produto(produto),
                )
                return produto
        except ValueError as e:
            raise serializers.ValidationError({'non_field_errors': [str(e)]}) from e
        except IntegrityError as e:
            if 'codigo_completo' in str(e).lower() or 'unique' in str(e).lower():
                raise serializers.ValidationError({'codigo_completo': 'Código já cadastrado.'}) from e
            raise

    def update(self, instance, validated_data):
        usuario = usuario_do_contexto(self)
        antes = snapshot_produto(instance)
        try:
            with transaction.atomic():
                produto = super().update(instance, validated_data)
                registrar_produto(
                    usuario=usuario,
                    produto=produto,
                    operacao='UPDATE',
                    estado_anterior=antes,
                    estado_posterior=snapshot_produto(produto),
                )
                return produto
        except ValueError as e:
            raise serializers.ValidationError({'non_field_errors': [str(e)]}) from e
        except IntegrityError as e:
            if 'codigo_completo' in str(e).lower() or 'unique' in str(e).lower():
                raise serializers.ValidationError({'codigo_completo': 'Código já cadastrado.'}) from e
            raise

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for k in ('preco_custo', 'preco_venda', 'estoque_minimo'):
            if k in data and data[k] is not None:
                data[k] = float(Decimal(str(data[k])))
        data['familia_id'] = instance.familia_id
        data['rosca_conexao_id'] = instance.rosca_conexao_id
        data['schedule_ref_id'] = instance.schedule_ref_id
        data['schedule_secundario_ref_id'] = instance.schedule_secundario_ref_id
        data['polegada_principal_ref_id'] = instance.polegada_principal_ref_id
        data['polegada_secundaria_ref_id'] = instance.polegada_secundaria_ref_id
        # Rótulos read-only das FKs: os ids acima continuam sendo o contrato de escrita do formulário.
        data['familia_detalhes'] = (
            _familia_completa(instance.familia)
            if self.context.get('familia_completa')
            else _familia_resumo(instance.familia)
        )
        data['rosca_conexao_detalhes'] = _rosca_resumo(instance.rosca_conexao)
        data['schedule_ref_detalhes'] = _schedule_resumo(instance.schedule_ref)
        data['schedule_secundario_ref_detalhes'] = _schedule_resumo(instance.schedule_secundario_ref)
        data['polegada_principal_ref_detalhes'] = _polegada_resumo(instance.polegada_principal_ref)
        data['polegada_secundaria_ref_detalhes'] = _polegada_resumo(instance.polegada_secundaria_ref)
        data['dim_aba_polegada_ref_detalhes'] = _polegada_resumo(instance.dim_aba_polegada_ref)
        data['dim_espessura_polegada_ref_detalhes'] = _polegada_resumo(instance.dim_espessura_polegada_ref)
        data['tipo_controle_unidade_display'] = instance.get_tipo_controle_unidade_display() or None
        data['tipo_fisico_display'] = instance.get_tipo_fisico_display() or None
        data['tipo_composicao_fisica_display'] = instance.get_tipo_composicao_fisica_display() or None
        for k in ('od_mm', 'diametro_interno_mm', 'espessura_mm', 'comprimento_mm', 'diametro_mostrador_mm'):
            if k in data and data[k] is not None:
                data[k] = float(Decimal(str(data[k])))
        ncm_por_codigo = self.context.get('ncm_por_codigo')
        ncm_efetivo = instance.get_ncm_efetivo(ncm_por_codigo=ncm_por_codigo)
        data['ncm_efetivo'] = (
            {
                'id': getattr(ncm_efetivo, 'id', None),
                'codigo': getattr(ncm_efetivo, 'codigo', ''),
                'descricao': getattr(ncm_efetivo, 'descricao', ''),
            }
            if ncm_efetivo
            else None
        )
        unidade_fam = (instance.familia.unidade_padrao or '').strip() if instance.familia_id else ''
        unidade_prod = (instance.unidade_especifica or '').strip() or (instance.unidade or '').strip()
        data['unidade_efetiva'] = unidade_prod or unidade_fam
        ncm_origem = instance.get_ncm_origem()
        data['ncm_origem'] = ncm_origem
        data['origem_ncm'] = ncm_origem
        data['origem_unidade'] = (
            'produto'
            if (instance.unidade_especifica or '').strip()
            or (unidade_prod and (not unidade_fam or unidade_prod != unidade_fam))
            else 'familia'
        )
        data['tipo_controle_unidade_efetivo'] = instance.get_tipo_controle_unidade_efetivo()
        data['tipo_fisico_efetivo'] = instance.get_tipo_fisico_efetivo()
        data['unidade_estoque_efetiva'] = instance.get_unidade_estoque_efetiva()
        data['unidade_venda_efetiva'] = instance.get_unidade_venda_efetiva()
        data['unidade_compra_efetiva'] = instance.get_unidade_compra_efetiva()
        data['unidade_fiscal_efetiva'] = instance.get_unidade_fiscal_efetiva()
        data['peso_por_metro_kg_efetivo'] = instance.get_peso_por_metro_kg_efetivo()
        data['comprimento_padrao_barra_m_efetivo'] = instance.get_comprimento_padrao_barra_m_efetivo()
        data['unidades_venda_permitidas_efetivas'] = instance.get_unidades_venda_permitidas_efetivas()
        data['unidades_compra_permitidas_efetivas'] = instance.get_unidades_compra_permitidas_efetivas()
        data['usa_conversao_dimensional_efetivo'] = instance.get_usa_conversao_dimensional_efetivo()
        data['controla_composicao_fisica_efetivo'] = instance.get_controla_composicao_fisica_efetivo()
        data['exige_certificado_qualidade_efetivo'] = instance.get_exige_certificado_qualidade_efetivo()
        data['tipo_composicao_fisica_efetivo'] = instance.get_tipo_composicao_fisica_efetivo()
        data['unidade_base_composicao_fisica'] = instance.get_unidade_base_composicao_fisica()
        # Os efetivos são códigos calculados (herança + override); o rótulo vem das choices do próprio model.
        data['tipo_controle_unidade_efetivo_display'] = rotulo_de_choices(
            'produtos', 'produto', 'tipo_controle_unidade', data['tipo_controle_unidade_efetivo']
        )
        data['tipo_fisico_efetivo_display'] = rotulo_de_choices(
            'produtos', 'produto', 'tipo_fisico', data['tipo_fisico_efetivo']
        )
        data['tipo_composicao_fisica_efetivo_display'] = rotulo_de_choices(
            'produtos', 'produto', 'tipo_composicao_fisica', data['tipo_composicao_fisica_efetivo']
        )
        ncm_prod_cod = (instance.ncm or '').strip() or (instance.ncm_especifico or '').strip()
        ncm_fam_cod = (
            (instance.familia.ncm_padrao.codigo or '').strip()
            if (instance.familia_id and instance.familia.ncm_padrao_id)
            else ''
        )
        data['alertas'] = (
            ['Este produto usa NCM diferente do padrão da família.']
            if (ncm_prod_cod and ncm_fam_cod and ncm_prod_cod != ncm_fam_cod)
            else []
        )
        if data.get('descricao'):
            data['descricao'] = normalizar_descricao_produto(data['descricao'])
        if data.get('dimensao_descricao'):
            data['dimensao_descricao'] = normalizar_descricao_produto(data['dimensao_descricao'])
        data['complemento_descricao_efetivo'] = instance.get_complemento_descricao_efetivo()
        mat_raw = (instance.material or '').strip()
        data['material'] = mat_raw or None
        mat_ref_nome = (
            (instance.material_ref.nome or '').strip()
            if instance.material_ref_id
            else ''
        )
        label = mat_ref_nome or material_label_de_valor(mat_raw)
        data['material_label'] = label or None
        data['material_nome'] = _material_nome_produto(instance)
        return data


class PreviewCodigoSerializer(serializers.Serializer):
    familia_id = serializers.PrimaryKeyRelatedField(queryset=FamiliaProduto.objects.filter(ativo=True))
    rosca_conexao_id = serializers.PrimaryKeyRelatedField(
        queryset=RoscaConexao.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    schedule_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=ScheduleEspessura.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    schedule_secundario_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=ScheduleEspessura.objects.filter(ativo=True),
        allow_null=True,
        required=False,
    )
    polegada_principal_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=Polegada.objects.all(),
        allow_null=True,
        required=False,
    )
    polegada_secundaria_ref_id = serializers.PrimaryKeyRelatedField(
        queryset=Polegada.objects.all(),
        allow_null=True,
        required=False,
    )
    od_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    espessura_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    comprimento_mm = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True, required=False)
    diametro_interno_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    diametro_mostrador_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dimensoes_json = serializers.JSONField(required=False)
    dim_espessura_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dim_largura_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dim_comprimento_mm = serializers.DecimalField(max_digits=14, decimal_places=3, allow_null=True, required=False)
    dim_altura_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dim_furo_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dim_aba_mm = serializers.DecimalField(max_digits=10, decimal_places=3, allow_null=True, required=False)
    dim_aba_polegada_ref_id = serializers.PrimaryKeyRelatedField(queryset=Polegada.objects.filter(tipo_medida=Polegada.TipoMedida.OD), allow_null=True, required=False)
    dim_espessura_polegada_ref_id = serializers.PrimaryKeyRelatedField(queryset=Polegada.objects.filter(tipo_medida=Polegada.TipoMedida.OD), allow_null=True, required=False)
    dimensao_codigo = serializers.CharField(max_length=64, allow_blank=True, required=False)
    dimensao_descricao = serializers.CharField(max_length=256, allow_blank=True, required=False)
    escala = serializers.CharField(max_length=32, allow_blank=True, required=False)
    unidade_escala = serializers.CharField(max_length=16, allow_blank=True, required=False)
    fluido = serializers.CharField(max_length=32, allow_blank=True, required=False)

    def to_internal_value(self, data):
        if hasattr(data, 'copy') and hasattr(data, 'get'):
            data = data.copy()
            if 'dim_aba_polegada_ref_id' not in data and 'dim_aba_polegada_ref' in data:
                data['dim_aba_polegada_ref_id'] = data.get('dim_aba_polegada_ref')
            if 'dim_espessura_polegada_ref_id' not in data and 'dim_espessura_polegada_ref' in data:
                data['dim_espessura_polegada_ref_id'] = data.get('dim_espessura_polegada_ref')
        return super().to_internal_value(data)

    def validate(self, attrs):
        f: FamiliaProduto = attrs['familia_id']
        if f.tipo_regra_codigo == FamiliaProduto.TipoRegraCodigo.MANUAL_FABRICANTE:
            attrs['_codigo'] = ''
            attrs['_descricao'] = ''
            attrs['_mensagem'] = 'Esta família não gera código automático. Use o produto em modo "Código manual / fabricante".'
            return attrs

        rosca = attrs.get('rosca_conexao_id')
        schedule = attrs.get('schedule_ref_id')
        schedule_sec = attrs.get('schedule_secundario_ref_id')
        pp = attrs.get('polegada_principal_ref_id')
        ps = attrs.get('polegada_secundaria_ref_id')
        dim_aba_pol = attrs.get('dim_aba_polegada_ref_id')
        dim_esp_pol = attrs.get('dim_espessura_polegada_ref_id')
        od_mm = attrs.get('od_mm')
        esp_mm = attrs.get('espessura_mm')
        id_mm = attrs.get('diametro_interno_mm')
        mostrador_mm = attrs.get('diametro_mostrador_mm')
        comp_in = attrs.get('comprimento_mm')
        dimensoes_json = attrs.get('dimensoes_json') or {}

        ctx = _validar_e_montar_interno_produto(
            f,
            rosca=rosca,
            schedule=schedule,
            schedule_sec=schedule_sec,
            pp=pp,
            ps=ps,
            dim_aba_pol=dim_aba_pol,
            dim_esp_pol=dim_esp_pol,
            od_mm=od_mm,
            esp_mm=esp_mm,
            comp_in=comp_in,
            id_mm=id_mm,
            mostrador_mm=mostrador_mm,
            dimensoes_json=dimensoes_json,
            dim_espessura_mm=attrs.get('dim_espessura_mm'),
            dim_largura_mm=attrs.get('dim_largura_mm'),
            dim_comprimento_mm=attrs.get('dim_comprimento_mm'),
            dim_altura_mm=attrs.get('dim_altura_mm'),
            dim_furo_mm=attrs.get('dim_furo_mm'),
            dim_aba_mm=attrs.get('dim_aba_mm'),
            dimensao_codigo=attrs.get('dimensao_codigo'),
            dimensao_descricao=attrs.get('dimensao_descricao'),
            escala=attrs['escala'] if 'escala' in attrs else None,
            unidade_escala=attrs['unidade_escala'] if 'unidade_escala' in attrs else None,
            fluido=attrs['fluido'] if 'fluido' in attrs else None,
            colunas_manometro_mandam=False,
        )
        od_mm = ctx['od_mm']
        esp_mm = ctx['espessura_mm']
        comp_resolved = ctx['comp_resolved']
        pp_eff = ctx['pp_eff']
        ps_eff = ctx['ps_eff']
        dimensoes_eff = ctx['dimensoes_efetivas']
        codigo = ctx['codigo']

        desc_kwargs = dict(
            rosca=rosca,
            schedule=schedule,
            schedule_secundario=schedule_sec,
            polegada_principal=pp_eff,
            polegada_secundaria=ps_eff,
            od_mm=od_mm,
            espessura_mm=esp_mm,
            comprimento_mm=comp_resolved,
            diametro_interno_mm=id_mm,
            diametro_mostrador_mm=mostrador_mm,
            dimensoes=dimensoes_eff,
        )
        desc_sug = normalizar_descricao_produto(
            montar_descricao_sugerida(f, validar_limite_xprod=False, **desc_kwargs),
        )
        comp_sug = montar_complemento_descricao_sugerido(
            f,
            schedule=schedule,
            schedule_secundario=schedule_sec,
            dimensoes=dimensoes_eff,
        )
        limite_info = analisar_limite_descricao_xprod(desc_sug)
        attrs['_descricao'] = desc_sug
        attrs['_complemento_sugerido'] = comp_sug
        attrs['_descricao_tamanho'] = limite_info['tamanho']
        attrs['_descricao_limite'] = limite_info['limite']
        attrs['_descricao_contagem'] = limite_info['contagem']
        attrs['_descricao_status'] = limite_info['nivel']
        attrs['_descricao_alerta'] = limite_info['mensagem']

        if not codigo_interno_valido(codigo):
            attrs['_codigo'] = ''
            attrs['_mensagem'] = 'Código será gerado após preencher os campos obrigatórios da família.'
            attrs['_ncm_efetivo'] = (f.ncm_padrao.codigo if f.ncm_padrao_id else '')
            attrs['_unidade_efetiva'] = (f.unidade_padrao or '').strip()
            attrs['_origem_ncm'] = 'familia'
            attrs['_origem_unidade'] = 'familia'
            mensagens = [attrs['_mensagem']]
            if limite_info['mensagem']:
                mensagens.append(str(limite_info['mensagem']))
            attrs['_mensagens'] = mensagens
            return attrs

        codigo_base = codigo
        sequencia_tecnica = False
        if f.tipo_dimensional == FamiliaProduto.TipoDimensional.MANOMETRO:
            codigo = proximo_codigo_manometro_sugerido(codigo_base)
            sequencia_tecnica = codigo != codigo_base
        attrs['_codigo'] = codigo
        attrs['_codigo_base'] = codigo_base
        attrs['_sequencia_tecnica'] = sequencia_tecnica
        attrs['_mensagem'] = str(limite_info['mensagem'] or '')
        attrs['_ncm_efetivo'] = (f.ncm_padrao.codigo if f.ncm_padrao_id else '')
        attrs['_unidade_efetiva'] = (f.unidade_padrao or '').strip()
        attrs['_origem_ncm'] = 'familia'
        attrs['_origem_unidade'] = 'familia'
        attrs['_mensagens'] = [str(limite_info['mensagem'])] if limite_info['mensagem'] else []
        return attrs


class ConverterMedidaSerializer(serializers.Serializer):
    produto_id = serializers.PrimaryKeyRelatedField(queryset=Produto.objects.select_related('familia').all(), source='produto')
    quantidade = serializers.DecimalField(max_digits=14, decimal_places=3)
    unidade_origem = serializers.CharField(max_length=16)
    unidade_destino = serializers.CharField(max_length=16)

    def validate(self, attrs):
        produto = attrs['produto']
        unidade_origem = attrs['unidade_origem'].upper()
        unidade_destino = attrs['unidade_destino'].upper()
        permitidas = set(produto.get_unidades_venda_permitidas_efetivas() or [])
        if permitidas:
            if unidade_origem not in permitidas:
                raise serializers.ValidationError({'unidade_origem': 'Unidade de origem não permitida para este produto.'})
            if unidade_destino not in permitidas:
                raise serializers.ValidationError({'unidade_destino': 'Unidade de destino não permitida para este produto.'})
        try:
            resultado = converter_quantidade_produto(produto, attrs['quantidade'], unidade_origem, unidade_destino)
        except ConversaoErro as exc:
            raise serializers.ValidationError({'mensagem': str(exc)}) from exc
        attrs['_resultado'] = resultado
        return attrs
