"""Serializers de EmpresaRepresentada, FilialRepresentadaAutorizada e ContatoRepresentada."""

from __future__ import annotations

from rest_framework import serializers

from apps.cadastros.utils import normalizar_cnpj, validar_cnpj
from apps.representacao.models import (
    ContatoRepresentada,
    EmpresaRepresentada,
    FilialRepresentadaAutorizada,
)


class FilialRepresentadaAutorizadaSerializer(serializers.ModelSerializer):
    class Meta:
        model = FilialRepresentadaAutorizada
        fields = [
            'id',
            'representada',
            'identificacao',
            'razao_social',
            'cnpj',
            'ie',
            'cidade',
            'uf',
            'ativo',
            'observacoes',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = ['id', 'criado_em', 'atualizado_em']

    def validate_cnpj(self, value: str) -> str:
        norm = normalizar_cnpj(value)
        if not validar_cnpj(norm):
            raise serializers.ValidationError('CNPJ da filial inválido.')
        return norm

    def validate(self, attrs):
        representada = attrs.get('representada') or getattr(self.instance, 'representada', None)
        cnpj = attrs.get('cnpj') or getattr(self.instance, 'cnpj', '')
        if representada and cnpj:
            norm = normalizar_cnpj(cnpj)
            qs = FilialRepresentadaAutorizada.objects.filter(representada=representada, cnpj=norm)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'cnpj': 'Este CNPJ de filial já está cadastrado para esta empresa representada.'}
                )
        return attrs


class ContatoRepresentadaSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = ContatoRepresentada
        fields = [
            'id',
            'representada',
            'tipo',
            'tipo_label',
            'nome',
            'cargo',
            'telefone',
            'celular',
            'email',
            'principal',
            'recebe_fechamento',
            'recebe_nfse',
            'ativo',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = ['id', 'tipo_label', 'criado_em', 'atualizado_em']


class EmpresaRepresentadaListSerializer(serializers.ModelSerializer):
    fornecedor_vinculado_nome = serializers.CharField(
        source='fornecedor_vinculado.razao_social',
        read_only=True,
        default='',
    )
    cliente_faturamento_nome = serializers.CharField(
        source='cliente_faturamento.razao_social',
        read_only=True,
        default='',
    )
    total_filiais_autorizadas = serializers.IntegerField(read_only=True, default=0)
    total_contratos = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = EmpresaRepresentada
        fields = [
            'id',
            'razao_social',
            'nome_fantasia',
            'cnpj',
            'ie',
            'inscricao_municipal',
            'cnae',
            'regime_tributario',
            'logradouro',
            'numero',
            'complemento',
            'bairro',
            'cidade',
            'codigo_municipio_ibge',
            'uf',
            'cep',
            'telefone',
            'telefone_alternativo',
            'email_comercial',
            'email_financeiro',
            'email_fiscal',
            'contato_responsavel',
            'fornecedor_vinculado',
            'fornecedor_vinculado_nome',
            'cliente_faturamento',
            'cliente_faturamento_nome',
            'ativo',
            'observacoes',
            'total_filiais_autorizadas',
            'total_contratos',
            'criado_em',
            'atualizado_em',
        ]
        read_only_fields = [
            'id',
            'fornecedor_vinculado_nome',
            'cliente_faturamento_nome',
            'total_filiais_autorizadas',
            'total_contratos',
            'criado_em',
            'atualizado_em',
        ]
        extra_kwargs = {
            'razao_social': {'required': False},
            'cnpj': {'required': False},
        }

    def validate(self, attrs):
        fornecedor = attrs.get('fornecedor_vinculado')
        if self.instance is None and fornecedor is not None:
            # Permite preencher automaticamente a partir do fornecedor vinculado quando não informado.
            mapa_heranca = {
                'razao_social': fornecedor.razao_social,
                'nome_fantasia': fornecedor.nome_fantasia,
                'cnpj': fornecedor.cnpj,
                'ie': fornecedor.ie,
                'inscricao_municipal': fornecedor.inscricao_municipal,
                'cnae': fornecedor.cnae,
                'regime_tributario': fornecedor.regime_tributario,
                'logradouro': fornecedor.logradouro,
                'numero': fornecedor.numero,
                'complemento': fornecedor.complemento,
                'bairro': fornecedor.bairro,
                'cidade': fornecedor.cidade,
                'uf': fornecedor.uf,
                'cep': fornecedor.cep,
                'telefone': fornecedor.telefone,
                'telefone_alternativo': fornecedor.telefone_alternativo,
                'contato_responsavel': fornecedor.contato_responsavel,
                'email_comercial': fornecedor.email,
                'email_financeiro': fornecedor.email,
                'email_fiscal': fornecedor.email_nf or fornecedor.email,
            }
            for campo, valor in mapa_heranca.items():
                if not attrs.get(campo) and valor:
                    attrs[campo] = valor

        razao = attrs.get('razao_social', getattr(self.instance, 'razao_social', ''))
        cnpj = attrs.get('cnpj', getattr(self.instance, 'cnpj', ''))
        if not (razao or '').strip():
            raise serializers.ValidationError({'razao_social': 'Informe a razão social.'})
        if not (cnpj or '').strip():
            raise serializers.ValidationError({'cnpj': 'Informe o CNPJ.'})
        attrs['cnpj'] = self.validate_cnpj(cnpj)
        return attrs

    def validate_cnpj(self, value: str) -> str:
        norm = normalizar_cnpj(value)
        if not validar_cnpj(norm):
            raise serializers.ValidationError('CNPJ inválido.')
        qs = EmpresaRepresentada.objects.filter(cnpj=norm)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('Já existe uma empresa representada cadastrada com este CNPJ.')
        return norm

    def validate_codigo_municipio_ibge(self, value: str) -> str:
        if not value:
            return ''
        cod = ''.join(ch for ch in str(value) if ch.isdigit())
        if len(cod) != 7:
            raise serializers.ValidationError('Código IBGE do município deve conter exatamente 7 dígitos.')
        return cod


class EmpresaRepresentadaDetailSerializer(EmpresaRepresentadaListSerializer):
    filiais_autorizadas = FilialRepresentadaAutorizadaSerializer(many=True, read_only=True)
    contatos = ContatoRepresentadaSerializer(many=True, read_only=True)

    class Meta(EmpresaRepresentadaListSerializer.Meta):
        fields = EmpresaRepresentadaListSerializer.Meta.fields + [
            'filiais_autorizadas',
            'contatos',
        ]
