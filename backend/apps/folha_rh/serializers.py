"""Serializers da Folha/RH — documento e conta bancária mascarados na lista."""

from __future__ import annotations

import re

from rest_framework import serializers

from .models import (
    Beneficio,
    Ferias,
    FolhaMensal,
    Holerite,
    HoleriteItem,
    ObrigacaoRh,
    ProvisaoRh,
    RegistroPonto,
    Rubrica,
    TabelaLegal,
    VinculoEmprego,
)


def mascarar_cpf(cpf: str | None) -> str:
    digitos = re.sub(r'\D', '', cpf or '')
    if len(digitos) < 2:
        return '***.***.***-**'
    return f'***.***.***-{digitos[-2:]}'


def mascarar_conta(valor: str | None) -> str:
    texto = (valor or '').strip()
    if not texto:
        return ''
    if len(texto) <= 2:
        return '**'
    return f'***{texto[-2:]}'


class TabelaLegalSerializer(serializers.ModelSerializer):
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = TabelaLegal
        fields = [
            'id', 'tipo', 'tipo_display', 'vigencia_inicio', 'vigencia_fim',
            'faixas', 'parametros', 'observacao', 'criado_em', 'atualizado_em',
        ]


class VinculoEmpregoListaSerializer(serializers.ModelSerializer):
    colaborador_nome = serializers.CharField(source='colaborador.nome', read_only=True)
    cpf_mascarado = serializers.SerializerMethodField()
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    tipo_contrato_display = serializers.CharField(
        source='get_tipo_contrato_display', read_only=True,
    )
    agencia_mascarada = serializers.SerializerMethodField()
    conta_mascarada = serializers.SerializerMethodField()

    class Meta:
        model = VinculoEmprego
        fields = [
            'id', 'colaborador', 'colaborador_nome', 'cpf_mascarado',
            'empresa', 'empresa_nome', 'matricula', 'cargo', 'departamento',
            'salario', 'tipo_contrato', 'tipo_contrato_display',
            'jornada_horas_semanais', 'horas_mes', 'data_admissao',
            'data_demissao', 'status', 'status_display', 'dependentes_irrf',
            'banco', 'agencia_mascarada', 'conta_mascarada', 'centro_custo',
        ]

    def get_cpf_mascarado(self, obj) -> str:
        return mascarar_cpf(obj.colaborador.cpf)

    def get_agencia_mascarada(self, obj) -> str:
        return mascarar_conta(obj.agencia)

    def get_conta_mascarada(self, obj) -> str:
        return mascarar_conta(obj.conta)


class VinculoEmpregoSerializer(serializers.ModelSerializer):
    """Detalhe/escrita (só módulo folha-rh): conta completa, CPF mascarado."""

    colaborador_nome = serializers.CharField(source='colaborador.nome', read_only=True)
    cpf_mascarado = serializers.SerializerMethodField()
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    tipo_contrato_display = serializers.CharField(
        source='get_tipo_contrato_display', read_only=True,
    )
    tipo_rescisao_display = serializers.CharField(
        source='get_tipo_rescisao_display', read_only=True,
    )

    class Meta:
        model = VinculoEmprego
        fields = [
            'id', 'colaborador', 'colaborador_nome', 'cpf_mascarado',
            'empresa', 'empresa_nome', 'matricula', 'cargo', 'departamento',
            'salario', 'tipo_contrato', 'tipo_contrato_display',
            'jornada_horas_semanais', 'horas_mes', 'data_admissao',
            'data_demissao', 'motivo_demissao', 'tipo_rescisao',
            'tipo_rescisao_display', 'aviso_previo_dias', 'status',
            'status_display', 'dependentes_irrf', 'banco', 'agencia',
            'conta', 'chave_pix', 'centro_custo', 'observacoes',
            'criado_em', 'atualizado_em',
        ]

    def get_cpf_mascarado(self, obj) -> str:
        return mascarar_cpf(obj.colaborador.cpf)


class RubricaSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.SerializerMethodField()
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = Rubrica
        fields = [
            'id', 'empresa', 'empresa_nome', 'codigo', 'nome', 'tipo',
            'tipo_display', 'incide_inss', 'incide_irrf', 'incide_fgts',
            'ativa', 'criado_em', 'atualizado_em',
        ]

    def get_empresa_nome(self, obj) -> str:
        return obj.empresa.razao_social if obj.empresa_id else 'Compartilhada'


class FolhaMensalSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    competencia = serializers.CharField(read_only=True)
    holerites_count = serializers.SerializerMethodField()

    class Meta:
        model = FolhaMensal
        fields = [
            'id', 'empresa', 'empresa_nome', 'competencia_ano',
            'competencia_mes', 'competencia', 'tipo', 'tipo_display',
            'status', 'status_display', 'data_pagamento', 'total_proventos',
            'total_descontos', 'total_liquido', 'total_inss', 'total_irrf',
            'total_fgts', 'total_encargos_patronais', 'custo_total',
            'holerites_count', 'fechada_em', 'fechada_por', 'observacoes',
            'criado_em', 'atualizado_em',
        ]
        read_only_fields = [
            'status', 'total_proventos', 'total_descontos', 'total_liquido',
            'total_inss', 'total_irrf', 'total_fgts',
            'total_encargos_patronais', 'custo_total', 'fechada_em',
            'fechada_por',
        ]

    def get_holerites_count(self, obj) -> int:
        anotado = getattr(obj, 'holerites_count_anotado', None)
        return anotado if anotado is not None else obj.holerites.count()


class HoleriteItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = HoleriteItem
        fields = ['id', 'rubrica_codigo', 'descricao', 'tipo', 'referencia', 'valor']


class HoleriteSerializer(serializers.ModelSerializer):
    vinculo_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    colaborador_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    cpf_mascarado = serializers.SerializerMethodField()
    matricula = serializers.CharField(source='vinculo.matricula', read_only=True)
    cargo = serializers.CharField(source='vinculo.cargo', read_only=True)
    departamento = serializers.CharField(source='vinculo.departamento', read_only=True)
    empresa = serializers.IntegerField(source='folha.empresa_id', read_only=True)
    empresa_nome = serializers.CharField(source='folha.empresa.razao_social', read_only=True)
    competencia = serializers.CharField(source='folha.competencia', read_only=True)
    competencia_ano = serializers.IntegerField(source='folha.competencia_ano', read_only=True)
    competencia_mes = serializers.IntegerField(source='folha.competencia_mes', read_only=True)
    folha_tipo = serializers.CharField(source='folha.tipo', read_only=True)
    folha_status = serializers.CharField(source='folha.status', read_only=True)
    itens = HoleriteItemSerializer(many=True, read_only=True)

    class Meta:
        model = Holerite
        fields = [
            'id', 'folha', 'folha_tipo', 'folha_status', 'competencia',
            'competencia_ano', 'competencia_mes', 'empresa', 'empresa_nome',
            'vinculo', 'vinculo_nome', 'colaborador_nome', 'cpf_mascarado',
            'matricula', 'cargo', 'departamento', 'salario_base',
            'base_inss', 'base_irrf', 'base_fgts', 'total_proventos',
            'total_descontos', 'liquido', 'inss', 'irrf', 'fgts',
            'encargos_patronais', 'itens', 'criado_em', 'atualizado_em',
        ]

    def get_cpf_mascarado(self, obj) -> str:
        return mascarar_cpf(obj.vinculo.colaborador.cpf)


class FeriasSerializer(serializers.ModelSerializer):
    vinculo_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    colaborador_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    empresa = serializers.IntegerField(source='vinculo.empresa_id', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Ferias
        fields = [
            'id', 'vinculo', 'vinculo_nome', 'colaborador_nome', 'empresa',
            'periodo_aquisitivo_inicio', 'periodo_aquisitivo_fim', 'inicio',
            'fim', 'dias', 'dias_abono', 'status', 'status_display',
            'valor_bruto', 'valor_terco', 'valor_liquido', 'folha',
            'observacoes', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['valor_bruto', 'valor_terco', 'valor_liquido', 'folha']


class RegistroPontoSerializer(serializers.ModelSerializer):
    vinculo_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    matricula = serializers.CharField(source='vinculo.matricula', read_only=True)
    empresa = serializers.IntegerField(source='vinculo.empresa_id', read_only=True)

    class Meta:
        model = RegistroPonto
        fields = [
            'id', 'vinculo', 'vinculo_nome', 'matricula', 'empresa', 'data',
            'entrada', 'saida_almoco', 'retorno_almoco', 'saida',
            'horas_trabalhadas', 'horas_extras', 'horas_falta', 'origem',
            'observacao', 'criado_em', 'atualizado_em',
        ]
        read_only_fields = ['horas_trabalhadas', 'horas_extras', 'horas_falta']


class BeneficioSerializer(serializers.ModelSerializer):
    vinculo_nome = serializers.CharField(
        source='vinculo.colaborador.nome', read_only=True,
    )
    empresa = serializers.IntegerField(source='vinculo.empresa_id', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = Beneficio
        fields = [
            'id', 'vinculo', 'vinculo_nome', 'empresa', 'tipo',
            'tipo_display', 'descricao', 'valor_empresa',
            'valor_colaborador', 'desconto_percentual', 'ativo', 'inicio',
            'fim', 'criado_em', 'atualizado_em',
        ]


class ProvisaoRhSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = ProvisaoRh
        fields = [
            'id', 'empresa', 'empresa_nome', 'competencia_ano',
            'competencia_mes', 'tipo', 'tipo_display', 'valor', 'detalhe',
            'criado_em', 'atualizado_em',
        ]


class ObrigacaoRhSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source='empresa.razao_social', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ObrigacaoRh
        fields = [
            'id', 'empresa', 'empresa_nome', 'competencia_ano',
            'competencia_mes', 'tipo', 'tipo_display', 'prazo', 'status',
            'status_display', 'evento_conferencia', 'observacao',
            'criado_em', 'atualizado_em',
        ]
