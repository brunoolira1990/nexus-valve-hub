"""Modelos de cadastro de Empresas Representadas, filiais autorizadas, contatos e sequências."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.cadastros.utils import normalizar_cnpj, validar_cnpj_django
from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class EmpresaRepresentada(models.Model):
    """Empresa representada (fabricante/contratante) no módulo de Representação Comercial."""

    razao_social = models.CharField(max_length=255)
    nome_fantasia = models.CharField(max_length=255, blank=True)
    cnpj = models.CharField(
        max_length=20,
        unique=True,
        validators=[validar_cnpj_django],
    )
    ie = models.CharField(max_length=32, blank=True)
    inscricao_municipal = models.CharField(max_length=32, blank=True)
    cnae = models.CharField(max_length=20, blank=True)
    regime_tributario = models.CharField(max_length=64, blank=True)

    # Endereço fiscal (usado quando a representada figura como tomadora da NFS-e de comissão)
    logradouro = models.CharField(max_length=255, blank=True)
    numero = models.CharField(max_length=32, blank=True)
    complemento = models.CharField(max_length=128, blank=True)
    bairro = models.CharField(max_length=128, blank=True)
    cidade = models.CharField(max_length=128, blank=True)
    codigo_municipio_ibge = models.CharField(
        max_length=7,
        blank=True,
        help_text='Código IBGE de 7 dígitos do município do endereço fiscal (uso em NFS-e).',
    )
    uf = models.CharField(max_length=2, blank=True)
    cep = models.CharField(max_length=16, blank=True)

    # Canais de contato
    telefone = models.CharField(max_length=64, blank=True)
    telefone_alternativo = models.CharField(max_length=64, blank=True)
    email_comercial = models.EmailField(blank=True)
    email_financeiro = models.EmailField(blank=True)
    email_fiscal = models.EmailField(blank=True)
    contato_responsavel = models.CharField(max_length=255, blank=True)

    # Vínculos opcionais com cadastros existentes (somente referência, sem alterar cadastros legados)
    fornecedor_vinculado = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='representadas_vinculadas',
        help_text='Vínculo opcional quando a representada também existe como fornecedor.',
    )
    cliente_faturamento = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='representadas_faturamento',
        help_text=(
            'Cadastro de cliente/tomador correspondente à própria Empresa Representada para '
            'faturamento de comissão/ponte financeira (não confundir com o cliente final da mercadoria).'
        ),
    )

    ativo = models.BooleanField(default=True, db_index=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='representadas_criadas',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='representadas_atualizadas',
    )

    class Meta:
        ordering = ['razao_social']
        verbose_name = 'Empresa representada'
        verbose_name_plural = 'Empresas representadas'
        permissions = [
            ('gerenciar_contratos', 'Pode gerenciar representadas e contratos de representação'),
            ('operar_pedidos', 'Pode operar pedidos de representação'),
            ('importar_xml_terceiros', 'Pode importar XMLs de terceiros na representação'),
            ('acessar_xml_original', 'Pode visualizar e baixar arquivos XML originais da representação'),
            ('autorizar_excecao_xml', 'Pode autorizar exceções de validação de XML na representação'),
            ('gerenciar_vinculos_faturamento', 'Pode vincular e corrigir vínculos de faturamento na representação'),
            ('registrar_eventos_comerciais', 'Pode registrar eventos comerciais na representação'),
            ('aprovar_eventos_comerciais', 'Pode aprovar eventos comerciais na representação'),
            ('registrar_eventos_financeiros', 'Pode registrar eventos financeiros de operação na representação'),
            ('fechar_comissoes', 'Pode fechar e reabrir períodos de comissão'),
            ('parametrizar_tributos', 'Pode parametrizar tributos de representação'),
            ('gerenciar_nfse', 'Pode gerenciar NFS-e de comissão'),
            ('conciliar_recebimentos', 'Pode conciliar recebimentos de comissão'),
            ('visualizar_relatorios', 'Pode visualizar relatórios de representação'),
        ]

    def __str__(self) -> str:
        return self.razao_social

    def clean(self) -> None:
        super().clean()
        norm = normalizar_cnpj(self.cnpj)
        if not norm:
            raise ValidationError({'cnpj': 'Informe um CNPJ válido.'})
        if self.codigo_municipio_ibge:
            cod = ''.join(ch for ch in str(self.codigo_municipio_ibge) if ch.isdigit())
            if len(cod) != 7:
                raise ValidationError({'codigo_municipio_ibge': 'Código IBGE do município deve conter 7 dígitos.'})
            self.codigo_municipio_ibge = cod
        if self.uf:
            self.uf = self.uf.strip().upper()

    def save(self, *args, **kwargs):
        self.cnpj = normalizar_cnpj(self.cnpj)
        if self.uf:
            self.uf = self.uf.strip().upper()
        if self.codigo_municipio_ibge:
            self.codigo_municipio_ibge = ''.join(ch for ch in str(self.codigo_municipio_ibge) if ch.isdigit())[:7]
        super().save(*args, **kwargs)


class FilialRepresentadaAutorizada(models.Model):
    """CNPJs de filiais/unidades fabris da representada autorizadas a faturar sob seus contratos."""

    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.CASCADE,
        related_name='filiais_autorizadas',
    )
    identificacao = models.CharField(
        max_length=120,
        blank=True,
        help_text='Apelido ou identificação da filial/unidade (ex.: Unidade Fabril).',
    )
    razao_social = models.CharField(max_length=255)
    cnpj = models.CharField(
        max_length=20,
        validators=[validar_cnpj_django],
    )
    ie = models.CharField(max_length=32, blank=True)
    cidade = models.CharField(max_length=128, blank=True)
    uf = models.CharField(max_length=2, blank=True)
    ativo = models.BooleanField(default=True, db_index=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['razao_social', 'id']
        verbose_name = 'Filial autorizada da representada'
        verbose_name_plural = 'Filiais autorizadas da representada'
        constraints = [
            models.UniqueConstraint(
                fields=['representada', 'cnpj'],
                name='rep_filial_repr_cnpj_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.razao_social} ({self.cnpj})'

    def save(self, *args, **kwargs):
        self.cnpj = normalizar_cnpj(self.cnpj)
        if self.uf:
            self.uf = self.uf.strip().upper()
        super().save(*args, **kwargs)


class ContatoRepresentada(models.Model):
    class Tipo(models.TextChoices):
        COMERCIAL = 'COMERCIAL', 'Comercial'
        FINANCEIRO = 'FINANCEIRO', 'Financeiro'
        FISCAL = 'FISCAL', 'Fiscal'
        FATURAMENTO = 'FATURAMENTO', 'Faturamento'
        OUTRO = 'OUTRO', 'Outro'

    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.CASCADE,
        related_name='contatos',
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.COMERCIAL)
    nome = models.CharField(max_length=255)
    cargo = models.CharField(max_length=120, blank=True)
    telefone = models.CharField(max_length=64, blank=True)
    celular = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    principal = models.BooleanField(default=False)
    recebe_fechamento = models.BooleanField(default=False)
    recebe_nfse = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['tipo', '-principal', 'nome', 'id']
        verbose_name = 'Contato da representada'
        verbose_name_plural = 'Contatos da representada'

    def __str__(self) -> str:
        return f'{self.nome} ({self.get_tipo_display()})'


class SequenciaRepresentacao(models.Model):
    """Sequência diária transacional isolada para documentos do módulo de Representação.

    Multiempresa: a sequência é por empresa prestadora (cada empresa tem
    sua série diária). Linhas legadas e chamadas sem empresa caem na
    empresa padrão (Nexus) via ``default``.
    """

    class Tipo(models.TextChoices):
        CONTRATO = 'CONTRATO', 'Contrato de Representação'
        PEDIDO = 'PEDIDO', 'Pedido de Representação'
        FECHAMENTO = 'FECHAMENTO', 'Fechamento de Comissão'
        CONTA_RECEBER = 'CONTA_RECEBER', 'Conta a Receber de Comissão'
        RPS = 'RPS', 'RPS NFS-e de Comissão'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='sequencias_representacao',
        default=empresa_padrao_pk,
    )
    tipo = models.CharField(max_length=24, choices=Tipo.choices)
    data_referencia = models.DateField()
    proximo_numero = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = 'Sequência de representação'
        verbose_name_plural = 'Sequências de representação'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'tipo', 'data_referencia'],
                name='rep_seq_emp_tipo_data_uniq',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.tipo} {self.data_referencia} -> {self.proximo_numero}'
