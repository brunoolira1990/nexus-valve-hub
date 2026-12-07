"""Modelos de custódia imutável de XMLs e logs de importação do módulo de Representação."""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.representacao.models.representada import EmpresaRepresentada


class _ArquivoXmlImutavelQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError(
            'ArquivoXmlRepresentacao é imutável e não permite atualização em massa.'
        )

    def delete(self):
        raise ValidationError(
            'ArquivoXmlRepresentacao é imutável e não permite exclusão física.'
        )


class LoteImportacaoXmlRepresentacao(models.Model):
    """Lote de importação de arquivos XML (unitário ou em lote) na Representação Comercial."""

    class Origem(models.TextChoices):
        UPLOAD_MANUAL = 'UPLOAD_MANUAL', 'Upload manual'
        UPLOAD_LOTE = 'UPLOAD_LOTE', 'Upload em lote'
        EVENTO_SEFAZ = 'EVENTO_SEFAZ', 'Upload de evento SEFAZ'
        API_INTERNA = 'API_INTERNA', 'Integração interna'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='lotes_xml_representacao',
    )
    representada = models.ForeignKey(
        EmpresaRepresentada,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lotes_xml',
    )
    origem = models.CharField(
        max_length=24,
        choices=Origem.choices,
        default=Origem.UPLOAD_MANUAL,
        db_index=True,
    )
    total_arquivos = models.PositiveIntegerField(default=0)
    importados = models.PositiveIntegerField(default=0)
    duplicados = models.PositiveIntegerField(default=0)
    pendentes_excecao = models.PositiveIntegerField(default=0)
    erros = models.PositiveIntegerField(default=0)
    observacoes = models.TextField(blank=True)

    importado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lotes_xml_representacao',
    )
    iniciado_em = models.DateTimeField(auto_now_add=True, db_index=True)
    finalizado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-iniciado_em', '-id']
        verbose_name = 'Lote de importação de XML (representação)'
        verbose_name_plural = 'Lotes de importação de XML (representação)'

    def __str__(self) -> str:
        return f'Lote XML #{self.pk} ({self.origem})'


class ArquivoXmlRepresentacao(models.Model):
    """
    Custódia imutável de XML original em bytes exatos, sem re-serialização.

    Restrições de integridade:
    - Os bytes originais são gravados uma única vez em `conteudo_bytes` com hash SHA-256.
    - Não permite sobrescrita (`save` em registro existente) nem exclusão física (`delete`).
    - Nunca é servido em pasta pública `/media/`; o download exige endpoint autenticado,
      permissão `representacao.acessar_xml_original` e gera log de auditoria.
    """

    class TipoXml(models.TextChoices):
        NFE_TERCEIRO = 'NFE_TERCEIRO', 'NF-e de terceiro'
        EVENTO_NFE_TERCEIRO = 'EVENTO_NFE_TERCEIRO', 'Evento SEFAZ de NF-e de terceiro'
        NFSE_COMISSAO_RPS = 'NFSE_COMISSAO_RPS', 'RPS de NFS-e de comissão'
        NFSE_COMISSAO_AUTORIZADA = 'NFSE_COMISSAO_AUTORIZADA', 'NFS-e de comissão autorizada'
        NFSE_COMISSAO_CANCELAMENTO = 'NFSE_COMISSAO_CANCELAMENTO', 'Cancelamento de NFS-e de comissão'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='arquivos_xml_representacao',
    )
    lote_importacao = models.ForeignKey(
        LoteImportacaoXmlRepresentacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='arquivos',
    )
    tipo_xml = models.CharField(
        max_length=32,
        choices=TipoXml.choices,
        default=TipoXml.NFE_TERCEIRO,
        db_index=True,
    )
    nome_arquivo_original = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=80, default='application/xml')
    encoding_detectado = models.CharField(max_length=32, default='utf-8')
    conteudo_bytes = models.BinaryField(
        help_text='Bytes originais do XML preservados integralmente, sem re-serialização.',
    )
    sha256 = models.CharField(max_length=64, db_index=True)
    tamanho_bytes = models.PositiveBigIntegerField()
    chave_documento = models.CharField(max_length=64, blank=True, db_index=True)

    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='arquivos_xml_representacao_enviados',
    )
    armazenado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = _ArquivoXmlImutavelQuerySet.as_manager()

    class Meta:
        ordering = ['-armazenado_em', '-id']
        verbose_name = 'Arquivo XML custodiado (representação)'
        verbose_name_plural = 'Arquivos XML custodiados (representação)'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'tipo_xml', 'sha256'],
                name='rep_arq_xml_emp_tipo_sha256_uniq',
            ),
        ]
        indexes = [
            models.Index(fields=['empresa', 'chave_documento'], name='rep_arq_xml_emp_chave_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.nome_arquivo_original} ({self.sha256[:12]})'

    def raw_bytes(self) -> bytes:
        return bytes(self.conteudo_bytes)

    def calcular_sha256_atual(self) -> str:
        return hashlib.sha256(self.raw_bytes()).hexdigest()

    def integridade_valida(self) -> bool:
        return self.calcular_sha256_atual() == (self.sha256 or '')

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError(
                'ArquivoXmlRepresentacao é imutável após o armazenamento inicial e não pode ser sobrescrito.'
            )
        raw = self.raw_bytes()
        if not raw:
            raise ValidationError({'conteudo_bytes': 'O arquivo XML não pode estar vazio.'})
        digest = hashlib.sha256(raw).hexdigest()
        if self.sha256 and self.sha256 != digest:
            raise ValidationError({'sha256': 'SHA-256 divergente do conteúdo binário recebido.'})
        self.sha256 = digest
        self.tamanho_bytes = len(raw)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            'ArquivoXmlRepresentacao é imutável e não permite exclusão física.'
        )


class LogImportacaoXmlRepresentacao(models.Model):
    """Trilha append-only por arquivo processado em lotes de importação de XML."""

    class Resultado(models.TextChoices):
        IMPORTADO = 'IMPORTADO', 'Importado com sucesso'
        DUPLICADO_IGNORADO = 'DUPLICADO_IGNORADO', 'Duplicado (idempotente)'
        PENDENTE_EXCECAO = 'PENDENTE_EXCECAO', 'Importado pendente de exceção'
        EVENTO_PROCESSADO = 'EVENTO_PROCESSADO', 'Evento fiscal processado'
        ERRO_VALIDACAO = 'ERRO_VALIDACAO', 'Erro de validação/leitura'

    lote = models.ForeignKey(
        LoteImportacaoXmlRepresentacao,
        on_delete=models.CASCADE,
        related_name='logs',
    )
    arquivo_xml = models.ForeignKey(
        ArquivoXmlRepresentacao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='logs_importacao',
    )
    nome_arquivo = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    chave_identificada = models.CharField(max_length=64, blank=True, db_index=True)
    resultado = models.CharField(max_length=28, choices=Resultado.choices, db_index=True)
    mensagem = models.CharField(max_length=255, blank=True)
    diagnostico_json = models.JSONField(default=dict, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logs_importacao_xml_representacao',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Log de importação de XML (representação)'
        verbose_name_plural = 'Logs de importação de XML (representação)'

    def __str__(self) -> str:
        return f'{self.nome_arquivo} [{self.resultado}]'
