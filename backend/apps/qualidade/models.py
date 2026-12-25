from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
import re

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar

_RE_CQ_NUMERO_AUTO = re.compile(r'^CQ-(\d{8})-(\d{4})$', re.I)
_RE_CQ_NUMERO_AUTO_COMPACTO = re.compile(r'^CQ(\d{8})(\d{4})$', re.I)


def _split_numero_serie(numero: str, serie: str) -> tuple[str, str]:
    n = (numero or '').strip()
    s = (serie or '').strip()
    if '/' in n:
        partes = [p.strip() for p in n.split('/') if p.strip()]
        if partes:
            n = partes[0]
            if len(partes) > 1 and not s:
                s = partes[1]
    return n, s


def _normalize_numero_cq(numero: str) -> str:
    cleaned = (numero or '').strip().upper().replace(' ', '').replace('-', '')
    while cleaned.startswith('CQCQ'):
        cleaned = cleaned[2:]
    if not cleaned:
        return ''
    if not cleaned.startswith('CQ'):
        cleaned = f'CQ{cleaned}'
    return cleaned


def is_numero_cq_formato_automatico(numero: str | None) -> bool:
    raw = (numero or '').strip().upper()
    if not raw:
        return False
    if _RE_CQ_NUMERO_AUTO.match(raw):
        return True
    compacto = _normalize_numero_cq(raw)
    return bool(_RE_CQ_NUMERO_AUTO_COMPACTO.match(compacto))


def formatar_numero_cq_exibicao(numero: str) -> str:
    """Exibe CQ-AAAAMMDD-NNNN para numeração automática; preserva legado (ex.: CQ300)."""
    raw = (numero or '').strip().upper()
    if not raw:
        return ''
    m = _RE_CQ_NUMERO_AUTO.match(raw)
    if m:
        return f'CQ-{m.group(1)}-{m.group(2)}'
    compacto = _normalize_numero_cq(raw)
    m2 = _RE_CQ_NUMERO_AUTO_COMPACTO.match(compacto)
    if m2:
        return f'CQ-{m2.group(1)}-{m2.group(2)}'
    return compacto


def normalizar_numero_cq_armazenamento(numero: str) -> str:
    """Normaliza número para persistência sem quebrar formato automático com hífens."""
    raw = (numero or '').strip()
    if not raw:
        return ''
    if is_numero_cq_formato_automatico(raw):
        return raw.upper()
    numero_base, _ = _split_numero_serie(raw, '')
    return _normalize_numero_cq(numero_base)


class Certificado(models.Model):
    nf_saida = models.OneToOneField(
        'fiscal.NFeSaida',
        on_delete=models.CASCADE,
        related_name='certificado',
    )
    arquivo = models.FileField(upload_to='certificados/%Y/%m/')
    gerado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-gerado_em']


class CertificadoQualidade(models.Model):
    class Status(models.TextChoices):
        RASCUNHO = 'rascunho', 'Rascunho'
        EMITIDO = 'emitido', 'Emitido'
        CANCELADO = 'cancelado', 'Cancelado'
        SUBSTITUIDO = 'substituido', 'Substituído'

    class TipoCertificado(models.TextChoices):
        PADRAO_POR_NFE = 'PADRAO_POR_NFE', 'Padrão por NF-e'
        VALVULA_COMPONENTES = 'VALVULA_COMPONENTES', 'Válvula por componentes'

    numero = models.CharField(max_length=32, blank=True)
    serie = models.CharField(max_length=16, blank=True)
    # Multiempresa: empresa emissora do certificado. Default = empresa
    # padrão (Nexus); com nota_fiscal vinculada, herda a empresa_emitente
    # da NF (ver save()).
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='certificados_qualidade',
        default=empresa_padrao_pk,
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_qualidade',
    )
    cliente_nome_snapshot = models.CharField(max_length=255, blank=True)
    cliente_cnpj_snapshot = models.CharField(max_length=32, blank=True)
    pedido_cliente = models.CharField(max_length=120, blank=True)
    nota_fiscal_numero = models.CharField(max_length=64, blank=True)
    nota_fiscal = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_qualidade',
    )
    nota_fiscal_historica = models.ForeignKey(
        'fiscal.NFeSaidaHistoricaImportada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_qualidade',
    )
    data_emissao = models.DateField(null=True, blank=True)
    observacoes = models.TextField(blank=True)
    texto_padrao = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RASCUNHO)
    tipo_certificado = models.CharField(
        max_length=32,
        choices=TipoCertificado.choices,
        default=TipoCertificado.PADRAO_POR_NFE,
    )
    rastreabilidade_status_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Snapshot do status de rastreabilidade no momento da emissão. '
            'Usado para congelar a avaliação em CQs emitidos.'
        ),
    )
    substituido_por = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='substitui',
        help_text='Versão mais recente que substituiu este CQ (reemissão).',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero', 'serie'],
                name='uq_certificado_qualidade_emp_numero_serie',
                condition=~Q(numero=''),
            ),
        ]

    def save(self, *args, **kwargs):
        # Multiempresa: CQ vinculado a NF pertence à empresa emitente da
        # NF (operacional ou histórica); sem NF, mantém a empresa
        # informada/default (Nexus).
        emitente_id = None
        if self.nota_fiscal_id:
            from apps.fiscal.models import NFeSaida

            emitente_id = (
                NFeSaida.objects.filter(pk=self.nota_fiscal_id)
                .values_list('empresa_emitente_id', flat=True)
                .first()
            )
        elif self.nota_fiscal_historica_id:
            from apps.fiscal.models import NFeSaidaHistoricaImportada

            emitente_id = (
                NFeSaidaHistoricaImportada.objects.filter(
                    pk=self.nota_fiscal_historica_id
                )
                .values_list('empresa_emitente_id', flat=True)
                .first()
            )
        if emitente_id:
            self.empresa_id = emitente_id
        elif not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        update_fields = kwargs.get('update_fields')
        if update_fields and 'empresa' not in update_fields:
            kwargs['update_fields'] = list(update_fields) + ['empresa']
        super().save(*args, **kwargs)

    @property
    def numero_formatado(self) -> str:
        numero_base, serie_base = _split_numero_serie(self.numero, self.serie)
        numero_norm = formatar_numero_cq_exibicao(numero_base)
        if not numero_norm:
            return ''
        if serie_base:
            return f'{numero_norm}/{serie_base}'
        return numero_norm



    def reemitir(self):
        """Cria um novo CQ clonando este (itens + componentes + corridas), incrementa serie,
        e marca este como SUBSTITUIDO apontando para o novo.

        Retorna o novo CertificadoQualidade (status RASCUNHO).
        """
        from django.db import transaction
        from apps.qualidade.services.numeracao_certificado_qualidade import (
            proxima_serie,
            gerar_numero_certificado_qualidade,
        )
        from apps.qualidade.models import (
            ItemCertificadoQualidade,
            ItemCertificadoQualidadeComponente,
            ItemCertificadoQualidadeCorrida,
        )

        with transaction.atomic():
            novo = CertificadoQualidade.objects.create(
                numero=gerar_numero_certificado_qualidade(empresa=self.empresa_id),
                serie=proxima_serie(self.serie),
                empresa_id=self.empresa_id,
                cliente=self.cliente,
                cliente_nome_snapshot=self.cliente_nome_snapshot,
                cliente_cnpj_snapshot=self.cliente_cnpj_snapshot,
                pedido_cliente=self.pedido_cliente,
                nota_fiscal_numero=self.nota_fiscal_numero,
                nota_fiscal=self.nota_fiscal,
                nota_fiscal_historica=self.nota_fiscal_historica,
                data_emissao=self.data_emissao,
                observacoes=self.observacoes,
                texto_padrao=self.texto_padrao,
                status=CertificadoQualidade.Status.RASCUNHO,
                tipo_certificado=self.tipo_certificado,
            )

            for item_orig in self.itens.all():
                item_novo = ItemCertificadoQualidade.objects.create(
                    certificado=novo,
                    ordem=item_orig.ordem,
                    produto=item_orig.produto,
                    codigo_produto=item_orig.codigo_produto,
                    descricao_material=item_orig.descricao_material,
                    quantidade=item_orig.quantidade,
                    unidade=item_orig.unidade,
                    norma=item_orig.norma,
                    corrida=item_orig.corrida,
                    lote=item_orig.lote,
                    tipo_dados_tecnicos=item_orig.tipo_dados_tecnicos,
                    ncm=item_orig.ncm,
                    observacoes_item=item_orig.observacoes_item,
                    composicao_json=dict(item_orig.composicao_json or {}),
                    ensaio_tracao_json=dict(item_orig.ensaio_tracao_json or {}),
                    ensaio_impacto_json=dict(item_orig.ensaio_impacto_json or {}),
                    certificado_fornecedor_origem_id=item_orig.certificado_fornecedor_origem_id,
                    item_certificado_fornecedor_origem_id=item_orig.item_certificado_fornecedor_origem_id,
                    fornecedor_nome_snapshot=item_orig.fornecedor_nome_snapshot,
                    nf_entrada_snapshot=item_orig.nf_entrada_snapshot,
                    codigo_item_fornecedor_snapshot=item_orig.codigo_item_fornecedor_snapshot,
                    descricao_item_fornecedor_snapshot=item_orig.descricao_item_fornecedor_snapshot,
                    numero_certificado_fornecedor_item_snapshot=item_orig.numero_certificado_fornecedor_item_snapshot,
                    corrida_snapshot=item_orig.corrida_snapshot,
                    lote_snapshot=item_orig.lote_snapshot,
                    produto_snapshot=dict(item_orig.produto_snapshot or {}),
                    origem_rastreabilidade_tipo=item_orig.origem_rastreabilidade_tipo,
                    origem_status_tecnico=item_orig.origem_status_tecnico,
                    origem_observacoes=item_orig.origem_observacoes,
                    incluir_no_certificado=item_orig.incluir_no_certificado,
                    motivo_nao_inclusao=item_orig.motivo_nao_inclusao,
                    observacao_nao_inclusao=item_orig.observacao_nao_inclusao,
                )

                for comp_orig in item_orig.componentes.all():
                    ItemCertificadoQualidadeComponente.objects.create(
                        item_certificado=item_novo,
                        ordem=comp_orig.ordem,
                        nome_componente=comp_orig.nome_componente,
                        descricao_componente=comp_orig.descricao_componente,
                        norma=comp_orig.norma,
                        corrida=comp_orig.corrida,
                        revisao_corrida=comp_orig.revisao_corrida,
                        numero_certificado_fornecedor_componente_snapshot=comp_orig.numero_certificado_fornecedor_componente_snapshot,
                        quantidade=comp_orig.quantidade,
                        composicao_json=dict(comp_orig.composicao_json or {}),
                        ensaio_tracao_json=dict(comp_orig.ensaio_tracao_json or {}),
                        ensaio_impacto_json=dict(comp_orig.ensaio_impacto_json or {}),
                        observacoes=comp_orig.observacoes,
                        ativo=comp_orig.ativo,
                    )

                for corr_orig in item_orig.corridas_adicionais.all():
                    ItemCertificadoQualidadeCorrida.objects.create(
                        item_certificado=item_novo,
                        ordem=corr_orig.ordem,
                        corrida=corr_orig.corrida,
                        lote=corr_orig.lote,
                        quantidade=corr_orig.quantidade,
                        composicao_json=dict(corr_orig.composicao_json or {}),
                        ensaio_tracao_json=dict(corr_orig.ensaio_tracao_json or {}),
                        ensaio_impacto_json=dict(corr_orig.ensaio_impacto_json or {}),
                    )

            self.substituido_por = novo
            self.status = CertificadoQualidade.Status.SUBSTITUIDO
            self.save(update_fields=['substituido_por', 'status'])

        return novo

class ItemCertificadoQualidade(models.Model):
    class TipoDadosTecnicos(models.TextChoices):
        PADRAO_ITEM = 'PADRAO_ITEM', 'Dados por item'
        VALVULA_COMPONENTES = 'VALVULA_COMPONENTES', 'Dados por componentes de válvula'

    certificado = models.ForeignKey(
        CertificadoQualidade,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    ordem = models.PositiveIntegerField(default=1)
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_certificado_qualidade',
    )
    codigo_produto = models.CharField(max_length=128, blank=True)
    descricao_material = models.CharField(max_length=512, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    unidade = models.CharField(max_length=16, blank=True)
    norma = models.CharField(max_length=128, blank=True)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    tipo_dados_tecnicos = models.CharField(
        max_length=32,
        choices=TipoDadosTecnicos.choices,
        default=TipoDadosTecnicos.PADRAO_ITEM,
    )
    ncm = models.CharField(max_length=16, blank=True)
    observacoes_item = models.TextField(blank=True)
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    certificado_fornecedor_origem_id = models.PositiveIntegerField(null=True, blank=True)
    item_certificado_fornecedor_origem_id = models.PositiveIntegerField(null=True, blank=True)
    fornecedor_nome_snapshot = models.CharField(max_length=255, blank=True)
    nf_entrada_snapshot = models.CharField(max_length=64, blank=True)
    codigo_item_fornecedor_snapshot = models.CharField(max_length=128, blank=True)
    descricao_item_fornecedor_snapshot = models.CharField(max_length=512, blank=True)
    numero_certificado_fornecedor_item_snapshot = models.CharField(max_length=64, blank=True)
    corrida_snapshot = models.CharField(max_length=64, blank=True)
    lote_snapshot = models.CharField(max_length=64, blank=True)
    produto_snapshot = models.JSONField(default=dict, blank=True)
    origem_rastreabilidade_tipo = models.CharField(max_length=64, blank=True)
    origem_status_tecnico = models.CharField(max_length=64, blank=True)
    origem_observacoes = models.TextField(blank=True)
    incluir_no_certificado = models.BooleanField(default=True)
    motivo_nao_inclusao = models.CharField(max_length=128, blank=True)
    observacao_nao_inclusao = models.TextField(blank=True)

    class Meta:
        ordering = ['ordem', 'id']


class ItemCertificadoQualidadeComponente(models.Model):
    item_certificado = models.ForeignKey(
        ItemCertificadoQualidade,
        on_delete=models.CASCADE,
        related_name='componentes',
    )
    ordem = models.PositiveIntegerField(default=1)
    nome_componente = models.CharField(max_length=120)
    descricao_componente = models.CharField(max_length=255, blank=True)
    norma = models.CharField(max_length=128, blank=True)
    corrida = models.CharField(max_length=64, blank=True)
    revisao_corrida = models.CharField(max_length=64, blank=True)
    numero_certificado_fornecedor_componente_snapshot = models.CharField(max_length=64, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    observacoes = models.TextField(blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordem', 'id']


class CertificadoFornecedorEntrada(models.Model):
    class Status(models.TextChoices):
        RASCUNHO = 'rascunho', 'Rascunho'
        REGISTRADO = 'registrado', 'Registrado'
        CANCELADO = 'cancelado', 'Cancelado'

    numero_certificado_fornecedor = models.CharField(max_length=64, blank=True)
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_fornecedor_entrada',
    )
    fornecedor_nome_snapshot = models.CharField(max_length=255, blank=True)
    fornecedor_cnpj_snapshot = models.CharField(max_length=32, blank=True)
    nf_entrada_historica = models.ForeignKey(
        'fiscal.NFeEntradaHistoricaImportada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_fornecedor',
    )
    nf_entrada_operacional = models.ForeignKey(
        'fiscal.NFeEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_fornecedor',
    )
    numero_nf_entrada = models.CharField(max_length=64, blank=True)
    serie_nf_entrada = models.CharField(max_length=16, blank=True)
    data_nf_entrada = models.DateField(null=True, blank=True)
    empresa_destinataria = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='certificados_fornecedor_recebidos',
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RASCUNHO)
    observacoes = models.TextField(blank=True)
    arquivo_original = models.FileField(upload_to='certificados_fornecedor/%Y/%m/', null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em']


class ItemCertificadoFornecedorEntrada(models.Model):
    class TipoDadosTecnicos(models.TextChoices):
        PADRAO_ITEM = 'PADRAO_ITEM', 'Dados por item'
        VALVULA_COMPONENTES = 'VALVULA_COMPONENTES', 'Dados por componentes de válvula'

    certificado_fornecedor = models.ForeignKey(
        CertificadoFornecedorEntrada,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    ordem = models.PositiveIntegerField(default=1)
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_certificado_fornecedor_entrada',
    )
    codigo_produto = models.CharField(max_length=128, blank=True)
    descricao_material = models.CharField(max_length=512, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    unidade = models.CharField(max_length=16, blank=True)
    ncm = models.CharField(max_length=16, blank=True)
    norma = models.CharField(max_length=128, blank=True)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    numero_certificado_fornecedor_item = models.CharField(max_length=64, blank=True)
    data_certificado_fornecedor_item = models.DateField(null=True, blank=True)
    pagina_certificado_fornecedor = models.CharField(max_length=32, blank=True)
    observacao_origem_certificado = models.TextField(blank=True)
    tipo_dados_tecnicos = models.CharField(
        max_length=32,
        choices=TipoDadosTecnicos.choices,
        default=TipoDadosTecnicos.PADRAO_ITEM,
    )
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    observacoes_item = models.TextField(blank=True)
    ativo = models.BooleanField(default=True)
    item_conferencia = models.ForeignKey(
        'fiscal.ItemNFeEntradaConferencia',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_certificado_fornecedor',
    )
    origem_nfe_item_numero = models.PositiveSmallIntegerField(null=True, blank=True)
    origem_vinculada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['ordem', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['item_conferencia'],
                condition=models.Q(item_conferencia__isnull=False, ativo=True),
                name='uniq_item_cf_item_conferencia_ativo',
            ),
        ]


class ComponenteCertificadoFornecedorEntrada(models.Model):
    item_certificado_fornecedor = models.ForeignKey(
        ItemCertificadoFornecedorEntrada,
        on_delete=models.CASCADE,
        related_name='componentes',
    )
    ordem = models.PositiveIntegerField(default=1)
    nome_componente = models.CharField(max_length=120)
    descricao_componente = models.CharField(max_length=255, blank=True)
    norma = models.CharField(max_length=128, blank=True)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    revisao_corrida = models.CharField(max_length=64, blank=True)
    numero_certificado_fornecedor_componente = models.CharField(max_length=64, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    observacoes = models.TextField(blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordem', 'id']


class ItemCertificadoFornecedorCorrida(models.Model):
    item_certificado = models.ForeignKey(
        ItemCertificadoFornecedorEntrada,
        on_delete=models.CASCADE,
        related_name='corridas_adicionais',
    )
    ordem = models.PositiveSmallIntegerField(default=1)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordem', 'id']


class SequenciaCertificadoQualidade(models.Model):
    """Sequência diária CQ-AAAAMMDD-NNNN, por empresa emissora.

    Linhas legadas e chamadas sem empresa caem na empresa padrão
    (Nexus) via ``default``.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='sequencias_certificado_qualidade',
        default=empresa_padrao_pk,
    )
    data_referencia = models.DateField(db_index=True)
    proximo_numero = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = 'Sequência certificado de qualidade'
        verbose_name_plural = 'Sequências certificado de qualidade'
        ordering = ['-data_referencia']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'data_referencia'],
                name='uq_seq_cq_empresa_data',
            ),
        ]

    def __str__(self):
        return f'CQ {self.data_referencia} → próximo {self.proximo_numero}'


class ItemCertificadoQualidadeCorrida(models.Model):
    """Corridas adicionais por item de certificado de qualidade (A1 feature)."""

    item_certificado = models.ForeignKey(
        ItemCertificadoQualidade,
        on_delete=models.CASCADE,
        related_name='corridas_adicionais',
    )
    ordem = models.PositiveSmallIntegerField(default=1)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    composicao_json = models.JSONField(default=dict, blank=True)
    ensaio_tracao_json = models.JSONField(default=dict, blank=True)
    ensaio_impacto_json = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordem', 'id']


# ---------------------------------------------------------------------------
# RNC/RMA (Onda 2, Modulo 10)
#
# Registro de Nao Conformidade + autorizacao de devolucao/troca (RMA),
# sobre o que ja existia: certificados de qualidade/fornecedor (CQ/CF,
# este mesmo app), deposito/localizacao e movimentacao rastreavel do
# estoque avancado (M7), expedicao/canhoto (M5) e pedido/NF-e. O material
# devolvido entra em QUARENTENA (saldo proprio marcado, fora do
# disponivel) e so vira estoque bom apos inspecao. Nenhuma NF-e e
# emitida aqui: credito/vale/reenvio e registro operacional.
# ---------------------------------------------------------------------------


class OrigemRnc(models.TextChoices):
    CLIENTE = 'CLIENTE', 'Cliente'
    FORNECEDOR = 'FORNECEDOR', 'Fornecedor'
    INTERNO = 'INTERNO', 'Interno'


class MotivoRnc(models.TextChoices):
    DEFEITO_PRODUTO = 'DEFEITO_PRODUTO', 'Defeito do produto'
    DIVERGENCIA_ESPECIFICACAO = 'DIVERGENCIA_ESPECIFICACAO', 'Divergência de especificação'
    AVARIA_TRANSPORTE = 'AVARIA_TRANSPORTE', 'Avaria no transporte'
    EMBALAGEM = 'EMBALAGEM', 'Embalagem'
    QUANTIDADE_DIVERGENTE = 'QUANTIDADE_DIVERGENTE', 'Quantidade divergente'
    DOCUMENTACAO_CERTIFICADO = 'DOCUMENTACAO_CERTIFICADO', 'Documentação/certificado'
    ATRASO_ENTREGA = 'ATRASO_ENTREGA', 'Atraso de entrega'
    OUTRO = 'OUTRO', 'Outro'


class SeveridadeRnc(models.TextChoices):
    BAIXA = 'BAIXA', 'Baixa'
    MEDIA = 'MEDIA', 'Média'
    ALTA = 'ALTA', 'Alta'
    CRITICA = 'CRITICA', 'Crítica'


class DisposicaoRnc(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente de disposição'
    RETRABALHO = 'RETRABALHO', 'Retrabalho'
    DEVOLUCAO = 'DEVOLUCAO', 'Devolução'
    TROCA = 'TROCA', 'Troca'
    ACEITE_CONCESSAO = 'ACEITE_CONCESSAO', 'Aceite com concessão'
    DESCARTE = 'DESCARTE', 'Descarte'
    SEM_ACAO = 'SEM_ACAO', 'Sem ação (improcedente)'


class StatusRnc(models.TextChoices):
    ABERTA = 'ABERTA', 'Aberta'
    EM_ANALISE = 'EM_ANALISE', 'Em análise'
    AGUARDANDO_CLIENTE = 'AGUARDANDO_CLIENTE', 'Aguardando cliente'
    AGUARDANDO_FORNECEDOR = 'AGUARDANDO_FORNECEDOR', 'Aguardando fornecedor'
    EM_CORRECAO = 'EM_CORRECAO', 'Em correção'
    CONCLUIDA = 'CONCLUIDA', 'Concluída'
    CANCELADA = 'CANCELADA', 'Cancelada'


class RegistroNaoConformidade(models.Model):
    """RNC: nao conformidade de cliente, fornecedor ou interna."""

    numero = models.CharField(max_length=32, unique=True, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    origem = models.CharField(max_length=16, choices=OrigemRnc.choices)
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT, related_name='rncs',
    )
    quantidade_afetada = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    item_pedido_venda = models.ForeignKey(
        'comercial.ItemPedidoVenda', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rncs',
    )
    nfe_saida = models.ForeignKey(
        'fiscal.NFeSaida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    nfe_entrada = models.ForeignKey(
        'fiscal.NFeEntrada', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    expedicao = models.ForeignKey(
        'expedicao.Expedicao', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    canhoto = models.ForeignKey(
        'expedicao.CanhotoEntrega', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rncs',
    )
    certificado_qualidade = models.ForeignKey(
        CertificadoQualidade, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    corrida = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rncs',
    )
    titulo = models.CharField(max_length=200)
    descricao = models.TextField(blank=True)
    motivo = models.CharField(
        max_length=32, choices=MotivoRnc.choices, default=MotivoRnc.OUTRO,
    )
    severidade = models.CharField(
        max_length=16, choices=SeveridadeRnc.choices,
        default=SeveridadeRnc.MEDIA, db_index=True,
    )
    disposicao = models.CharField(
        max_length=24, choices=DisposicaoRnc.choices,
        default=DisposicaoRnc.PENDENTE,
    )
    status = models.CharField(
        max_length=24, choices=StatusRnc.choices,
        default=StatusRnc.ABERTA, db_index=True,
    )
    responsavel = models.CharField(max_length=160, blank=True)
    prazo_resolucao = models.DateField(null=True, blank=True)
    causa_raiz = models.TextField(blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rncs_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Registro de não conformidade (RNC)'
        verbose_name_plural = 'Registros de não conformidade (RNC)'
        indexes = [
            models.Index(fields=['empresa', 'status']),
            models.Index(fields=['origem', 'status']),
            models.Index(fields=['produto', 'status']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade_afetada__gte=0),
                name='ck_rnc_qtd_afetada_nao_neg',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.numero} — {self.titulo} [{self.status}]'


class TipoAcaoCorretiva(models.TextChoices):
    CONTENCAO = 'CONTENCAO', 'Contenção'
    CORRETIVA = 'CORRETIVA', 'Corretiva'
    PREVENTIVA = 'PREVENTIVA', 'Preventiva'


class StatusAcaoCorretiva(models.TextChoices):
    ABERTA = 'ABERTA', 'Aberta'
    EM_ANDAMENTO = 'EM_ANDAMENTO', 'Em andamento'
    CONCLUIDA = 'CONCLUIDA', 'Concluída'
    CANCELADA = 'CANCELADA', 'Cancelada'


class EficaciaAcaoCorretiva(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Aguardando verificação'
    EFICAZ = 'EFICAZ', 'Eficaz'
    NAO_EFICAZ = 'NAO_EFICAZ', 'Não eficaz'


class AcaoCorretiva(models.Model):
    """Plano de acao do RNC: contencao/corretiva/preventiva + eficacia."""

    rnc = models.ForeignKey(
        RegistroNaoConformidade, on_delete=models.CASCADE, related_name='acoes',
    )
    tipo = models.CharField(
        max_length=16, choices=TipoAcaoCorretiva.choices,
        default=TipoAcaoCorretiva.CORRETIVA,
    )
    descricao = models.TextField()
    responsavel = models.CharField(max_length=160, blank=True)
    prazo = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=StatusAcaoCorretiva.choices,
        default=StatusAcaoCorretiva.ABERTA, db_index=True,
    )
    concluida_em = models.DateTimeField(null=True, blank=True)
    eficacia = models.CharField(
        max_length=16, choices=EficaciaAcaoCorretiva.choices,
        default=EficaciaAcaoCorretiva.PENDENTE,
    )
    verificada_em = models.DateTimeField(null=True, blank=True)
    verificada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='acoes_corretivas_verificadas',
    )
    observacao_verificacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='acoes_corretivas_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['prazo', 'id']
        verbose_name = 'Ação corretiva'
        verbose_name_plural = 'Ações corretivas'
        indexes = [models.Index(fields=['status', 'prazo'])]

    def __str__(self) -> str:
        return f'Ação #{self.pk} do {self.rnc.numero} [{self.status}]'


class TipoRma(models.TextChoices):
    DEVOLUCAO_CLIENTE = 'DEVOLUCAO_CLIENTE', 'Devolução do cliente'
    TROCA_CLIENTE = 'TROCA_CLIENTE', 'Troca para o cliente'
    GARANTIA_FORNECEDOR = 'GARANTIA_FORNECEDOR', 'Garantia do fornecedor'
    DEVOLUCAO_FORNECEDOR = 'DEVOLUCAO_FORNECEDOR', 'Devolução ao fornecedor'


class StatusRma(models.TextChoices):
    AUTORIZADA = 'AUTORIZADA', 'Autorizada'
    AGUARDANDO_RECEBIMENTO = 'AGUARDANDO_RECEBIMENTO', 'Aguardando recebimento'
    RECEBIDA_PARCIAL = 'RECEBIDA_PARCIAL', 'Recebida parcial'
    RECEBIDA = 'RECEBIDA', 'Recebida (em quarentena)'
    EM_INSPECAO = 'EM_INSPECAO', 'Em inspeção'
    CONCLUIDA = 'CONCLUIDA', 'Concluída'
    CANCELADA = 'CANCELADA', 'Cancelada'


class CompensacaoRma(models.TextChoices):
    PENDENTE = 'PENDENTE', 'Pendente'
    CREDITO_VALE = 'CREDITO_VALE', 'Crédito/vale'
    REENVIO = 'REENVIO', 'Reenvio de material'
    REEMBOLSO = 'REEMBOLSO', 'Reembolso'
    SEM_COMPENSACAO = 'SEM_COMPENSACAO', 'Sem compensação'


class RessarcimentoRma(models.TextChoices):
    NAO_APLICAVEL = 'NAO_APLICAVEL', 'Não aplicável'
    PENDENTE = 'PENDENTE', 'Pendente'
    ACORDADO = 'ACORDADO', 'Acordado com o fornecedor'
    RECEBIDO = 'RECEBIDO', 'Recebido'
    RECUSADO = 'RECUSADO', 'Recusado pelo fornecedor'


class AutorizacaoDevolucao(models.Model):
    """RMA: autorizacao de devolucao/troca com quarentena e inspecao."""

    numero = models.CharField(max_length=32, unique=True, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    rnc = models.ForeignKey(
        RegistroNaoConformidade, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rmas',
    )
    tipo = models.CharField(
        max_length=24, choices=TipoRma.choices,
        default=TipoRma.DEVOLUCAO_CLIENTE,
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
        help_text='Fornecedor do ressarcimento/garantia, quando houver.',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    nfe_saida = models.ForeignKey(
        'fiscal.NFeSaida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    nfe_entrada = models.ForeignKey(
        'fiscal.NFeEntrada', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    expedicao = models.ForeignKey(
        'expedicao.Expedicao', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='rmas',
    )
    status = models.CharField(
        max_length=24, choices=StatusRma.choices,
        default=StatusRma.AUTORIZADA, db_index=True,
    )
    validade_autorizacao = models.DateField(null=True, blank=True)
    deposito_quarentena = models.ForeignKey(
        'fiscal.DepositoEstoque', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rmas_quarentena',
    )
    localizacao_quarentena = models.ForeignKey(
        'fiscal.LocalizacaoEstoque', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rmas_quarentena',
    )
    compensacao_tipo = models.CharField(
        max_length=24, choices=CompensacaoRma.choices,
        default=CompensacaoRma.PENDENTE,
    )
    valor_credito = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    compensacao_observacao = models.TextField(blank=True)
    compensacao_registrada_em = models.DateTimeField(null=True, blank=True)
    ressarcimento_status = models.CharField(
        max_length=24, choices=RessarcimentoRma.choices,
        default=RessarcimentoRma.NAO_APLICAVEL,
    )
    valor_ressarcimento = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    responsavel = models.CharField(max_length=160, blank=True)
    observacao = models.TextField(blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='rmas_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Autorização de devolução (RMA)'
        verbose_name_plural = 'Autorizações de devolução (RMA)'
        indexes = [
            models.Index(fields=['empresa', 'status']),
            models.Index(fields=['cliente', 'status']),
            models.Index(fields=['fornecedor', 'status']),
        ]

    def __str__(self) -> str:
        return f'{self.numero} [{self.status}]'


class ItemAutorizacaoDevolucao(models.Model):
    """Item do RMA: autorizado -> recebido (quarentena) -> inspecionado."""

    rma = models.ForeignKey(
        AutorizacaoDevolucao, on_delete=models.CASCADE, related_name='itens',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT, related_name='itens_rma',
    )
    corrida_origem = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_rma_origem',
    )
    quantidade_autorizada = models.DecimalField(max_digits=14, decimal_places=3)
    quantidade_recebida = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_em_quarentena = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_estoque_bom = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_retrabalho = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_descartada = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_devolvida_fornecedor = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    valor_unitario = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal('0'),
        help_text='Snapshot do valor unitario (custo) para valor em quarentena/credito.',
    )
    corrida_quarentena = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_rma_quarentena',
    )
    inspecionado_em = models.DateTimeField(null=True, blank=True)
    inspecionado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='itens_rma_inspecionados',
    )
    observacao_inspecao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Item de RMA'
        verbose_name_plural = 'Itens de RMA'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade_autorizada__gt=0),
                name='ck_item_rma_autorizada_pos',
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade_recebida__lte=models.F('quantidade_autorizada')),
                name='ck_item_rma_recebida_lte_autorizada',
            ),
        ]

    @property
    def quantidade_pendente_recebimento(self):
        return self.quantidade_autorizada - self.quantidade_recebida

    @property
    def valor_em_quarentena(self):
        return (self.quantidade_em_quarentena * self.valor_unitario).quantize(
            Decimal('0.01'),
        )

    def __str__(self) -> str:
        return f'Item RMA #{self.pk} produto #{self.produto_id}'


class EventoQualidade(models.Model):
    """Trilha de auditoria do RNC/RMA: quem fez o que, quando."""

    rnc = models.ForeignKey(
        RegistroNaoConformidade, on_delete=models.CASCADE,
        null=True, blank=True, related_name='eventos',
    )
    rma = models.ForeignKey(
        AutorizacaoDevolucao, on_delete=models.CASCADE,
        null=True, blank=True, related_name='eventos',
    )
    tipo = models.CharField(max_length=48)
    descricao = models.TextField(blank=True)
    status_anterior = models.CharField(max_length=24, blank=True)
    status_novo = models.CharField(max_length=24, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='eventos_qualidade',
    )
    registrado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['registrado_em', 'id']
        verbose_name = 'Evento de qualidade (RNC/RMA)'
        verbose_name_plural = 'Eventos de qualidade (RNC/RMA)'
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(rnc__isnull=False, rma__isnull=True)
                    | models.Q(rnc__isnull=True, rma__isnull=False)
                ),
                name='ck_evento_qualidade_um_dono',
            ),
        ]

    def __str__(self) -> str:
        dono = self.rnc.numero if self.rnc_id else (self.rma.numero if self.rma_id else '?')
        return f'{dono} {self.tipo}'
