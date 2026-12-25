"""Módulo Contador (redesenho Onda 2): checklist de fechamento e
histórico de pacotes/downloads/envios ao contador externo.

O Contador não duplica o Contábil/SPED (Módulo 11): ele organiza o
fechamento do mês — pendências, pacote de documentos, checklist de
obrigações e trilha de entrega. Nada é transmitido ao Fisco.
"""

from django.conf import settings
from django.db import models

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class ItemChecklistContador(models.Model):
    """Item do checklist de fechamento mensal, por empresa e competência."""

    class Categoria(models.TextChoices):
        DOCUMENTOS = 'DOCUMENTOS', 'Documentos fiscais'
        FISCAL = 'FISCAL', 'Fiscal / apuração'
        CONTABIL = 'CONTABIL', 'Contábil'
        FINANCEIRO = 'FINANCEIRO', 'Financeiro'
        ENTREGA = 'ENTREGA', 'Entrega ao contador'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        EM_ANDAMENTO = 'EM_ANDAMENTO', 'Em andamento'
        CONCLUIDO = 'CONCLUIDO', 'Concluído'
        NAO_APLICAVEL = 'NAO_APLICAVEL', 'Não se aplica'

    class Responsavel(models.TextChoices):
        INTERNO = 'INTERNO', 'Interno (Nexus)'
        CONTADOR = 'CONTADOR', 'Contador externo'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='itens_checklist_contador', default=empresa_padrao_pk,
    )
    ano = models.PositiveIntegerField()
    mes = models.PositiveSmallIntegerField()
    codigo = models.CharField(max_length=48, db_index=True)
    titulo = models.CharField(max_length=255)
    descricao = models.CharField(max_length=512, blank=True)
    categoria = models.CharField(
        max_length=24, choices=Categoria.choices, default=Categoria.DOCUMENTOS,
    )
    responsavel = models.CharField(
        max_length=16, choices=Responsavel.choices, default=Responsavel.INTERNO,
    )
    prazo = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDENTE,
        db_index=True,
    )
    observacao = models.CharField(max_length=512, blank=True)
    concluido_em = models.DateTimeField(null=True, blank=True)
    concluido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='itens_checklist_concluidos',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ano', 'mes', 'categoria', 'codigo']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'ano', 'mes', 'codigo'],
                name='uniq_checklist_contador_competencia',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    @property
    def competencia(self) -> str:
        return f'{self.ano:04d}-{self.mes:02d}'


class RegistroContador(models.Model):
    """Histórico de downloads e envios ao contador (trilha de entrega)."""

    class Tipo(models.TextChoices):
        PACOTE_FECHAMENTO = 'PACOTE_FECHAMENTO', 'Pacote de fechamento do mês'
        XMLS = 'XMLS', 'Exportação de XMLs'
        RELATORIO = 'RELATORIO', 'Relatório'
        ENVIO_MANUAL = 'ENVIO_MANUAL', 'Envio manual registrado'

    class Canal(models.TextChoices):
        DOWNLOAD = 'DOWNLOAD', 'Download no ERP'
        EMAIL = 'EMAIL', 'E-mail'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        PORTAL = 'PORTAL', 'Portal do contador'
        OUTRO = 'OUTRO', 'Outro'

    # Null = pacote consolidado de várias empresas (ver empresas_ids).
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        null=True, blank=True, related_name='registros_contador',
    )
    empresas_ids = models.JSONField(default=list, blank=True)
    tipo = models.CharField(max_length=24, choices=Tipo.choices, db_index=True)
    canal = models.CharField(
        max_length=16, choices=Canal.choices, default=Canal.DOWNLOAD,
    )
    ano = models.PositiveIntegerField(null=True, blank=True)
    mes = models.PositiveSmallIntegerField(null=True, blank=True)
    periodo_inicio = models.DateField(null=True, blank=True)
    periodo_fim = models.DateField(null=True, blank=True)
    nome_arquivo = models.CharField(max_length=255, blank=True)
    tamanho_bytes = models.PositiveBigIntegerField(default=0)
    total_arquivos = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    destinatario = models.CharField(max_length=255, blank=True)
    observacao = models.CharField(max_length=512, blank=True)
    filtros_json = models.JSONField(default=dict, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='registros_contador',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']

    @property
    def competencia(self) -> str:
        if self.ano and self.mes:
            return f'{self.ano:04d}-{self.mes:02d}'
        return ''
