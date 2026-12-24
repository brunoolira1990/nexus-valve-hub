"""Modelos de configuração e emissão/registro de NFS-e de Comissões (Etapa 5)."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.cadastros.utils import normalizar_cnpj
from apps.representacao.models.comissao import FechamentoComissao
from apps.representacao.models.custodia_xml import ArquivoXmlRepresentacao
from apps.representacao.models.representada import EmpresaRepresentada
from apps.representacao.models.tributacao import ParametroTributarioRepresentacao

STATUS_NFSE_ATIVOS = (
    'RASCUNHO',
    'RPS_GERADO',
    'AGUARDANDO_EMISSAO_EXTERNA',
    'AUTORIZADA',
)


class ConfiguracaoNfseEmpresa(models.Model):
    """
    Configuração municipal / de provedor de NFS-e por Empresa Prestadora.

    Suporta `MANUAL_EXTERNO` com controle estruturado de RPS/DPS e arquitetura plugável
    para futuros adapters municipais/Padrão Nacional.
    """

    class ProvedorNfse(models.TextChoices):
        MANUAL_EXTERNO = 'MANUAL_EXTERNO', 'Manual / Emissão externa (com RPS/DPS estruturado)'
        PADRAO_NACIONAL_DPS = 'PADRAO_NACIONAL_DPS', 'Padrão Nacional NFS-e / DPS (adapter futuro)'
        ABRASF_MUNICIPAL = 'ABRASF_MUNICIPAL', 'ABRASF Municipal (adapter futuro)'
        PLUGAVEL_FUTURO = 'PLUGAVEL_FUTURO', 'Provedor customizado (adapter futuro)'

    class Ambiente(models.TextChoices):
        HOMOLOGACAO = 'HOMOLOGACAO', 'Homologação'
        PRODUCAO = 'PRODUCAO', 'Produção'

    empresa = models.OneToOneField(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='configuracao_nfse_representacao',
    )
    provedor_nfse = models.CharField(
        max_length=32,
        choices=ProvedorNfse.choices,
        default=ProvedorNfse.MANUAL_EXTERNO,
    )
    ambiente = models.CharField(
        max_length=16,
        choices=Ambiente.choices,
        default=Ambiente.HOMOLOGACAO,
    )
    padrao_layout = models.CharField(
        max_length=64,
        blank=True,
        help_text='Identificador do padrão/leiaute municipal ou nacional adotado (ex.: NFS-e Nacional DPS, ABRASF 2.04).',
    )
    codigo_municipio_ibge = models.CharField(max_length=7, blank=True)
    inscricao_municipal_prestador = models.CharField(max_length=32, blank=True)
    usa_controle_rps_dps = models.BooleanField(default=True)
    serie_rps = models.CharField(max_length=10, blank=True)
    proximo_numero_rps = models.PositiveIntegerField(default=1)
    template_discriminacao_padrao = models.TextField(
        blank=True,
        help_text=(
            'Modelo opcional de discriminação dos serviços. Placeholders aceitos: '
            '{numero_fechamento}, {competencia}, {representada}, {valor_bruto}.'
        ),
    )
    parametros_provedor_json = models.JSONField(default=dict, blank=True)
    ativo = models.BooleanField(default=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='configuracoes_nfse_rep_atualizadas',
    )

    class Meta:
        verbose_name = 'Configuração de NFS-e da empresa (representação)'
        verbose_name_plural = 'Configurações de NFS-e das empresas (representação)'

    def __str__(self) -> str:
        return f'NFS-e {self.empresa.razao_social} ({self.provedor_nfse})'

    def clean(self) -> None:
        super().clean()
        if self.codigo_municipio_ibge:
            dig = ''.join(ch for ch in str(self.codigo_municipio_ibge) if ch.isdigit())
            if len(dig) != 7:
                raise ValidationError(
                    {'codigo_municipio_ibge': 'Código IBGE do município deve conter 7 dígitos.'}
                )
            self.codigo_municipio_ibge = dig


class NfseComissao(models.Model):
    """
    NFS-e de prestação de serviços de representação comercial vinculada a um FechamentoComissao.

    Regras invioláveis:
    - O tomador é SEMPRE a Empresa Representada contratante (ou tomador contratual customizado
      definido na versão contratual/fechamento), nunca o cliente final comprador da mercadoria.
    - No máximo uma NFS-e ativa por fechamento (garantido pela constraint parcial no banco).
    - XMLs de RPS/DPS, NFS-e autorizada e cancelamento são custodiados de forma imutável em
      `ArquivoXmlRepresentacao`.
    """

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        RPS_GERADO = 'RPS_GERADO', 'RPS/DPS estruturado'
        AGUARDANDO_EMISSAO_EXTERNA = 'AGUARDANDO_EMISSAO_EXTERNA', 'Aguardando emissão externa'
        AUTORIZADA = 'AUTORIZADA', 'Autorizada / Emitida'
        SUBSTITUIDA = 'SUBSTITUIDA', 'Substituída'
        CANCELADA = 'CANCELADA', 'Cancelada'
        REJEITADA = 'REJEITADA', 'Rejeitada'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='nfses_comissao_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='nfses_comissao',
    )
    fechamento = models.ForeignKey(
        FechamentoComissao,
        on_delete=models.PROTECT,
        related_name='nfses',
    )
    parametro_tributario = models.ForeignKey(
        ParametroTributarioRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nfses_comissao',
    )
    contrato = models.ForeignKey(
        'representacao.ContratoRepresentacao',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao',
        help_text=(
            'Contrato de representação que originou a comissão/NFS-e '
            '(rastreabilidade contrato <-> fechamento <-> NFS-e).'
        ),
    )
    vendedor = models.ForeignKey(
        'comercial.Vendedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao_representacao',
        help_text=(
            'Vendedor (interno/externo, Onda 2 Módulo 4) vinculado opcionalmente '
            'à comissão desta NFS-e; vazio = sem vínculo.'
        ),
    )
    configuracao_nfse = models.ForeignKey(
        ConfiguracaoNfseEmpresa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao',
    )
    nfse_substituida = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_substitutas',
    )

    # Custódia imutável de XMLs
    arquivo_xml_rps = models.ForeignKey(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nfses_como_rps',
    )
    arquivo_xml_autorizado = models.ForeignKey(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nfses_como_autorizada',
    )
    arquivo_xml_cancelamento = models.ForeignKey(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nfses_como_cancelamento',
    )

    provedor_utilizado = models.CharField(
        max_length=32,
        default=ConfiguracaoNfseEmpresa.ProvedorNfse.MANUAL_EXTERNO,
    )
    ambiente = models.CharField(
        max_length=16,
        default=ConfiguracaoNfseEmpresa.Ambiente.HOMOLOGACAO,
    )
    numero_rps = models.CharField(max_length=40, blank=True, db_index=True)
    serie_rps = models.CharField(max_length=10, blank=True)
    numero_nfse = models.CharField(max_length=40, blank=True, db_index=True)
    codigo_verificacao = models.CharField(max_length=64, blank=True)
    chave_nfse_nacional = models.CharField(max_length=64, blank=True, db_index=True)
    link_consulta_externa = models.URLField(max_length=500, blank=True)

    competencia = models.DateField(db_index=True)
    data_emissao_rps = models.DateTimeField(null=True, blank=True)
    data_emissao_nfse = models.DateTimeField(null=True, blank=True, db_index=True)

    # Tomador explícito do serviço (congelado a partir do contrato/fechamento)
    tomador_modo = models.CharField(max_length=36, default='REPRESENTADA')
    tomador_razao_social = models.CharField(max_length=255)
    tomador_cnpj = models.CharField(max_length=20, db_index=True)
    tomador_im = models.CharField(max_length=32, blank=True)
    tomador_email = models.EmailField(blank=True)
    tomador_endereco_json = models.JSONField(default=dict, blank=True)

    # Classificação fiscal e discriminação
    codigo_servico_lc116 = models.CharField(max_length=16, blank=True)
    codigo_tributacao_municipio = models.CharField(max_length=32, blank=True)
    codigo_cnae = models.CharField(max_length=20, blank=True)
    codigo_nbs = models.CharField(max_length=16, blank=True)
    municipio_incidencia_ibge = models.CharField(max_length=7, blank=True)
    discriminacao_servicos = models.TextField()

    # Valores e memória tributária congelados
    valor_servicos = models.DecimalField(max_digits=14, decimal_places=2)
    valor_deducoes = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    base_calculo_iss = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    aliquota_iss = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal('0'))
    valor_iss = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    iss_retido = models.BooleanField(default=False)

    valor_irrf_retido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_pis_retido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_cofins_retido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_csll_retido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_inss_retido = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    total_retencoes = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    valor_ibs_estimado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_cbs_estimado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_liquido_nfse = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    calculo_tributario_json = models.JSONField(default=dict, blank=True)
    payload_rps_json = models.JSONField(default=dict, blank=True)

    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.RASCUNHO,
        db_index=True,
    )
    motivo_cancelamento = models.TextField(blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao_canceladas',
    )
    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao_criadas',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfses_comissao_atualizadas',
    )

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'NFS-e de comissão (representação)'
        verbose_name_plural = 'NFS-e de comissões (representação)'
        constraints = [
            models.UniqueConstraint(
                fields=['fechamento'],
                condition=Q(status__in=STATUS_NFSE_ATIVOS),
                name='rep_nfse_uma_ativa_por_fech_uniq',
            ),
            models.CheckConstraint(
                condition=Q(valor_servicos__gt=Decimal('0')),
                name='rep_nfse_vl_serv_gt_zero_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['empresa', 'representada', 'status'],
                name='rep_nfse_emp_rep_st_idx',
            ),
        ]

    def __str__(self) -> str:
        ident = self.numero_nfse or self.numero_rps or f'#{self.pk}'
        return f'NFS-e {ident} ({self.fechamento.numero} · {self.get_status_display()})'

    @property
    def eh_editavel(self) -> bool:
        return self.status in (
            self.Status.RASCUNHO,
            self.Status.RPS_GERADO,
            self.Status.AGUARDANDO_EMISSAO_EXTERNA,
        )

    def save(self, *args, **kwargs):
        if self.tomador_cnpj:
            self.tomador_cnpj = normalizar_cnpj(self.tomador_cnpj)
        super().save(*args, **kwargs)


class NfseComissaoEvento(models.Model):
    """Trilha append-only dos eventos de ciclo de vida da NFS-e de comissão."""

    class TipoEvento(models.TextChoices):
        PREPARACAO = 'PREPARACAO', 'Preparação do rascunho'
        EDICAO = 'EDICAO', 'Edição de discriminação/dados'
        GERACAO_RPS = 'GERACAO_RPS', 'Geração de RPS/DPS estruturado'
        REGISTRO_EXTERNO = 'REGISTRO_EXTERNO', 'Registro de NFS-e emitida externamente'
        ANEXO_XML = 'ANEXO_XML', 'Custódia de XML anexado'
        CANCELAMENTO = 'CANCELAMENTO', 'Cancelamento da NFS-e'
        SUBSTITUICAO = 'SUBSTITUICAO', 'Substituição da NFS-e'
        REJEICAO = 'REJEICAO', 'Rejeição pelo provedor'

    nfse = models.ForeignKey(
        NfseComissao,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    tipo_evento = models.CharField(
        max_length=28,
        choices=TipoEvento.choices,
        db_index=True,
    )
    status_anterior = models.CharField(max_length=32, blank=True)
    status_novo = models.CharField(max_length=32, blank=True)
    descricao = models.CharField(max_length=255)
    motivo = models.TextField(blank=True)
    dados_json = models.JSONField(default=dict, blank=True)
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_nfse_comissao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Evento de NFS-e de comissão'
        verbose_name_plural = 'Eventos de NFS-e de comissões'

    def __str__(self) -> str:
        return f'NFS-e #{self.nfse_id} [{self.tipo_evento}]'
