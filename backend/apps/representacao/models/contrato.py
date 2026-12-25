"""Modelos de Contratos de Representação, Versões Imutáveis com Vigência e Faixas de Comissão."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.cadastros.utils import normalizar_cnpj, validar_cnpj_django
from apps.representacao.models.representada import EmpresaRepresentada

_CAMPOS_TRANSICAO_VERSAO = frozenset(
    {
        'status',
        'vigencia_fim',
        'ativado_em',
        'ativado_por',
        'ativado_por_id',
        'encerrado_em',
        'encerrado_por',
        'encerrado_por_id',
        'atualizado_em',
    }
)


class ContratoRepresentacao(models.Model):
    """Cabeçalho do contrato de representação comercial entre a Empresa (prestadora) e a Representada."""

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        ATIVO = 'ATIVO', 'Ativo'
        SUSPENSO = 'SUSPENSO', 'Suspenso'
        ENCERRADO = 'ENCERRADO', 'Encerrado'

    # Único por empresa prestadora (série diária por empresa).
    numero = models.CharField(max_length=40, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='contratos_representacao',
        help_text='Empresa prestadora do serviço de representação comercial.',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.PROTECT,
        related_name='contratos',
    )
    titulo = models.CharField(max_length=200)

    # Cadastro profissional do contrato (Onda 2, Módulo 6): objeto,
    # território, exclusividade, assinatura, renovação e rescisão.
    # As regras de cálculo (comissão, base, dia de pagamento,
    # vigência) continuam na versão contratual imutável.
    objeto = models.TextField(
        blank=True,
        help_text='Objeto do contrato e linhas de produto representadas.',
    )
    territorio = models.CharField(
        max_length=255,
        blank=True,
        help_text='Território/região de atuação (ex.: Grande São Paulo e interior).',
    )
    ufs_atendidas = models.JSONField(
        default=list,
        blank=True,
        help_text='UFs atendidas (lista de siglas, ex.: ["SP", "RJ"]).',
    )
    exclusividade = models.BooleanField(
        default=False,
        help_text='Representação exclusiva no território/linhas do objeto.',
    )
    data_assinatura = models.DateField(null=True, blank=True)
    renovacao_automatica = models.BooleanField(default=False)
    renovacao_prazo_meses = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text='Prazo de cada renovação, em meses, quando automática.',
    )
    aviso_previo_rescisao_dias = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text='Aviso prévio para rescisão sem justa causa, em dias.',
    )
    condicoes_rescisao = models.TextField(
        blank=True,
        help_text='Condições de rescisão, multa e comissões após o término.',
    )
    pais = models.ForeignKey(
        'cadastros.Pais',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contratos_representacao',
        help_text='País do território; selecionar o país seleciona todos os estados dele.',
    )
    estados = models.ManyToManyField(
        'cadastros.Estado',
        blank=True,
        related_name='contratos_representacao',
        help_text='UFs do território (todas do país = território nacional).',
    )
    foro = models.CharField(
        max_length=255,
        blank=True,
        help_text='Foro/comarca eleito para disputas do contrato.',
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RASCUNHO,
        db_index=True,
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contratos_representacao_criados',
    )
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contratos_representacao_atualizados',
    )

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Contrato de representação'
        verbose_name_plural = 'Contratos de representação'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'], name='rep_ctr_emp_numero_uniq'
            ),
        ]
        indexes = [
            models.Index(fields=['empresa', 'representada', 'status'], name='rep_ctr_emp_rep_st_idx'),
        ]

    @property
    def territorio_nacional(self) -> bool:
        if not self.pais_id:
            return False
        total_pais = self.pais.estados.filter(ativo=True).count()
        return total_pais > 0 and self.estados.count() >= total_pais

    @property
    def territorio_automatico(self) -> str:
        siglas = sorted(self.estados.values_list('sigla', flat=True))
        if self.territorio_nacional:
            return f'Território nacional ({self.pais.nome})'
        if siglas:
            base = ', '.join(siglas)
            return f'{base} ({self.pais.nome})' if self.pais_id else base
        return self.territorio or ''

    def clean(self) -> None:
        super().clean()
        if self.ufs_atendidas:
            if not isinstance(self.ufs_atendidas, list):
                raise ValidationError({'ufs_atendidas': 'Informe a lista de UFs atendidas.'})
            ufs = []
            for uf in self.ufs_atendidas:
                sigla = str(uf or '').strip().upper()
                if len(sigla) != 2 or not sigla.isalpha():
                    raise ValidationError(
                        {'ufs_atendidas': f'UF inválida: {uf!r}. Use siglas de 2 letras.'}
                    )
                if sigla not in ufs:
                    ufs.append(sigla)
            self.ufs_atendidas = ufs
        if self.renovacao_automatica and not self.renovacao_prazo_meses:
            raise ValidationError(
                {'renovacao_prazo_meses': 'Informe o prazo (meses) da renovação automática.'}
            )

    def __str__(self) -> str:
        return f'{self.numero} — {self.representada.razao_social}'


class ContratoRepresentacaoVersao(models.Model):
    """
    Versão contratual parametrizada com vigência.

    Imutável após ativação: qualquer alteração de regra exige nova versão
    com nova faixa de vigência, preservando o histórico de cálculos/fechamentos.
    """

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        VIGENTE = 'VIGENTE', 'Vigente'
        SUBSTITUIDA = 'SUBSTITUIDA', 'Substituída'
        ENCERRADA = 'ENCERRADA', 'Encerrada'
        CANCELADA = 'CANCELADA', 'Cancelada'

    class TomadorNfseModo(models.TextChoices):
        REPRESENTADA = 'REPRESENTADA', 'Empresa Representada contratante'
        TOMADOR_CONTRATUAL_CUSTOMIZADO = (
            'TOMADOR_CONTRATUAL_CUSTOMIZADO',
            'Tomador contratual customizado',
        )

    class TipoFatoGerador(models.TextChoices):
        FATURAMENTO = 'FATURAMENTO', 'Faturamento (emissão da NF-e pela representada)'
        LIQUIDACAO_CLIENTE = 'LIQUIDACAO_CLIENTE', 'Liquidação (pagamento pelo cliente final)'
        MISTO = 'MISTO', 'Misto (faturamento e liquidação configuráveis)'

    class ReferenciaVigencia(models.TextChoices):
        DATA_PEDIDO = 'DATA_PEDIDO', 'Data de emissão do pedido de representação'
        DATA_FATURAMENTO = 'DATA_FATURAMENTO', 'Data de emissão do faturamento (NF-e)'

    class BaseCalculoComissao(models.TextChoices):
        VALOR_PRODUTOS = 'VALOR_PRODUTOS', 'Valor dos produtos'
        VALOR_TOTAL_NF = 'VALOR_TOTAL_NF', 'Valor total da NF-e'
        VALOR_LIQUIDO_SEM_IPI = 'VALOR_LIQUIDO_SEM_IPI', 'Valor líquido sem IPI'
        VALOR_LIQUIDO_SEM_IMPOSTOS = 'VALOR_LIQUIDO_SEM_IMPOSTOS', 'Valor líquido sem impostos'
        FORMULA_CUSTOMIZADA = 'FORMULA_CUSTOMIZADA', 'Composição customizada por flags'

    class PeriodicidadeFechamento(models.TextChoices):
        MENSAL = 'MENSAL', 'Mensal'
        QUINZENAL = 'QUINZENAL', 'Quinzenal'
        SEMANAL = 'SEMANAL', 'Semanal'
        PERSONALIZADA = 'PERSONALIZADA', 'Personalizada'

    class TipoRegraVencimento(models.TextChoices):
        DIAS_APOS_FECHAMENTO = 'DIAS_APOS_FECHAMENTO', 'Dias após fechamento'
        DIAS_APOS_NFSE = 'DIAS_APOS_NFSE', 'Dias após emissão da NFS-e'
        DIA_FIXO_MES_SEGUINTE = 'DIA_FIXO_MES_SEGUINTE', 'Dia fixo no mês seguinte'
        DIA_FIXO_MES_ATUAL = 'DIA_FIXO_MES_ATUAL', 'Dia fixo no mês da competência'
        PERSONALIZADO = 'PERSONALIZADO', 'Personalizado'

    class RegraEstornoDevolucao(models.TextChoices):
        INTEGRAL = 'INTEGRAL', 'Estorno integral'
        PROPORCIONAL = 'PROPORCIONAL', 'Estorno proporcional ao devolvido'
        MANUAL_REVISAO = 'MANUAL_REVISAO', 'Revisão manual obrigatória'

    class RegraCancelamentoPosFechamento(models.TextChoices):
        COMPENSAR_PROXIMO_FECHAMENTO = 'COMPENSAR_PROXIMO_FECHAMENTO', 'Compensar no próximo fechamento'
        GERAR_DEBITO_AVULSO = 'GERAR_DEBITO_AVULSO', 'Gerar débito avulso'
        MANUAL = 'MANUAL', 'Tratamento manual'

    contrato = models.ForeignKey(
        ContratoRepresentacao,
        on_delete=models.CASCADE,
        related_name='versoes',
    )
    versao = models.PositiveIntegerField()
    vigencia_inicio = models.DateField(db_index=True)
    vigencia_fim = models.DateField(null=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RASCUNHO,
        db_index=True,
    )

    # Configuração explícita do tomador da NFS-e (NUNCA inferido do cliente comprador da mercadoria)
    tomador_nfse_modo = models.CharField(
        max_length=36,
        choices=TomadorNfseModo.choices,
        default=TomadorNfseModo.REPRESENTADA,
        help_text=(
            'Define quem figura como tomador do serviço na NFS-e de comissão. '
            'Nunca é inferido automaticamente a partir do cliente comprador da mercadoria.'
        ),
    )
    tomador_custom_razao_social = models.CharField(max_length=255, blank=True)
    tomador_custom_cnpj = models.CharField(max_length=20, blank=True)
    tomador_custom_im = models.CharField(max_length=32, blank=True)
    tomador_custom_email_fiscal = models.EmailField(blank=True)
    tomador_custom_endereco_json = models.JSONField(default=dict, blank=True)
    tomador_custom_cliente_erp = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='versoes_contrato_tomador_custom',
        help_text='Vínculo opcional de cadastro cliente/tomador para ponte financeira do tomador customizado.',
    )

    # Regras de fato gerador e base de cálculo (100% configuráveis, sem valores fixos de negócio)
    tipo_fato_gerador = models.CharField(
        max_length=24,
        choices=TipoFatoGerador.choices,
        blank=True,
    )
    referencia_vigencia_regra = models.CharField(
        max_length=24,
        choices=ReferenciaVigencia.choices,
        default=ReferenciaVigencia.DATA_FATURAMENTO,
    )
    base_calculo_comissao = models.CharField(
        max_length=32,
        choices=BaseCalculoComissao.choices,
        blank=True,
    )
    incluir_ipi = models.BooleanField(default=False)
    incluir_icms_st = models.BooleanField(default=False)
    incluir_frete = models.BooleanField(default=False)
    incluir_seguro = models.BooleanField(default=False)
    incluir_outras_despesas = models.BooleanField(default=False)
    abater_desconto = models.BooleanField(default=False)
    abater_icms = models.BooleanField(default=False)
    abater_pis_cofins = models.BooleanField(default=False)
    abater_ibs_cbs = models.BooleanField(default=False)

    aliquota_comissao_padrao = models.DecimalField(
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text='Percentual padrão da comissão (ex.: informado em contrato); pode ser omitido quando definido apenas por faixas.',
    )

    # Calendário de corte, fechamento e pagamento (sem dias/prazos fixos em código)
    periodicidade_fechamento = models.CharField(
        max_length=20,
        choices=PeriodicidadeFechamento.choices,
        blank=True,
    )
    dia_corte_fechamento = models.PositiveSmallIntegerField(null=True, blank=True)
    dia_fechamento = models.PositiveSmallIntegerField(null=True, blank=True)
    tipo_regra_vencimento = models.CharField(
        max_length=32,
        choices=TipoRegraVencimento.choices,
        blank=True,
    )
    prazo_vencimento_dias = models.PositiveSmallIntegerField(null=True, blank=True)
    dia_fixo_pagamento = models.PositiveSmallIntegerField(null=True, blank=True)
    ajustar_dia_util = models.BooleanField(default=False)
    regra_calendario_json = models.JSONField(default=dict, blank=True)

    # Regras de estorno, cancelamento e exigência fiscal
    regra_estorno_devolucao = models.CharField(
        max_length=24,
        choices=RegraEstornoDevolucao.choices,
        blank=True,
    )
    regra_cancelamento_pos_fechamento = models.CharField(
        max_length=32,
        choices=RegraCancelamentoPosFechamento.choices,
        blank=True,
    )
    exige_nfse_para_pagamento = models.BooleanField(default=True)
    regras_extras_json = models.JSONField(default=dict, blank=True)
    observacoes = models.TextField(blank=True)

    ativado_em = models.DateTimeField(null=True, blank=True)
    ativado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='versoes_contrato_rep_ativadas',
    )
    encerrado_em = models.DateTimeField(null=True, blank=True)
    encerrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='versoes_contrato_rep_encerradas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='versoes_contrato_rep_criadas',
    )

    class Meta:
        ordering = ['contrato_id', '-versao']
        verbose_name = 'Versão de contrato de representação'
        verbose_name_plural = 'Versões de contrato de representação'
        constraints = [
            models.UniqueConstraint(
                fields=['contrato', 'versao'],
                name='rep_contrato_versao_uniq',
            ),
            models.CheckConstraint(
                condition=Q(vigencia_fim__isnull=True) | Q(vigencia_fim__gte=F('vigencia_inicio')),
                name='rep_versao_vigencia_ordem_chk',
            ),
        ]
        indexes = [
            models.Index(
                fields=['contrato', 'status', 'vigencia_inicio', 'vigencia_fim'],
                name='rep_versao_vigencia_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.contrato.numero} v{self.versao} ({self.get_status_display()})'

    @property
    def eh_editavel(self) -> bool:
        return self.status == self.Status.RASCUNHO

    def clean(self) -> None:
        super().clean()
        if self.vigencia_fim and self.vigencia_inicio and self.vigencia_fim < self.vigencia_inicio:
            raise ValidationError({'vigencia_fim': 'A data final de vigência não pode ser anterior à data inicial.'})
        if self.aliquota_comissao_padrao is not None and (
            self.aliquota_comissao_padrao < 0 or self.aliquota_comissao_padrao > 100
        ):
            raise ValidationError({'aliquota_comissao_padrao': 'A alíquota de comissão deve estar entre 0 e 100.'})
        for campo_dia in ('dia_corte_fechamento', 'dia_fechamento', 'dia_fixo_pagamento'):
            val = getattr(self, campo_dia)
            if val is not None and (val < 1 or val > 31):
                raise ValidationError({campo_dia: 'Informe um dia válido entre 1 e 31.'})
        if self.tomador_custom_cnpj:
            norm = normalizar_cnpj(self.tomador_custom_cnpj)
            validar_cnpj_django(norm)
            self.tomador_custom_cnpj = norm
        if self.tomador_nfse_modo == self.TomadorNfseModo.TOMADOR_CONTRATUAL_CUSTOMIZADO:
            if not (self.tomador_custom_razao_social or '').strip():
                raise ValidationError(
                    {'tomador_custom_razao_social': 'Informe a razão social do tomador contratual customizado.'}
                )
            if not (self.tomador_custom_cnpj or '').strip():
                raise ValidationError(
                    {'tomador_custom_cnpj': 'Informe o CNPJ do tomador contratual customizado.'}
                )

    def save(self, *args, **kwargs):
        if self.tomador_custom_cnpj:
            self.tomador_custom_cnpj = normalizar_cnpj(self.tomador_custom_cnpj)

        if self.pk is not None:
            atual = (
                ContratoRepresentacaoVersao.objects.filter(pk=self.pk)
                .values_list('status', flat=True)
                .first()
            )
            if atual is not None and atual != self.Status.RASCUNHO:
                update_fields = kwargs.get('update_fields')
                if not update_fields or not set(update_fields).issubset(_CAMPOS_TRANSICAO_VERSAO):
                    raise ValidationError(
                        'Versões contratuais já ativadas ou encerradas são imutáveis. Crie uma nova versão.'
                    )
        super().save(*args, **kwargs)


class RegraComissaoFaixa(models.Model):
    """Faixa/exceção de alíquota de comissão vinculada a uma versão contratual."""

    contrato_versao = models.ForeignKey(
        ContratoRepresentacaoVersao,
        on_delete=models.CASCADE,
        related_name='faixas_comissao',
    )
    prioridade = models.PositiveIntegerField(
        default=100,
        help_text='Menor número indica maior prioridade na resolução da alíquota.',
    )
    descricao = models.CharField(max_length=200, blank=True)
    desconto_min_percentual = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    desconto_max_percentual = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_minimo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valor_maximo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    familia_produto = models.ForeignKey(
        'produtos.FamiliaProduto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_comissao_representacao',
    )
    ncm_prefixo = models.CharField(max_length=8, blank=True)
    uf_destino = models.CharField(max_length=2, blank=True)
    cliente_especifico = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='regras_comissao_representacao',
        help_text='Filtro opcional por cliente comprador da mercadoria (não altera o tomador da NFS-e).',
    )
    aliquota_comissao = models.DecimalField(max_digits=7, decimal_places=4)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['prioridade', 'id']
        verbose_name = 'Regra/faixa de comissão'
        verbose_name_plural = 'Regras/faixas de comissão'

    def __str__(self) -> str:
        return f'v{self.contrato_versao.versao} [P{self.prioridade}] {self.aliquota_comissao}%'

    def clean(self) -> None:
        super().clean()
        if self.aliquota_comissao is None or self.aliquota_comissao < 0 or self.aliquota_comissao > 100:
            raise ValidationError({'aliquota_comissao': 'A alíquota da faixa deve estar entre 0 e 100.'})
        if (
            self.desconto_min_percentual is not None
            and self.desconto_max_percentual is not None
            and self.desconto_max_percentual < self.desconto_min_percentual
        ):
            raise ValidationError({'desconto_max_percentual': 'Desconto máximo não pode ser menor que o mínimo.'})
        if (
            self.valor_minimo is not None
            and self.valor_maximo is not None
            and self.valor_maximo < self.valor_minimo
        ):
            raise ValidationError({'valor_maximo': 'Valor máximo não pode ser menor que o valor mínimo.'})
        if self.contrato_versao_id and not self.contrato_versao.eh_editavel:
            raise ValidationError('Não é permitido alterar faixas de uma versão contratual já ativada.')

    def save(self, *args, **kwargs):
        if self.uf_destino:
            self.uf_destino = self.uf_destino.strip().upper()
        if self.ncm_prefixo:
            self.ncm_prefixo = ''.join(ch for ch in str(self.ncm_prefixo) if ch.isdigit())[:8]
        if self.contrato_versao_id and not self.contrato_versao.eh_editavel:
            raise ValidationError('Não é permitido alterar faixas de uma versão contratual já ativada.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.contrato_versao_id and not self.contrato_versao.eh_editavel:
            raise ValidationError('Não é permitido remover faixas de uma versão contratual já ativada.')
        return super().delete(*args, **kwargs)


class AnexoContratoRepresentacao(models.Model):
    """Documento do contrato de representação (assinado, aditivo ou outro).

    Upload no padrão do canhoto digital (M5): PDF/PNG/JPG/WEBP até
    10 MB, validação no serializer e download pela API escopada.
    """

    class Tipo(models.TextChoices):
        CONTRATO_ASSINADO = 'CONTRATO_ASSINADO', 'Contrato assinado'
        ADITIVO = 'ADITIVO', 'Aditivo contratual'
        OUTRO = 'OUTRO', 'Outro documento'

    contrato = models.ForeignKey(
        ContratoRepresentacao,
        on_delete=models.CASCADE,
        related_name='anexos',
    )
    tipo = models.CharField(
        max_length=24, choices=Tipo.choices, default=Tipo.CONTRATO_ASSINADO,
    )
    descricao = models.CharField(max_length=255, blank=True)
    arquivo = models.FileField(upload_to='representacao/contratos/%Y/%m/')
    nome_original = models.CharField(max_length=255, blank=True)
    tamanho_bytes = models.PositiveBigIntegerField(default=0)
    content_type = models.CharField(max_length=120, blank=True)
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='anexos_contrato_rep_enviados',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Anexo de contrato de representação'
        verbose_name_plural = 'Anexos de contratos de representação'

    def __str__(self) -> str:
        return f'{self.contrato.numero} [{self.get_tipo_display()}] {self.nome_original}'
