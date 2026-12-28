from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar

from .modelo_operacional import DestinoFisico, OrigemFisica, StatusEntradaFiscal, TipoAtendimentoItem


class EstoqueCorrida(models.Model):
    produto = models.ForeignKey('produtos.Produto', on_delete=models.CASCADE, related_name='estoques_corrida')
    corrida = models.ForeignKey('corridas.Corrida', on_delete=models.CASCADE, related_name='estoques')
    saldo = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    # Estoque avancado (Onda 2, Modulo 7): atribuicao fisica do saldo.
    # Nulos = legado monoempresa/sem deposito definido; os escritores
    # existentes (conferencia/NF-e) nao precisam preencher.
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='estoques_corrida',
    )
    deposito = models.ForeignKey(
        'fiscal.DepositoEstoque', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='saldos',
    )
    localizacao = models.ForeignKey(
        'fiscal.LocalizacaoEstoque', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='saldos',
    )
    # RNC/RMA (Onda 2, Modulo 10): saldo devolvido aguardando inspecao.
    # Fica fora do disponivel/reserva/baixa ate ser liberado.
    em_quarentena = models.BooleanField(default=False, db_index=True)

    class Meta:
        unique_together = [['produto', 'corrida']]
        ordering = ['produto_id', 'corrida_id']


class NFeEntrada(models.Model):
    class TipoOrigem(models.TextChoices):
        MANUAL = 'MANUAL', 'Manual'
        ENTRADA_PROPRIA_IMPORTADA = 'ENTRADA_PROPRIA_IMPORTADA', 'Entrada própria importada'
        ENTRADA_PROPRIA_EMITIDA = 'ENTRADA_PROPRIA_EMITIDA', 'Entrada própria emitida'

    class StatusOperacional(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        EM_CONFERENCIA = 'EM_CONFERENCIA', 'Em conferência'
        PRONTA_HOMOLOGACAO = 'PRONTA_HOMOLOGACAO', 'Pronta homologação'
        AUTORIZADA_HOMOLOGACAO = 'AUTORIZADA_HOMOLOGACAO', 'Autorizada homologação'
        PRONTA_PRODUCAO = 'PRONTA_PRODUCAO', 'Pronta produção'
        AUTORIZADA_PRODUCAO = 'AUTORIZADA_PRODUCAO', 'Autorizada produção'
        REJEITADA = 'REJEITADA', 'Rejeitada'
        ERRO_TRANSMISSAO = 'ERRO_TRANSMISSAO', 'Erro transmissão'
        INUTILIZADA_HOMOLOGACAO = 'INUTILIZADA_HOMOLOGACAO', 'Inutilizada homologação'
        INUTILIZADA_PRODUCAO = 'INUTILIZADA_PRODUCAO', 'Inutilizada produção'
        CANCELADA_HOMOLOGACAO = 'CANCELADA_HOMOLOGACAO', 'Cancelada homologação'
        CANCELADA_PRODUCAO = 'CANCELADA_PRODUCAO', 'Cancelada produção'
        IMPORTADA_PENDENTE_CONFERENCIA = (
            'IMPORTADA_PENDENTE_CONFERENCIA',
            'Importada — pendente conferência',
        )

    class AmbienteEmissao(models.TextChoices):
        HOMOLOGACAO = 'homologacao', 'Homologação'
        PRODUCAO = 'producao', 'Produção'

    class StatusEmissaoSefaz(models.TextChoices):
        NUMERACAO_RESERVADA = 'NUMERACAO_RESERVADA', 'Numeração reservada'
        XML_GERADO = 'XML_GERADO', 'XML oficial gerado'
        XML_ASSINADO = 'XML_ASSINADO', 'XML assinado'
        ENVIADA_HOMOLOGACAO = 'ENVIADA_HOMOLOGACAO', 'Enviada homologação'
        AUTORIZADA_HOMOLOGACAO = 'AUTORIZADA_HOMOLOGACAO', 'Autorizada homologação'
        REJEITADA_HOMOLOGACAO = 'REJEITADA_HOMOLOGACAO', 'Rejeitada homologação'
        ENVIADA_PRODUCAO = 'ENVIADA_PRODUCAO', 'Enviada produção'
        AUTORIZADA_PRODUCAO = 'AUTORIZADA_PRODUCAO', 'Autorizada produção'
        REJEITADA_PRODUCAO = 'REJEITADA_PRODUCAO', 'Rejeitada produção'
        INUTILIZADA_HOMOLOGACAO = 'INUTILIZADA_HOMOLOGACAO', 'Inutilizada homologação'
        INUTILIZADA_PRODUCAO = 'INUTILIZADA_PRODUCAO', 'Inutilizada produção'
        CANCELADA_HOMOLOGACAO = 'CANCELADA_HOMOLOGACAO', 'Cancelada homologação'
        CANCELADA_PRODUCAO = 'CANCELADA_PRODUCAO', 'Cancelada produção'
        ERRO_TRANSMISSAO = 'ERRO_TRANSMISSAO', 'Erro transmissão'

    numero = models.CharField(max_length=64)
    serie = models.CharField(max_length=4, blank=True)
    chave_acesso = models.CharField(max_length=44, blank=True, db_index=True)
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nf_entradas',
    )
    empresa_emitente = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entradas_proprias_emitidas',
    )
    # Multiempresa total: empresa operante que recebe a mercadoria.
    # empresa_emitente só existe na entrada própria; a destinatária é o
    # escopo da entrada normal de fornecedor. Legado = Nexus (default).
    empresa_destinataria = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        default=empresa_padrao_pk,
        related_name='nf_entradas_destinadas',
    )
    cliente_destinatario = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entradas_proprias_destinatario',
    )
    data = models.DateField()
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    tipo_origem = models.CharField(
        max_length=32,
        choices=TipoOrigem.choices,
        default=TipoOrigem.MANUAL,
    )
    status_operacional = models.CharField(
        max_length=40,
        choices=StatusOperacional.choices,
        default=StatusOperacional.RASCUNHO,
    )
    emit_json = models.JSONField(default=dict, blank=True)
    dest_json = models.JSONField(default=dict, blank=True)
    itens_json = models.JSONField(default=list, blank=True)
    xml_importado = models.TextField(blank=True)
    nome_arquivo = models.CharField(max_length=255, blank=True)
    importado_em = models.DateTimeField(null=True, blank=True)
    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entradas',
    )
    cte = models.ForeignKey(
        'fiscal.CTeEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entradas_vinculadas',
    )
    nfe_saida_origem = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='entradas_proprias_geradas',
        help_text='NF-e de saída que originou esta entrada própria (devolução/recusa).',
    )
    nfe_saida_historica_origem = models.ForeignKey(
        'fiscal.NFeSaidaHistoricaImportada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='entradas_proprias_geradas',
        help_text='NF-e saída importada por XML que originou esta entrada própria (devolução/recusa).',
    )

    # ERP 4.0.15.x — emissão entrada própria (tpNF=0); numeração compartilhada com saída
    ambiente_emissao = models.CharField(
        max_length=16,
        choices=AmbienteEmissao.choices,
        default=AmbienteEmissao.HOMOLOGACAO,
        blank=True,
    )
    fin_nfe = models.CharField(max_length=1, blank=True)
    nat_op = models.CharField(max_length=60, blank=True)
    chave_nfe_referenciada = models.CharField(max_length=44, blank=True)
    serie_nfe = models.CharField(max_length=3, blank=True)
    numero_nfe = models.CharField(
        max_length=9,
        blank=True,
        help_text='Número fiscal (nNF) — distinto do número interno.',
    )
    codigo_numerico = models.CharField(max_length=8, blank=True)
    digito_verificador = models.CharField(max_length=1, blank=True)
    numero_reservado_em = models.DateTimeField(null=True, blank=True)
    numero_reservado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entradas_numeracao_reservada',
    )
    status_emissao_sefaz = models.CharField(
        max_length=32,
        choices=StatusEmissaoSefaz.choices,
        blank=True,
    )
    xml_nfe_gerado = models.TextField(blank=True)
    xml_assinado = models.TextField(blank=True)
    xml_envio = models.TextField(blank=True)
    xml_retorno = models.TextField(blank=True)
    xml_autorizado = models.TextField(blank=True)
    xml_retorno_lote = models.TextField(blank=True)
    xml_protocolo = models.TextField(blank=True)
    xml_envio_lote = models.TextField(blank=True)
    protocolo_autorizacao = models.CharField(max_length=20, blank=True)
    autorizada_em = models.DateTimeField(null=True, blank=True)
    cstat_autorizacao = models.CharField(max_length=4, blank=True)
    motivo_autorizacao = models.TextField(blank=True)
    cstat_lote = models.CharField(max_length=4, blank=True)
    xmotivo_lote = models.TextField(blank=True)
    recibo_lote = models.CharField(max_length=20, blank=True)

    # ERP 4.0.16.x — efeitos de devolução no pedido original
    efeitos_devolucao_aplicados_em = models.DateTimeField(
        null=True, blank=True, help_text='Quando o estorno de quantidade_faturada foi aplicado no pedido.'
    )
    efeitos_devolucao_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='efeitos_devolucao_nfe_entrada_aplicados',
        help_text='Usuário que aplicou/estornou os efeitos da devolução.',
    )

    def save(self, *args, **kwargs):
        # Entrada própria: a destinatária é a própria emitente.
        if self.empresa_emitente_id and self.tipo_origem in (
            self.TipoOrigem.ENTRADA_PROPRIA_IMPORTADA,
            self.TipoOrigem.ENTRADA_PROPRIA_EMITIDA,
        ):
            self.empresa_destinataria_id = self.empresa_emitente_id
        if not self.empresa_destinataria_id:
            self.empresa_destinataria_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-data', 'numero']
        verbose_name = 'NF entrada'
        constraints = [
            models.UniqueConstraint(
                fields=['chave_acesso'],
                condition=~models.Q(chave_acesso=''),
                name='uniq_nf_entrada_chave_acesso_nao_vazia',
            ),
        ]


class ItemNFeEntrada(models.Model):
    nf = models.ForeignKey(NFeEntrada, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    corrida = models.ForeignKey(
        'corridas.Corrida',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    snapshot_produto = models.JSONField(default=dict, blank=True)
    numero_item = models.PositiveSmallIntegerField(null=True, blank=True)
    ncm = models.CharField(max_length=8, blank=True)
    cfop = models.CharField(max_length=4, blank=True)
    unidade = models.CharField(max_length=6, blank=True)
    descricao_xml = models.CharField(max_length=120, blank=True)
    impostos_json = models.JSONField(default=dict, blank=True)


class NFeSaida(models.Model):
    class ModoAtendimentoEstoque(models.TextChoices):
        IMEDIATO = 'IMEDIATO', 'Baixa física na emissão'
        ANTECIPADO = 'ANTECIPADO', 'Compromisso sem baixa física'

    numero = models.CharField(max_length=64)
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nf_saidas',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nf_saidas',
    )
    nfe_entrada_conferencia_origem = models.ForeignKey(
        'fiscal.NFeEntradaConferencia',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nf_saidas_devolucao_compra',
    )
    fin_nfe = models.CharField(
        max_length=1,
        blank=True,
        default='1',
        help_text='finalidade da NF-e (1=normal, 4=devolução). Default: 1.',
    )
    chave_nfe_referenciada = models.CharField(
        max_length=44,
        blank=True,
        help_text='Chave da NF-e referenciada (obrigatória quando fin_nfe=4).',
    )
    data = models.DateField()
    valor_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    modo_atendimento_estoque = models.CharField(
        max_length=16,
        choices=ModoAtendimentoEstoque.choices,
        default=ModoAtendimentoEstoque.IMEDIATO,
    )
    status = models.CharField(max_length=64, blank=True)
    condicao_pagamento_texto = models.CharField(max_length=120, blank=True)
    dias_parcelas = ArrayField(models.IntegerField(), default=list, blank=True)
    quantidade_parcelas = models.PositiveSmallIntegerField(default=0)
    vencimentos_finais = ArrayField(models.DateField(), default=list, blank=True)
    titulos_receber = models.JSONField(default=list, blank=True)
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas',
    )
    faturamento_pedido_venda = models.ForeignKey(
        'comercial.FaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_geradas',
    )
    observacao_origem = models.TextField(
        blank=True,
        help_text='Observação da geração a partir do faturamento (rascunho).',
    )
    motivo_cancelamento = models.TextField(
        blank=True,
        help_text='Motivo do cancelamento interno (simulação pré-SEFAZ).',
    )
    cancelada_em = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_canceladas',
    )
    efeitos_autorizacao_aplicados_em = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Quando os efeitos operacionais de autorização (interna) foram aplicados.',
    )
    efeitos_cancelamento_aplicados_em = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Quando os efeitos operacionais de cancelamento (interno) foram aplicados.',
    )
    efeitos_cancelamento_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_cancelamento_efeitos',
    )
    transportadora = models.ForeignKey(
        'cadastros.Transportadora',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas',
    )
    modalidade_frete = models.CharField(
        max_length=1,
        blank=True,
        default='9',
        help_text='Modalidade do frete (9=sem frete, 0=CIF, 1=FOB, etc.).',
    )
    valor_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    quantidade_volumes = models.PositiveIntegerField(default=0)
    peso_bruto = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    peso_liquido = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    observacoes_nfe = models.TextField(
        blank=True,
        help_text='Observações complementares da NF-e (editáveis em rascunho).',
    )
    informacoes_adicionais = models.TextField(
        blank=True,
        help_text='Informações adicionais de interesse do fisco/contribuinte.',
    )
    pedido_cliente_numero = models.CharField(max_length=64, blank=True)
    pedido_cliente_observacao = models.TextField(blank=True)
    informacoes_fisco = models.TextField(
        blank=True,
        help_text='Informações ao Fisco (prévia/preparatório).',
    )
    observacoes_internas = models.TextField(
        blank=True,
        help_text='Observações internas ERP — não saem no XML/DANFE.',
    )
    especie_volumes = models.CharField(max_length=64, blank=True)
    marca_volumes = models.CharField(max_length=64, blank=True)
    numeracao_volumes = models.CharField(max_length=64, blank=True)
    placa_veiculo = models.CharField(max_length=16, blank=True)
    uf_veiculo = models.CharField(max_length=2, blank=True)
    # NF-e 4.00 — grupo transp: entrega e retirada (opcionais, leiaute 4.00).
    # Preenchimento manual na tela de conferencia de emissao de saida.
    entrega_xLgr = models.CharField(max_length=60, blank=True, null=True)
    entrega_nro = models.CharField(max_length=60, blank=True, null=True)
    entrega_xCmp = models.CharField(max_length=60, blank=True, null=True)
    entrega_xBairro = models.CharField(max_length=60, blank=True, null=True)
    entrega_xMun = models.CharField(max_length=60, blank=True, null=True)
    entrega_UF = models.CharField(max_length=2, blank=True, null=True)
    entrega_CEP = models.CharField(max_length=8, blank=True, null=True)
    entrega_cMun = models.CharField(max_length=7, blank=True, null=True)
    entrega_cUF = models.CharField(max_length=2, blank=True, null=True)
    entrega_xNome = models.CharField(max_length=60, blank=True, null=True)
    # TLocal exige choice CNPJ|CPF: exatamente um dos dois por grupo.
    entrega_cnpj = models.CharField(max_length=14, blank=True, null=True)
    entrega_cpf = models.CharField(max_length=11, blank=True, null=True)
    retirada_xLgr = models.CharField(max_length=60, blank=True, null=True)
    retirada_nro = models.CharField(max_length=60, blank=True, null=True)
    retirada_xCmp = models.CharField(max_length=60, blank=True, null=True)
    retirada_xBairro = models.CharField(max_length=60, blank=True, null=True)
    retirada_xMun = models.CharField(max_length=60, blank=True, null=True)
    retirada_UF = models.CharField(max_length=2, blank=True, null=True)
    retirada_CEP = models.CharField(max_length=8, blank=True, null=True)
    retirada_cMun = models.CharField(max_length=7, blank=True, null=True)
    retirada_cUF = models.CharField(max_length=2, blank=True, null=True)
    retirada_xNome = models.CharField(max_length=60, blank=True, null=True)
    retirada_cnpj = models.CharField(max_length=14, blank=True, null=True)
    retirada_cpf = models.CharField(max_length=11, blank=True, null=True)
    ind_final = models.CharField(
        max_length=1,
        default='1',
        help_text='Indicador consumidor final (0=Não, 1=Sim).',
    )
    ind_pres = models.CharField(
        max_length=1,
        default='1',
        help_text='Indicador de presença do comprador (tabela NF-e).',
    )
    indicadores_fiscais_confirmados = models.BooleanField(
        default=False,
        help_text='Usuário confirmou indFinal e indPres na conferência.',
    )

    # DIFAL — local de entrega diferente do destinatário (alínea "b", não contribuinte).
    # Auditoria da UF eleita; o ICMS/CFOP continuam vindo da regra cadastral.
    class DifalFundamento(models.TextChoices):
        ALINEA_A = 'ALINEA_A', 'Alínea "a" — contribuinte (partilha)'
        ALINEA_B = 'ALINEA_B', 'Alínea "b" — não contribuinte consumidor final'

    class DifalOrigemResolucao(models.TextChoices):
        CADASTRO = 'CADASTRO', 'UF cadastral do destinatário'
        ENTREGA = 'ENTREGA', 'UF do local de entrega'
        MANUAL = 'MANUAL', 'Informada manualmente'
        BLOQUEADO = 'BLOQUEADO', 'Bloqueada por pendência'

    difal_uf_destino = models.CharField(max_length=2, blank=True, null=True)
    difal_fundamento = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        choices=DifalFundamento.choices,
    )
    difal_origem_resolucao = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        choices=DifalOrigemResolucao.choices,
    )
    difal_confirmado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    difal_confirmado_em = models.DateTimeField(null=True, blank=True)
    difal_endereco_entrada_fisica_confirmado = models.BooleanField(
        default=False,
        help_text=(
            'Usuário confirmou que o endereço do grupo <entrega> é o local de entrada física '
            'da mercadoria. Obrigatório quando a UF de entrega diverge da UF cadastral.'
        ),
    )

    class StatusConferencia(models.TextChoices):
        EM_CONFERENCIA = 'EM_CONFERENCIA', 'Em conferência'
        COM_PENDENCIAS = 'COM_PENDENCIAS', 'Com pendências'
        CONFERIDA = 'CONFERIDA', 'Conferida'
        PRONTA_PARA_EMISSAO = 'PRONTA_PARA_EMISSAO', 'Pronta para emissão'

    status_conferencia = models.CharField(
        max_length=24,
        choices=StatusConferencia.choices,
        default=StatusConferencia.EM_CONFERENCIA,
    )
    conferencia_validada_em = models.DateTimeField(null=True, blank=True)
    conferencia_validada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_conferencia_validadas',
    )
    conferencia_marcada_pronta_em = models.DateTimeField(null=True, blank=True)
    conferencia_marcada_pronta_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_conferencia_prontas',
    )
    conferencia_ultima_mensagem = models.TextField(blank=True)
    xml_preliminar = models.TextField(
        blank=True,
        help_text='XML NF-e 4.00 preliminar (conferência). Não é XML autorizado/assinado.',
    )
    xml_preliminar_gerado_em = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Última geração do XML preliminar.',
    )
    chave_acesso_preliminar = models.CharField(
        max_length=44,
        blank=True,
        db_index=True,
        help_text='Chave calculada do XML preliminar — sem protocolo SEFAZ.',
    )
    serie_fiscal_preliminar = models.CharField(
        max_length=3,
        blank=True,
        help_text='Série fiscal no XML preliminar (homologação).',
    )
    numero_fiscal_preliminar = models.CharField(
        max_length=9,
        blank=True,
        help_text='nNF numérico no XML preliminar (não é o número interno RASCUNHO-*).',
    )

    # NF-e 4.0.2 — emissão SEFAZ (homologação / produção)
    class AmbienteEmissao(models.TextChoices):
        HOMOLOGACAO = 'homologacao', 'Homologação'
        PRODUCAO = 'producao', 'Produção'

    class StatusEmissaoSefaz(models.TextChoices):
        NUMERACAO_RESERVADA = 'NUMERACAO_RESERVADA', 'Numeração reservada'
        XML_GERADO = 'XML_GERADO', 'XML oficial gerado'
        XML_ASSINADO = 'XML_ASSINADO', 'XML assinado'
        ENVIADA_HOMOLOGACAO = 'ENVIADA_HOMOLOGACAO', 'Enviada homologação'
        AUTORIZADA_HOMOLOGACAO = 'AUTORIZADA_HOMOLOGACAO', 'Autorizada homologação'
        REJEITADA_HOMOLOGACAO = 'REJEITADA_HOMOLOGACAO', 'Rejeitada homologação'
        ENVIADA_PRODUCAO = 'ENVIADA_PRODUCAO', 'Enviada produção'
        AUTORIZADA_PRODUCAO = 'AUTORIZADA_PRODUCAO', 'Autorizada produção'
        REJEITADA_PRODUCAO = 'REJEITADA_PRODUCAO', 'Rejeitada produção'
        ERRO_TRANSMISSAO = 'ERRO_TRANSMISSAO', 'Erro transmissão'
        LOTE_PROCESSADO_SEM_PROTOCOLO = 'LOTE_PROCESSADO_SEM_PROTOCOLO', 'Lote processado sem protocolo'
        AGUARDANDO_PROCESSAMENTO = 'AGUARDANDO_PROCESSAMENTO', 'Aguardando processamento SEFAZ'
        ERRO_RETORNO_SEFAZ = 'ERRO_RETORNO_SEFAZ', 'Erro retorno SEFAZ'

    empresa_emitente = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='nf_saidas_emitidas',
    )
    ambiente_emissao = models.CharField(
        max_length=16,
        choices=AmbienteEmissao.choices,
        blank=True,
    )
    serie_nfe = models.CharField(max_length=3, blank=True)
    numero_nfe = models.CharField(
        max_length=9,
        blank=True,
        help_text='Número fiscal (nNF) — numérico, distinto do número interno.',
    )
    codigo_numerico = models.CharField(max_length=8, blank=True)
    chave_acesso = models.CharField(max_length=44, blank=True, db_index=True)
    digito_verificador = models.CharField(max_length=1, blank=True)
    numero_reservado_em = models.DateTimeField(null=True, blank=True)
    numero_reservado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saidas_numeracao_reservada',
    )
    status_emissao_sefaz = models.CharField(
        max_length=32,
        choices=StatusEmissaoSefaz.choices,
        blank=True,
    )
    xml_assinado = models.TextField(blank=True)
    xml_envio = models.TextField(blank=True)
    xml_retorno = models.TextField(blank=True)
    xml_autorizado = models.TextField(
        blank=True,
        help_text='procNFe / XML autorizado com protocolo SEFAZ.',
    )
    protocolo_autorizacao = models.CharField(max_length=20, blank=True)
    autorizada_em = models.DateTimeField(null=True, blank=True)
    cstat_autorizacao = models.CharField(
        max_length=4,
        blank=True,
        help_text='cStat final da NF-e (infProt), não do lote.',
    )
    motivo_autorizacao = models.TextField(
        blank=True,
        help_text='xMotivo final da NF-e (infProt), não do lote.',
    )
    cstat_lote = models.CharField(max_length=4, blank=True)
    xmotivo_lote = models.TextField(blank=True)
    recibo_lote = models.CharField(max_length=20, blank=True)
    xml_retorno_lote = models.TextField(blank=True)
    xml_protocolo = models.TextField(blank=True)
    xml_nfe_gerado = models.TextField(
        blank=True,
        help_text='XML NF-e antes da assinatura (emissão oficial).',
    )
    xml_envio_lote = models.TextField(
        blank=True,
        help_text='XML enviNFe enviado à SEFAZ.',
    )

    tipo_emissao = models.CharField(
        max_length=1,
        default='1',
        blank=True,
        choices=(
            ('1', 'Emissão normal'),
            ('4', 'EPEC — Contingência'),
            ('6', 'SVC-AN — Contingência'),
            ('7', 'SVC-RS — Contingência'),
        ),
        help_text='tpEmis do XML oficial: 1 normal, 4 EPEC, 6 SVC-AN, 7 SVC-RS.',
    )

    # Entrega física comprovada pelo canhoto assinado (Onda 2, Expedição):
    # vale para entrega no cliente ou na transportadora.
    entregue_em = models.DateTimeField(null=True, blank=True, db_index=True)
    entrega_local_tipo = models.CharField(
        max_length=16,
        blank=True,
        choices=(('CLIENTE', 'Cliente'), ('TRANSPORTADORA', 'Transportadora')),
    )
    entrega_recebedor_nome = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ['-data', 'numero']
        verbose_name = 'NF saída'
        constraints = [
            models.CheckConstraint(
                name='nf_saida_exatamente_um_de_cliente_fornecedor',
                condition=(
                    (models.Q(cliente__isnull=False)
                     & models.Q(fornecedor__isnull=True))
                    | (models.Q(cliente__isnull=True)
                       & models.Q(fornecedor__isnull=False))
                ),
            ),
        ]


class NFeSaidaEvento(models.Model):
    """Trilha operacional da NF-e Saída (rascunho, efeitos internos — sem SEFAZ)."""

    class TipoEvento(models.TextChoices):
        RASCUNHO_CRIADO = 'RASCUNHO_CRIADO', 'Rascunho criado'
        VALIDADA = 'VALIDADA', 'Validada (pré-emissão)'
        AUTORIZACAO_EFEITOS_APLICADOS = 'AUTORIZACAO_EFEITOS_APLICADOS', 'Efeitos de autorização aplicados (interno)'
        CANCELAMENTO_EFEITOS_APLICADOS = 'CANCELAMENTO_EFEITOS_APLICADOS', 'Efeitos de cancelamento aplicados (interno)'
        CANCELADA = 'CANCELADA', 'Cancelada (interno)'
        ESTORNO_FATURAMENTO = 'ESTORNO_FATURAMENTO', 'Estorno de faturamento vinculado'
        ESTORNO_FATURAMENTO_PRE_AUTORIZACAO_NFE = (
            'ESTORNO_FATURAMENTO_PRE_AUTORIZACAO_NFE',
            'Estorno de faturamento antes da autorização SEFAZ',
        )
        DESCARTE_RASCUNHO_NFE = 'DESCARTE_RASCUNHO_NFE', 'Descarte interno de NF-e rascunho'
        NUMERACAO_LIBERADA_DESCARTE = 'NUMERACAO_LIBERADA_DESCARTE', 'Numeração liberada após descarte local'
        NUMERACAO_REUTILIZADA = 'NUMERACAO_REUTILIZADA', 'Numeração reutilizada de descarte local'
        NUMERACAO_RECUPERADA_LOCALMENTE = (
            'NUMERACAO_RECUPERADA_LOCALMENTE',
            'Numeração recuperada administrativamente (local)',
        )
        IMPOSTOS_ATUALIZADOS = 'IMPOSTOS_ATUALIZADOS', 'Impostos atualizados da regra atual'
        CONFERENCIA_SALVA = 'CONFERENCIA_SALVA', 'Conferência salva'
        CONFERENCIA_VALIDADA = 'CONFERENCIA_VALIDADA', 'Conferência validada'
        CONFERENCIA_COM_PENDENCIAS = 'CONFERENCIA_COM_PENDENCIAS', 'Conferência com pendências'
        PRONTA_PARA_EMISSAO = 'PRONTA_PARA_EMISSAO', 'Pronta para emissão'
        PRONTIDAO_INVALIDADA = 'PRONTIDAO_INVALIDADA', 'Prontidão invalidada'
        OBSERVACAO = 'OBSERVACAO', 'Observação'
        EMISSAO_HOMOLOGACAO_INICIADA = 'EMISSAO_HOMOLOGACAO_INICIADA', 'Emissão homologação iniciada'
        NUMERACAO_RESERVADA = 'NUMERACAO_RESERVADA', 'Numeração reservada'
        XML_OFICIAL_GERADO = 'XML_OFICIAL_GERADO', 'XML oficial gerado'
        XML_ASSINADO = 'XML_ASSINADO', 'XML assinado'
        NFE_ENVIADA_HOMOLOGACAO = 'NFE_ENVIADA_HOMOLOGACAO', 'NF-e enviada homologação'
        NFE_AUTORIZADA_HOMOLOGACAO = 'NFE_AUTORIZADA_HOMOLOGACAO', 'NF-e autorizada homologação'
        NFE_REJEITADA_HOMOLOGACAO = 'NFE_REJEITADA_HOMOLOGACAO', 'NF-e rejeitada homologação'
        EMISSAO_PRODUCAO_INICIADA = 'EMISSAO_PRODUCAO_INICIADA', 'Emissão produção iniciada'
        NFE_ENVIADA_PRODUCAO = 'NFE_ENVIADA_PRODUCAO', 'NF-e enviada produção'
        NFE_AUTORIZADA_PRODUCAO = 'NFE_AUTORIZADA_PRODUCAO', 'NF-e autorizada produção'
        NFE_REJEITADA_PRODUCAO = 'NFE_REJEITADA_PRODUCAO', 'NF-e rejeitada produção'
        ERRO_TRANSMISSAO_SEFAZ = 'ERRO_TRANSMISSAO_SEFAZ', 'Erro transmissão SEFAZ'
        CONSULTA_SITUACAO_SEFAZ = 'CONSULTA_SITUACAO_SEFAZ', 'Consulta situação SEFAZ'
        CARTA_CORRECAO_EMITIDA = 'CARTA_CORRECAO_EMITIDA', 'Carta de Correção emitida'
        CANCELAMENTO_SEFAZ_EMITIDO = 'CANCELAMENTO_SEFAZ_EMITIDO', 'Cancelamento SEFAZ emitido'
        INUTILIZACAO_SEFAZ_EMITIDA = 'INUTILIZACAO_SEFAZ_EMITIDA', 'Inutilização SEFAZ emitida'
        CONTINGENCIA_ATIVADA = 'CONTINGENCIA_ATIVADA', 'Contingência SEFAZ ativada'
        CONTINGENCIA_EPEC_ATIVADA = 'CONTINGENCIA_EPEC_ATIVADA', 'NF-e emitida em contingência (EPEC)'
        CONTINGENCIA_EMITIDA = 'CONTINGENCIA_EMITIDA', 'NF-e emitida em contingência'
        CONTINGENCIA_TRANSMITIDA = 'CONTINGENCIA_TRANSMITIDA', 'NF-e de contingência transmitida'

    nfe_saida = models.ForeignKey(
        NFeSaida,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    tipo_evento = models.CharField(max_length=40, choices=TipoEvento.choices)
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_nfe_saida',
    )
    faturamento_pedido_venda = models.ForeignKey(
        'comercial.FaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_nfe_saida',
    )
    status_anterior = models.CharField(max_length=64, blank=True)
    status_novo = models.CharField(max_length=64, blank=True)
    resumo = models.JSONField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_nfe_saida_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(fields=['nfe_saida', '-criado_em']),
        ]


class NFeSaidaEnvioEmail(models.Model):
    """Log de envio manual de DANFE/XML autorizado por e-mail — sem efeito fiscal."""

    class StatusEnvio(models.TextChoices):
        SUCESSO = 'SUCESSO', 'Sucesso'
        ERRO = 'ERRO', 'Erro'

    nfe_saida = models.ForeignKey(
        NFeSaida,
        on_delete=models.CASCADE,
        related_name='envios_email',
    )
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saida_envios_email',
    )
    enviado_em = models.DateTimeField(auto_now_add=True)
    destinatario = models.CharField(max_length=320)
    copias = models.TextField(blank=True, help_text='Destinatários em cópia (separados por vírgula).')
    assunto = models.CharField(max_length=255)
    ambiente = models.CharField(max_length=16, blank=True)
    status_envio = models.CharField(max_length=8, choices=StatusEnvio.choices)
    mensagem_erro = models.TextField(blank=True)
    anexo_xml = models.BooleanField(default=False)
    anexo_danfe_pdf = models.BooleanField(default=False)

    class Meta:
        ordering = ['-enviado_em', '-id']
        verbose_name = 'Envio e-mail NF-e Saída'
        verbose_name_plural = 'Envios e-mail NF-e Saída'
        indexes = [
            models.Index(fields=['nfe_saida', '-enviado_em']),
            models.Index(fields=['status_envio', '-enviado_em']),
        ]

    def __str__(self) -> str:
        return f'Envio NF-e {self.nfe_saida_id} → {self.destinatario} ({self.status_envio})'


class ItemNFeSaida(models.Model):
    nf = models.ForeignKey(NFeSaida, on_delete=models.CASCADE, related_name='itens')
    item_faturamento_pedido = models.ForeignKey(
        'comercial.ItemFaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_nfe_saida',
    )
    produto = models.ForeignKey('produtos.Produto', on_delete=models.PROTECT)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    # Preço unitário fiscal (vUnCom): até 3 casas na aplicação; DB com 4 para alinhar
    # ao faturamento. max_digits=16 preserva 12 inteiros de numeric(14,2) anterior.
    valor = models.DecimalField(max_digits=16, decimal_places=4)
    corrida = models.ForeignKey(
        'corridas.Corrida',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    snapshot_produto = models.JSONField(default=dict, blank=True)
    snapshot_fiscal = models.JSONField(null=True, blank=True)
    snapshot_comercial = models.JSONField(null=True, blank=True)
    pedido_cliente_numero = models.CharField(max_length=64, blank=True)
    pedido_cliente_item = models.CharField(max_length=64, blank=True)
    observacao_item = models.TextField(blank=True)
    informacao_adicional_item = models.TextField(blank=True)

    class Meta:
        ordering = ['id']


class ItemDevolucaoCompra(models.Model):
    """Vínculo item a item entre NFeSaida de devolução e ItemNFeEntradaConferencia.

    Controla quantidade devolvida para impedir devolver mais do que foi recebido.
    """

    item_nf_saida = models.OneToOneField(
        ItemNFeSaida,
        on_delete=models.CASCADE,
        related_name='devolucao_compra',
    )
    item_conferencia = models.ForeignKey(
        'ItemNFeEntradaConferencia',
        on_delete=models.PROTECT,
        related_name='devolucoes_compra',
    )
    quantidade_devolvida = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        help_text='Quantidade (na unidade de estoque da conferência) devolvida.',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Item de devolução de compra'
        verbose_name_plural = 'Itens de devolução de compra'
        constraints = [
            models.UniqueConstraint(
                fields=['item_conferencia', 'item_nf_saida'],
                name='item_devolucao_compra_unico_por_item_saida',
            ),
        ]


class AtendimentoEstoque(models.Model):
    class OrigemTipo(models.TextChoices):
        NF_SAIDA = 'NF_SAIDA', 'NF de saída'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        PARCIAL = 'PARCIAL', 'Parcial'
        ATENDIDO = 'ATENDIDO', 'Atendido'
        CANCELADO = 'CANCELADO', 'Cancelado'

    origem_tipo = models.CharField(
        max_length=16,
        choices=OrigemTipo.choices,
        default=OrigemTipo.NF_SAIDA,
    )
    item_nf_saida = models.ForeignKey(
        ItemNFeSaida,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='atendimentos_estoque',
    )
    nf_saida = models.ForeignKey(
        NFeSaida,
        on_delete=models.CASCADE,
        related_name='atendimentos_estoque',
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.PROTECT,
        related_name='atendimentos_estoque',
    )
    quantidade_comprometida = models.DecimalField(max_digits=14, decimal_places=3)
    quantidade_atendida = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    unidade = models.CharField(max_length=16, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDENTE,
    )
    estoque_fisico_aplicado = models.BooleanField(default=False)
    estoque_aplicado_em = models.DateTimeField(null=True, blank=True)
    observacoes = models.TextField(blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    atendido_em = models.DateTimeField(null=True, blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(fields=['produto', 'status']),
            models.Index(fields=['nf_saida', 'status']),
            models.Index(fields=['criado_em']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade_comprometida__gt=0),
                name='ck_atend_estoque_qtd_comprometida_pos',
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade_atendida__gte=0),
                name='ck_atend_estoque_qtd_atendida_nonneg',
            ),
            models.CheckConstraint(
                condition=models.Q(status='CANCELADO')
                | models.Q(quantidade_atendida__lte=models.F('quantidade_comprometida')),
                name='ck_atend_estoque_qtd_atend_lte_comp',
            ),
            models.UniqueConstraint(
                fields=['item_nf_saida'],
                condition=models.Q(~models.Q(status='CANCELADO'), item_nf_saida__isnull=False),
                name='uniq_atend_estoque_item_nf_saida_ativo',
            ),
        ]

    def __str__(self) -> str:
        return f'Atendimento #{self.pk} NF {self.nf_saida_id} item {self.item_nf_saida_id}'


class AtendimentoEstoqueLinha(models.Model):
    atendimento = models.ForeignKey(
        AtendimentoEstoque,
        on_delete=models.CASCADE,
        related_name='linhas',
    )
    item_conferencia = models.ForeignKey(
        'ItemNFeEntradaConferencia',
        on_delete=models.PROTECT,
        related_name='linhas_atendimento_estoque',
    )
    conferencia = models.ForeignKey(
        'NFeEntradaConferencia',
        on_delete=models.PROTECT,
        related_name='linhas_atendimento_estoque',
    )
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    item_certificado_fornecedor = models.ForeignKey(
        'qualidade.ItemCertificadoFornecedorEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='linhas_atendimento_estoque',
    )
    corrida_texto = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['criado_em', 'id']
        indexes = [
            models.Index(fields=['atendimento']),
            models.Index(fields=['item_conferencia']),
            models.Index(fields=['conferencia']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade__gt=0),
                name='ck_atend_estoque_linha_qtd_pos',
            ),
        ]

    def __str__(self) -> str:
        return f'Linha atend. #{self.pk} conf {self.item_conferencia_id} → atend {self.atendimento_id}'


class NFeSaidaHistoricaImportada(models.Model):
    """NF-e de saída emitida fora do ERP, importada por XML para base fiscal/gerencial."""

    chave_acesso = models.CharField(max_length=44, unique=True, db_index=True)
    numero = models.CharField(max_length=16)
    serie = models.CharField(max_length=4, blank=True)
    modelo = models.CharField(max_length=4, blank=True)
    dh_emissao = models.DateTimeField()
    tp_amb = models.CharField(max_length=1, blank=True)
    tp_nf = models.CharField(max_length=1, blank=True)
    nat_op = models.CharField(max_length=120, blank=True)
    versao_layout = models.CharField(max_length=16, blank=True)

    cstat = models.CharField(max_length=8, blank=True)
    xmotivo = models.CharField(max_length=255, blank=True)
    protocolo = models.CharField(max_length=30, blank=True)

    valor_produtos = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_total_nf = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_seg = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_desc = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_outro = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    emit_json = models.JSONField(default=dict, blank=True)
    dest_json = models.JSONField(default=dict, blank=True)
    totais_json = models.JSONField(default=dict, blank=True)
    reforma_e_outros_json = models.JSONField(default=dict, blank=True)
    prot_json = models.JSONField(default=dict, blank=True)
    cancelada = models.BooleanField(default=False)
    status_documento = models.CharField(max_length=32, default='autorizada')
    data_cancelamento = models.DateTimeField(null=True, blank=True)
    protocolo_evento = models.CharField(max_length=30, blank=True)
    tipo_evento = models.CharField(max_length=16, blank=True)
    evento_cancelamento_json = models.JSONField(default=dict, blank=True)
    evento_cancelamento_id = models.CharField(max_length=80, blank=True)

    empresa_emitente = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saida_historicas_importadas',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_saida_historicas_importadas',
    )
    papel_empresa_no_documento = models.CharField(max_length=32, blank=True)

    importada = models.BooleanField(default=True)
    origem_externa = models.BooleanField(default=True)
    historica = models.BooleanField(default=True)

    nome_arquivo = models.CharField(max_length=255, blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-dh_emissao', '-id']
        verbose_name = 'NF-e saída importada (histórico)'
        verbose_name_plural = 'NF-e saída importadas (histórico)'

    def __str__(self):
        return f'{self.chave_acesso} — {self.numero}/{self.serie}'


class NFeEntradaHistoricaImportada(models.Model):
    """NF-e de entrada emitida fora do ERP, importada por XML para base fiscal/gerencial."""

    chave_acesso = models.CharField(max_length=44, unique=True, db_index=True)
    numero = models.CharField(max_length=16)
    serie = models.CharField(max_length=4, blank=True)
    modelo = models.CharField(max_length=4, blank=True)
    dh_emissao = models.DateTimeField()
    tp_amb = models.CharField(max_length=1, blank=True)
    tp_nf = models.CharField(max_length=1, blank=True)
    nat_op = models.CharField(max_length=120, blank=True)
    versao_layout = models.CharField(max_length=16, blank=True)

    cstat = models.CharField(max_length=8, blank=True)
    xmotivo = models.CharField(max_length=255, blank=True)
    protocolo = models.CharField(max_length=30, blank=True)

    valor_produtos = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_total_nf = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_seg = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_desc = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    v_outro = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    emit_json = models.JSONField(default=dict, blank=True)
    dest_json = models.JSONField(default=dict, blank=True)
    totais_json = models.JSONField(default=dict, blank=True)
    reforma_e_outros_json = models.JSONField(default=dict, blank=True)
    prot_json = models.JSONField(default=dict, blank=True)

    empresa_destinataria = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entrada_historicas_importadas_como_destinataria',
    )
    fornecedor_emitente = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nf_entrada_historicas_importadas_como_emitente',
    )
    papel_empresa_no_documento = models.CharField(max_length=32, blank=True)

    importada = models.BooleanField(default=True)
    origem_externa = models.BooleanField(default=True)
    historica = models.BooleanField(default=True)

    nome_arquivo = models.CharField(max_length=255, blank=True)
    xml_conteudo = models.TextField(blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-dh_emissao', '-id']
        verbose_name = 'NF-e entrada importada (histórico)'
        verbose_name_plural = 'NF-e entrada importadas (histórico)'

    def __str__(self):
        return f'{self.chave_acesso} — {self.numero}/{self.serie}'


class ItemNFeEntradaHistoricaImportada(models.Model):
    nf = models.ForeignKey(
        NFeEntradaHistoricaImportada,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    n_item = models.PositiveIntegerField()
    prod_json = models.JSONField(default=dict, blank=True)
    imposto_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['nf_id', 'n_item']

    def __str__(self):
        return f'Item {self.n_item} NF entrada hist. {self.nf_id}'


class NFeEntradaConferencia(models.Model):
    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        CONFERIDA = 'CONFERIDA', 'Conferida'
        PREPARADA = 'PREPARADA', 'Entrada preparada'
        CANCELADA = 'CANCELADA', 'Cancelada/Revertida'

    class FinalidadeEntrada(models.TextChoices):
        COMPRA_REVENDA = 'COMPRA_REVENDA', 'Comprar para Revenda'
        CONSUMO_PROPRIIO = 'CONSUMO_PROPRIIO', 'Uso e Consumo / Ativo'
        INDUSTRIALIZACAO = 'INDUSTRIALIZACAO', 'Industrialização / Insumo'
        DEVOLUCAO_VENDA = 'DEVOLUCAO_VENDA', 'Devolução de Venda'
        BONIFICACAO = 'BONIFICACAO', 'Bonificação Recebida'
        FRETE_TRANSPORTE = 'FRETE_TRANSPORTE', 'Frete / Transporte'
        OUTROS = 'OUTROS', 'Outros'

    nf_entrada_historica = models.OneToOneField(
        NFeEntradaHistoricaImportada,
        on_delete=models.CASCADE,
        related_name='conferencia',
    )
    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conferencias_nf_entrada',
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDENTE)
    chegada_em = models.DateTimeField(null=True, blank=True)
    recebido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
    )
    local_recebimento = models.CharField(max_length=255, blank=True, default='')
    observacao_chegada = models.TextField(blank=True, default='')
    finalidade_entrada = models.CharField(
        max_length=32,
        choices=FinalidadeEntrada.choices,
        blank=True,
        default='',
        help_text='Definida pelo operador ao iniciar. Alimenta o match fiscal.',
    )
    divergencias_aceitas = models.BooleanField(default=False)
    observacao_divergencias = models.TextField(blank=True)
    preparado_em = models.DateTimeField(null=True, blank=True)
    estoque_aplicado_em = models.DateTimeField(null=True, blank=True)
    estoque_aplicado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conferencias_estoque_aplicado',
    )
    estoque_aplicado_observacao = models.TextField(blank=True)
    pedido_baixa_aplicado_em = models.DateTimeField(null=True, blank=True)
    pedido_baixa_aplicado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conferencias_pedido_baixa_aplicado',
    )
    data_entrada = models.DateField(
        null=True,
        blank=True,
        help_text='Data operacional/fiscal de entrada informada pelo usuário na finalização.',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-atualizado_em', '-id']


class NFeEntradaConferenciaReaberturaEvento(models.Model):
    """Trilha imutável da reabertura operacional de entrada de fornecedor."""

    TIPO_OPERACAO = 'REABERTURA_ENTRADA_FORNECEDOR'

    conferencia = models.ForeignKey(
        NFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='eventos_reabertura',
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reaberturas_conferencia_nfe_entrada',
    )
    tipo_operacao = models.CharField(max_length=48, default=TIPO_OPERACAO, editable=False)
    motivo = models.TextField()
    estado_anterior = models.CharField(max_length=16)
    estado_posterior = models.CharField(max_length=16)
    resumo_tecnico = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(
                fields=['conferencia', 'criado_em'],
                name='fiscal_reab_conf_criado_idx',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Eventos de reabertura são imutáveis.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Eventos de reabertura são imutáveis.')


class ItemNFeEntradaConferencia(models.Model):
    class Status(models.TextChoices):
        PENDENTE_PRODUTO = 'PENDENTE_PRODUTO', 'Pendente produto'
        PRODUTO_VINCULADO = 'PRODUTO_VINCULADO', 'Produto vinculado'
        CONFERIDO = 'CONFERIDO', 'Conferido'
        DIVERGENTE = 'DIVERGENTE', 'Divergente'
        IGNORADO = 'IGNORADO', 'Ignorado'

    conferencia = models.ForeignKey(
        NFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    item_nfe_historico = models.OneToOneField(
        ItemNFeEntradaHistoricaImportada,
        on_delete=models.CASCADE,
        related_name='item_conferencia',
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_conferencia_nfe_entrada',
    )
    item_pedido_compra = models.ForeignKey(
        'comercial.ItemPedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='itens_conferencia_nfe_entrada',
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDENTE_PRODUTO)
    motivo_ignorado = models.CharField(max_length=255, blank=True)
    observacao = models.TextField(blank=True)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    rastreabilidade_observacao = models.CharField(max_length=255, blank=True)
    unidade_nf = models.CharField(max_length=16, blank=True)
    quantidade_nf = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    valor_unitario_nf = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal('0'))
    valor_total_nf = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    unidade_estoque_calculada = models.CharField(max_length=16, blank=True)
    quantidade_estoque_calculada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    peso_total_kg = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    metros_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    barras_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    toneladas_total = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    divergencias = models.JSONField(default=list, blank=True)
    alertas = models.JSONField(default=list, blank=True)
    snapshot_produto = models.JSONField(default=dict, blank=True)
    snapshot_pedido = models.JSONField(default=dict, blank=True)
    estoque_aplicado_em = models.DateTimeField(null=True, blank=True)
    quantidade_estoque_aplicada = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal('0'),
    )
    corrida_estoque = models.ForeignKey(
        'corridas.Corrida',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='itens_conferencia_entrada',
    )
    estoque_corrida = models.ForeignKey(
        'EstoqueCorrida',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='itens_conferencia_entrada',
    )
    quantidade_pedido_baixada = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal('0'),
    )
    pedido_baixa_aplicada_em = models.DateTimeField(null=True, blank=True)
    conversao_estoque_auditoria = models.JSONField(default=dict, blank=True)
    # Classificação fiscal efetiva (override manual auditável). Vazio = XML/regra.
    ncm_efetivo = models.CharField(max_length=8, blank=True)
    cfop_entrada_efetivo = models.CharField(max_length=8, blank=True)
    cst_icms_efetivo = models.CharField(max_length=4, blank=True)
    csosn_efetivo = models.CharField(max_length=4, blank=True)
    cst_ipi_efetivo = models.CharField(max_length=4, blank=True)
    cst_pis_efetivo = models.CharField(max_length=4, blank=True)
    cst_cofins_efetivo = models.CharField(max_length=4, blank=True)
    cst_icms_st_efetivo = models.CharField(max_length=4, blank=True)
    origem_mercadoria_efetivo = models.CharField(max_length=2, blank=True)
    modalidade_bc_icms_efetivo = models.CharField(max_length=4, blank=True)
    codigo_beneficio_efetivo = models.CharField(max_length=20, blank=True)
    motivo_desoneracao_efetivo = models.CharField(max_length=4, blank=True)
    base_icms_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_icms_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_icms_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    reducao_bc_icms_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    base_icms_st_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_icms_st_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_icms_st_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    mva_st_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    reducao_bc_st_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    aliquota_fcp_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_fcp_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_fcp_st_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_fcp_st_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    base_ipi_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_ipi_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_ipi_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    base_pis_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_pis_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_pis_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    reducao_base_pis_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    base_cofins_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    aliquota_cofins_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    valor_cofins_efetivo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    reducao_base_cofins_efetivo = models.DecimalField(max_digits=7, decimal_places=4, null=True, blank=True)
    motivo_ajuste_fiscal = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['item_nfe_historico__n_item']


class ItemConferenciaFiscalOverride(models.Model):
    """Trilha de auditoria de cada ajuste manual de classificação fiscal."""

    item_conferencia = models.ForeignKey(
        ItemNFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='fiscal_overrides',
    )
    campo = models.CharField(max_length=64)
    valor_anterior = models.CharField(max_length=120, blank=True)
    valor_novo = models.CharField(max_length=120, blank=True)
    motivo = models.TextField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='ajustes_fiscais_conferencia',
    )
    usuario_nome = models.CharField(max_length=150, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    snapshot_regra = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-criado_em']
        indexes = [
            models.Index(fields=['item_conferencia', '-criado_em'], name='fiscal_over_item_criado_idx'),
        ]
        permissions = [
            ('can_adjust_fiscal_classification', 'Pode ajustar classificação fiscal'),
        ]

    def __str__(self) -> str:
        return f'{self.campo}: {self.valor_anterior or "—"} -> {self.valor_novo or "—"}'


class ItemConferenciaDecisaoFiscal(models.Model):
    """Decisão fiscal humana explícita e auditável por item da conferência de entrada."""

    class Origem(models.TextChoices):
        SUGESTAO = 'SUGESTAO', 'Sugestão da regra'
        MANUAL = 'MANUAL', 'Ajuste manual'
        RESOLUCAO_AMBIGUIDADE = 'RESOLUCAO_AMBIGUIDADE', 'Resolução de ambiguidade'

    item_conferencia = models.OneToOneField(
        ItemNFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='decisao_fiscal',
    )
    origem = models.CharField(max_length=32, choices=Origem.choices, default=Origem.SUGESTAO)
    alterado_manualmente = models.BooleanField(default=False)
    regra_id = models.IntegerField(null=True, blank=True)
    cenario_id = models.IntegerField(null=True, blank=True)
    valores_json = models.JSONField(default=dict, blank=True)
    motivo = models.TextField(blank=True)
    produto_id_snapshot = models.IntegerField(null=True, blank=True)
    empresa_id_snapshot = models.IntegerField(null=True, blank=True)
    finalidade_snapshot = models.CharField(max_length=32, blank=True)
    sugestao_hash_snapshot = models.CharField(max_length=64, blank=True)
    confirmado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='decisoes_fiscais_conferencia',
    )
    confirmado_por_nome = models.CharField(max_length=150, blank=True)
    confirmado_em = models.DateTimeField(auto_now=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['item_conferencia'], name='fiscal_dec_item_idx'),
        ]

    def __str__(self) -> str:
        return f'Decisão item #{self.item_conferencia_id} ({self.origem})'


class ItemNFeEntradaConferenciaEquivalencia(models.Model):
    item_conferencia = models.ForeignKey(
        ItemNFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='equivalencias',
    )
    ordem = models.PositiveSmallIntegerField(default=1)
    metros = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    barras = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    qtd_barras = models.PositiveIntegerField(null=True, blank=True)
    comprimento_unitario_m = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    peso_kg = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    peso_por_metro_utilizado = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ['ordem', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['item_conferencia', 'ordem'],
                name='uniq_item_conf_equivalencia_ordem',
            ),
        ]


class EstoqueBarra(models.Model):
    """Estoque físico rastreável por peça individual (barra em metros ou chapa/peça em kg).

    Originado da conferência NF-e entrada. A unidade base é definida em `unidade_base`
    (M para barra, KG para peça/chapa). Os campos `comprimento_original`/`saldo` são a
    fonte de verdade na unidade base; `comprimento_original_m`/`saldo_m` são mantidos
    apenas quando `unidade_base == 'M'` por compatibilidade de leitura.
    """

    class Status(models.TextChoices):
        DISPONIVEL = 'DISPONIVEL', 'Disponível'
        PARCIAL = 'PARCIAL', 'Parcial'
        CONSUMIDA = 'CONSUMIDA', 'Consumida'
        CANCELADA = 'CANCELADA', 'Cancelada'

    class TipoComposicao(models.TextChoices):
        BARRA_M = 'BARRA_M', 'Barra (metros)'
        PECA_KG = 'PECA_KG', 'Peça/chapa (kg)'

    class Origem(models.TextChoices):
        CONFERENCIA_NFE_ENTRADA = 'CONFERENCIA_NFE_ENTRADA', 'Conferência NF-e entrada'

    # Multiempresa: estoque fisico por empresa operante. Default Nexus
    # (legado monoempresa); a conferencia herda a empresa destinataria
    # da NF-e de entrada historica quando vinculada (ver
    # aplicacao_estoque_barra_conferencia).
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='estoque_barras',
        default=empresa_padrao_pk,
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.CASCADE,
        related_name='estoque_barras',
    )
    item_conferencia = models.ForeignKey(
        'ItemNFeEntradaConferencia',
        on_delete=models.CASCADE,
        related_name='estoque_barras',
    )
    equivalencia_entrada = models.ForeignKey(
        'ItemNFeEntradaConferenciaEquivalencia',
        on_delete=models.PROTECT,
        related_name='estoque_barras',
    )
    sequencia_grupo = models.PositiveSmallIntegerField(default=1)
    nfe_entrada_historica = models.ForeignKey(
        'NFeEntradaHistoricaImportada',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='estoque_barras',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='estoque_barras',
    )
    codigo_interno_barra = models.CharField(max_length=64, unique=True, db_index=True)
    tipo_composicao = models.CharField(
        max_length=16,
        choices=TipoComposicao.choices,
        default=TipoComposicao.BARRA_M,
    )
    unidade_base = models.CharField(max_length=8, default='M')
    quantidade_original = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    saldo = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    comprimento_original_m = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    saldo_m = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DISPONIVEL,
    )
    origem = models.CharField(
        max_length=32,
        choices=Origem.choices,
        default=Origem.CONFERENCIA_NFE_ENTRADA,
    )
    metadata = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['item_conferencia_id', 'equivalencia_entrada__ordem', 'sequencia_grupo', 'id']
        indexes = [
            models.Index(fields=['produto', 'status']),
            models.Index(fields=['item_conferencia']),
            models.Index(fields=['empresa', 'status']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['equivalencia_entrada', 'sequencia_grupo'],
                name='uniq_estoque_barra_equiv_seq',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            # Sem empresa informada (legado/teste sem Nexus cadastrada):
            # cai na empresa padrao, criando-a se necessario.
            self.empresa_id = empresa_padrao_pk_ou_criar()
            update_fields = kwargs.get('update_fields')
            if update_fields is not None and 'empresa' not in update_fields:
                kwargs['update_fields'] = [*update_fields, 'empresa']
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.codigo_interno_barra} ({self.saldo} {self.unidade_base})'

    @property
    def tem_consumo(self) -> bool:
        if self.status in (self.Status.PARCIAL, self.Status.CONSUMIDA):
            return True
        return _dec_saldo(self.saldo) < _dec_saldo(self.quantidade_original)


def _dec_saldo(v) -> Decimal:
    return Decimal(str(v)) if v is not None else Decimal('0')


class ItemNFeEntradaConferenciaCorridaSplit(models.Model):
    item_conferencia = models.ForeignKey(
        ItemNFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='corridas_split',
    )
    ordem = models.PositiveSmallIntegerField(default=1)
    corrida = models.CharField(max_length=64, blank=True)
    lote = models.CharField(max_length=64, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    corrida_estoque = models.ForeignKey(
        'corridas.Corrida',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='splits_conferencia',
    )
    estoque_corrida = models.ForeignKey(
        'EstoqueCorrida',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='splits_conferencia',
    )
    quantidade_aplicada = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ['ordem', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['item_conferencia', 'ordem'],
                name='uniq_item_conf_corrida_split_ordem',
            ),
        ]


class ItemNFeSaidaHistoricaImportada(models.Model):
    nf = models.ForeignKey(
        NFeSaidaHistoricaImportada,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    n_item = models.PositiveIntegerField()
    prod_json = models.JSONField(default=dict, blank=True)
    imposto_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['nf_id', 'n_item']

    def __str__(self):
        return f'Item {self.n_item} NF hist. {self.nf_id}'


class EventoNFeSaidaHistoricaPendente(models.Model):
    """Evento de NF-e (XML) recebido antes da nota correspondente existir na base — conciliação posterior."""

    class Direcao(models.TextChoices):
        SAIDA = 'SAIDA', 'Saída'
        ENTRADA = 'ENTRADA', 'Entrada'

    class Status(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente'
        APLICADO = 'APLICADO', 'Aplicado'
        IGNORADO = 'IGNORADO', 'Ignorado'

    chave_nfe = models.CharField(max_length=44, db_index=True)
    tipo_evento = models.CharField(max_length=16, db_index=True)
    descricao_evento = models.CharField(max_length=255, blank=True)
    sequencia_evento = models.PositiveSmallIntegerField(default=0)
    data_evento = models.DateTimeField(null=True, blank=True)
    protocolo_evento = models.CharField(max_length=30, blank=True)
    id_evento = models.CharField(max_length=80, blank=True)
    justificativa = models.TextField(blank=True)
    evento_json = models.JSONField(default=dict, blank=True)
    nome_arquivo = models.CharField(max_length=255, blank=True)
    direcao = models.CharField(max_length=8, choices=Direcao.choices, default=Direcao.SAIDA)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDENTE, db_index=True)
    mensagem = models.TextField(blank=True)
    nf = models.ForeignKey(
        NFeSaidaHistoricaImportada,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='eventos_pendentes_resolvidos',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['chave_nfe', 'tipo_evento', 'protocolo_evento', 'id_evento'],
                name='uniq_evento_hist_pendente_dedup',
            )
        ]

    def __str__(self) -> str:
        return f'Evento pendente {self.tipo_evento} chave {self.chave_nfe[:8]}…'


class EventoNFeSaidaHistoricaImportada(models.Model):
    nf = models.ForeignKey(
        NFeSaidaHistoricaImportada,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    chave_acesso = models.CharField(max_length=44, db_index=True)
    tipo_evento = models.CharField(max_length=16, db_index=True)
    protocolo_evento = models.CharField(max_length=30, blank=True)
    id_evento = models.CharField(max_length=80, blank=True)
    sequencial_evento = models.PositiveSmallIntegerField(default=0)
    data_evento = models.DateTimeField(null=True, blank=True)
    evento_json = models.JSONField(default=dict, blank=True)
    nome_arquivo = models.CharField(max_length=255, blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-importado_em', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['nf', 'tipo_evento', 'protocolo_evento', 'id_evento'],
                name='uniq_nf_hist_evento_dedup',
            )
        ]


class CTeEntrada(models.Model):
    numero = models.CharField(max_length=64, unique=True)
    transportadora = models.ForeignKey(
        'cadastros.Transportadora',
        on_delete=models.PROTECT,
        related_name='ctes',
    )
    tomador = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='ctes_como_tomador',
    )
    valor_frete = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    data = models.DateField()
    nfe_ids = ArrayField(models.IntegerField(), default=list, blank=True)

    class Meta:
        ordering = ['-data', 'numero']
        verbose_name = 'CT-e entrada'


class CTeHistoricoImportado(models.Model):
    """CT-e emitido fora do ERP, importado por XML para base fiscal/logística/gerencial."""

    chave_acesso = models.CharField(max_length=44, unique=True, db_index=True)
    numero = models.CharField(max_length=16)
    serie = models.CharField(max_length=4, blank=True)
    modelo = models.CharField(max_length=4, blank=True)
    dh_emissao = models.DateTimeField()
    tp_amb = models.CharField(max_length=1, blank=True)
    nat_op = models.CharField(max_length=120, blank=True)
    cfop = models.CharField(max_length=8, blank=True)
    versao_layout = models.CharField(max_length=16, blank=True)

    cstat = models.CharField(max_length=8, blank=True)
    xmotivo = models.CharField(max_length=255, blank=True)
    protocolo = models.CharField(max_length=30, blank=True)

    cancelado = models.BooleanField(default=False)
    status_documento = models.CharField(max_length=32, default='autorizado')
    data_cancelamento = models.DateTimeField(null=True, blank=True)
    protocolo_cancelamento = models.CharField(max_length=30, blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)

    valor_total_servico = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_receber = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    componentes_frete_json = models.JSONField(default=list, blank=True)

    icms_base = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    icms_aliquota = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal('0'))
    icms_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))

    modal = models.CharField(max_length=16, blank=True)
    tipo_servico = models.CharField(max_length=16, blank=True)
    municipio_inicio = models.CharField(max_length=120, blank=True)
    uf_inicio = models.CharField(max_length=2, blank=True)
    municipio_fim = models.CharField(max_length=120, blank=True)
    uf_fim = models.CharField(max_length=2, blank=True)

    # Participantes (JSON fiel ao XML)
    emit_json = models.JSONField(default=dict, blank=True)
    rem_json = models.JSONField(default=dict, blank=True)
    dest_json = models.JSONField(default=dict, blank=True)
    exped_json = models.JSONField(default=dict, blank=True)
    receb_json = models.JSONField(default=dict, blank=True)
    tomador_json = models.JSONField(default=dict, blank=True)

    totais_json = models.JSONField(default=dict, blank=True)
    imposto_json = models.JSONField(default=dict, blank=True)
    prot_json = models.JSONField(default=dict, blank=True)
    reforma_e_outros_json = models.JSONField(default=dict, blank=True)

    chaves_nfe_vinculadas = models.JSONField(default=list, blank=True)

    transportadora = models.ForeignKey(
        'cadastros.Transportadora',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_importados',
    )
    empresa_tomadora = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_importados_como_tomadora',
    )
    empresa_destinataria = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_importados_como_destinataria',
    )
    empresa_recebedora = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_importados_como_recebedora',
    )
    fornecedor_remetente = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_importados_como_remetente',
    )
    papel_empresa_no_documento = models.CharField(max_length=32, blank=True)

    importado = models.BooleanField(default=True)
    origem_externa = models.BooleanField(default=True)
    historico = models.BooleanField(default=True)

    nome_arquivo = models.CharField(max_length=255, blank=True)
    xml_conteudo = models.TextField(blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class StatusConferencia(models.TextChoices):
        IMPORTADO = 'IMPORTADO', 'Importado'
        PROCESSADO = 'PROCESSADO', 'Processado'
        PREPARADO = 'PREPARADO', 'Preparado'
        CONFERIDO = 'CONFERIDO', 'Conferido'
        DIVERGENTE = 'DIVERGENTE', 'Divergente'
        IGNORADO = 'IGNORADO', 'Ignorado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    status_conferencia = models.CharField(
        max_length=16,
        choices=StatusConferencia.choices,
        default=StatusConferencia.IMPORTADO,
    )
    conferido_em = models.DateTimeField(null=True, blank=True)
    conferido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_conferidos',
    )
    observacao_conferencia = models.TextField(blank=True)
    divergencia_motivo = models.CharField(max_length=500, blank=True)
    apto_operacional = models.BooleanField(default=False)
    ignorado_operacionalmente = models.BooleanField(default=False)
    checklist_conferencia_json = models.JSONField(default=dict, blank=True)

    rateio_frete_json = models.JSONField(default=dict, blank=True)
    rateado_em = models.DateTimeField(null=True, blank=True)
    rateado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_rateados',
    )

    class SituacaoFinanceiraFrete(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente de definição'
        A_PAGAR = 'A_PAGAR', 'A pagar (gerar CP)'
        PAGO_AVISTA = 'PAGO_AVISTA', 'Pago à vista'
        NAO_GERA_CP = 'NAO_GERA_CP', 'Não gera Contas a Pagar'
        CP_GERADO = 'CP_GERADO', 'CP gerado'

    situacao_financeira_frete = models.CharField(
        max_length=16,
        choices=SituacaoFinanceiraFrete.choices,
        default=SituacaoFinanceiraFrete.PENDENTE,
        db_index=True,
        help_text='Disposição financeira do frete tomado (independente da apuração fiscal).',
    )
    situacao_financeira_em = models.DateTimeField(null=True, blank=True)
    situacao_financeira_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ctes_historicos_situacao_financeira',
    )
    situacao_financeira_obs = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ['-dh_emissao', '-id']
        verbose_name = 'CT-e importado (histórico)'
        verbose_name_plural = 'CT-e importados (histórico)'

    def __str__(self):
        return f'{self.chave_acesso} — {self.numero}/{self.serie}'


class EventoCTeHistoricoImportado(models.Model):
    """
    Estrutura pronta para eventos do CT-e (cancelamento, etc).
    Nesta fase, o XML de evento pode não ser importado, mas a base já fica preparada.
    """

    cte = models.ForeignKey(
        CTeHistoricoImportado,
        on_delete=models.CASCADE,
        related_name='eventos',
    )
    chave_acesso = models.CharField(max_length=44, db_index=True)
    tipo_evento = models.CharField(max_length=16, db_index=True)
    protocolo_evento = models.CharField(max_length=30, blank=True)
    id_evento = models.CharField(max_length=80, blank=True)
    sequencial_evento = models.PositiveSmallIntegerField(default=0)
    data_evento = models.DateTimeField(null=True, blank=True)
    evento_json = models.JSONField(default=dict, blank=True)
    nome_arquivo = models.CharField(max_length=255, blank=True)
    importado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-importado_em', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['cte', 'tipo_evento', 'protocolo_evento', 'id_evento'],
                name='uniq_cte_hist_evento_dedup',
            )
        ]


class NFeSefazStatusConsulta(models.Model):
    """NF-e 3.6 — registro de consulta status_servico SEFAZ (homologação/produção)."""

    class Ambiente(models.TextChoices):
        HOMOLOGACAO = 'homologacao', 'Homologação'
        PRODUCAO = 'producao', 'Produção'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='consultas_status_sefaz',
    )
    uf = models.CharField(max_length=2, default='SP')
    ambiente = models.CharField(max_length=16, choices=Ambiente.choices, default=Ambiente.HOMOLOGACAO)
    modelo = models.CharField(max_length=8, default='nfe')
    sucesso = models.BooleanField(default=False)
    c_stat = models.CharField(max_length=8, blank=True)
    x_motivo = models.TextField(blank=True)
    ver_aplic = models.CharField(max_length=64, blank=True)
    tp_amb = models.CharField(max_length=2, blank=True)
    c_uf = models.CharField(max_length=4, blank=True)
    dh_recbto = models.CharField(max_length=40, blank=True)
    t_med = models.CharField(max_length=16, blank=True)
    versao_retorno = models.CharField(max_length=8, blank=True)
    servico_operacional = models.BooleanField(default=False)
    certificado_valido = models.BooleanField(default=False)
    certificado_cnpj = models.CharField(max_length=20, blank=True)
    certificado_validade_fim = models.DateField(null=True, blank=True)
    xml_resposta = models.TextField(blank=True)
    raw_response = models.TextField(blank=True)
    erro_tecnico = models.TextField(blank=True)
    tipo_erro = models.CharField(max_length=32, blank=True)
    traceback_resumido = models.TextField(blank=True)
    mensagens = models.JSONField(default=list, blank=True)
    consultado_em = models.DateTimeField(auto_now_add=True)
    consultado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='consultas_status_sefaz_nfe',
    )

    class Meta:
        ordering = ['-consultado_em', '-id']
        verbose_name = 'Consulta status SEFAZ NF-e'
        verbose_name_plural = 'Consultas status SEFAZ NF-e'

    def __str__(self):
        return f'{self.empresa_id} {self.uf} {self.ambiente} cStat={self.c_stat or "—"}'


class NFeNumeracaoConfiguracao(models.Model):
    """Numeração fiscal NF-e modelo 55 por empresa e ambiente (homologação/produção separados)."""

    class Ambiente(models.TextChoices):
        HOMOLOGACAO = 'homologacao', 'Homologação'
        PRODUCAO = 'producao', 'Produção'

    class TipoOperacao(models.TextChoices):
        SAIDA = 'saida', 'Saída'
        ENTRADA_PROPRIA = 'entrada_propria', 'Entrada própria'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='numeracoes_nfe',
    )
    modelo_documento = models.CharField(max_length=2, default='55')
    ambiente = models.CharField(max_length=16, choices=Ambiente.choices)
    tipo_operacao = models.CharField(
        max_length=20,
        choices=TipoOperacao.choices,
        default=TipoOperacao.SAIDA,
    )
    serie = models.CharField(max_length=3, default='0')
    proximo_numero = models.PositiveIntegerField(default=1)
    ultimo_numero_reservado = models.PositiveIntegerField(null=True, blank=True)
    ultimo_numero_autorizado = models.PositiveIntegerField(null=True, blank=True)
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['empresa_id', 'ambiente', 'serie']
        verbose_name = 'Configuração numeração NF-e'
        verbose_name_plural = 'Configurações numeração NF-e'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'modelo_documento', 'ambiente', 'tipo_operacao', 'serie'],
                condition=models.Q(ativo=True),
                name='uniq_nfe_numeracao_ativa_empresa_ambiente_tipo_serie',
            ),
        ]

    def __str__(self) -> str:
        return (
            f'{self.empresa_id} mod{self.modelo_documento} {self.ambiente} '
            f'{self.tipo_operacao} série {self.serie} próx={self.proximo_numero}'
        )


class NFeNumeracaoNumeroLiberado(models.Model):
    """Número fiscal liberado após descarte de NF-e nunca transmitida à SEFAZ (reutilização segura)."""

    configuracao = models.ForeignKey(
        NFeNumeracaoConfiguracao,
        on_delete=models.CASCADE,
        related_name='numeros_liberados',
    )
    numero = models.PositiveIntegerField()
    nfe_saida_origem = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='numeracao_liberada_origem',
    )
    liberado_em = models.DateTimeField(auto_now_add=True)
    liberado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='numeros_nfe_liberados',
    )
    motivo = models.TextField(blank=True)
    consumido_em = models.DateTimeField(null=True, blank=True)
    nfe_saida_consumo = models.ForeignKey(
        'fiscal.NFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='numeracao_reutilizada_de',
    )

    class Meta:
        ordering = ['configuracao_id', 'numero']
        verbose_name = 'Número NF-e liberado para reutilização'
        verbose_name_plural = 'Números NF-e liberados para reutilização'
        indexes = [
            models.Index(
                fields=['configuracao', 'consumido_em', 'numero'],
                name='fiscal_nfe__configu_8a1f2d_idx',
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['configuracao', 'numero'],
                condition=models.Q(consumido_em__isnull=True),
                name='uniq_nfe_numero_liberado_disponivel',
            ),
        ]

    def __str__(self) -> str:
        estado = 'disponível' if self.consumido_em is None else 'consumido'
        return f'NF-e nº {self.numero} ({estado}) cfg#{self.configuracao_id}'


class NFeInutilizacaoSefaz(models.Model):
    """Registro de inutilização de faixa numérica transmitida à SEFAZ."""

    configuracao = models.ForeignKey(
        NFeNumeracaoConfiguracao,
        on_delete=models.PROTECT,
        related_name='inutilizacoes_sefaz',
    )
    serie = models.CharField(max_length=3)
    ambiente = models.CharField(max_length=16)
    ano = models.CharField(max_length=2, blank=True)
    numero_inicial = models.PositiveIntegerField()
    numero_final = models.PositiveIntegerField()
    justificativa = models.TextField()
    protocolo = models.CharField(max_length=32, blank=True)
    cstat = models.CharField(max_length=8, blank=True)
    xmotivo = models.TextField(blank=True)
    xml_retorno = models.TextField(blank=True)
    sefaz_ok = models.BooleanField(default=False)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfe_inutilizacoes_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-pk']
        verbose_name = 'Inutilização NF-e SEFAZ'
        verbose_name_plural = 'Inutilizações NF-e SEFAZ'
        indexes = [
            models.Index(fields=['configuracao', 'serie', 'numero_inicial', 'numero_final']),
        ]

    def __str__(self) -> str:
        return (
            f'Inutilização série {self.serie} nº {self.numero_inicial}–{self.numero_final} '
            f'({self.ambiente})'
        )


class AlocacaoAtendimento(models.Model):
    """ERP 4.0.10 — registro de intenção de atendimento por item/quantidade.

    Distinto de AtendimentoEstoque (compromisso NF saída antecipada + vínculo conferência).
    Campos opcionais; não movimenta estoque nem gera financeiro nesta fase.
    """


    pedido_venda_item = models.ForeignKey(
        'comercial.ItemPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    faturamento_item = models.ForeignKey(
        'comercial.ItemFaturamentoPedidoVenda',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.PROTECT,
        related_name='alocacoes_atendimento',
    )
    quantidade_necessaria = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    quantidade_atendida = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    quantidade_pendente = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    tipo_atendimento = models.CharField(
        max_length=40,
        choices=TipoAtendimentoItem.choices,
        default=TipoAtendimentoItem.NAO_DEFINIDO,
    )
    status_entrada_fiscal = models.CharField(
        max_length=20,
        choices=StatusEntradaFiscal.choices,
        default=StatusEntradaFiscal.NAO_APLICAVEL,
    )
    origem_fisica = models.CharField(
        max_length=20,
        choices=OrigemFisica.choices,
        default=OrigemFisica.NAO_DEFINIDA,
    )
    destino_fisico = models.CharField(
        max_length=20,
        choices=DestinoFisico.choices,
        default=DestinoFisico.NAO_DEFINIDO,
    )
    pedido_compra_item = models.ForeignKey(
        'comercial.ItemPedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    nf_entrada_item = models.ForeignKey(
        'fiscal.ItemNFeEntrada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    nf_entrada_historica_item = models.ForeignKey(
        'fiscal.ItemNFeEntradaHistoricaImportada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    cte_historico_importado = models.ForeignKey(
        'fiscal.CTeHistoricoImportado',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    item_nf_saida = models.ForeignKey(
        'fiscal.ItemNFeSaida',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes_atendimento',
    )
    observacao_operacional = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Alocação de atendimento'
        verbose_name_plural = 'Alocações de atendimento'
        indexes = [
            models.Index(fields=['produto', 'tipo_atendimento']),
            models.Index(fields=['status_entrada_fiscal']),
            models.Index(fields=['pedido_venda_item']),
        ]

    def __str__(self) -> str:
        return f'Alocação #{self.pk} produto={self.produto_id} tipo={self.tipo_atendimento}'


class AlocacaoAtendimentoEvento(models.Model):
    """Trilha append-only das ações sobre AlocacaoAtendimento (S4C-B1).

    Sobrevive à exclusão física da alocação via snapshots de IDs.
    """

    class Evento(models.TextChoices):
        CRIADA = 'CRIADA', 'Criada'
        ATUALIZADA = 'ATUALIZADA', 'Atualizada'
        CONCILIADA = 'CONCILIADA', 'Conciliada (entrada × venda)'
        QUANTIDADE_AJUSTADA = 'QUANTIDADE_AJUSTADA', 'Quantidade ajustada'
        DESVINCULADA = 'DESVINCULADA', 'Desvinculada'
        EXCLUIDA = 'EXCLUIDA', 'Excluída'

    evento = models.CharField(max_length=32, choices=Evento.choices, db_index=True)
    alocacao = models.ForeignKey(
        AlocacaoAtendimento,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos',
    )
    alocacao_id_snapshot = models.PositiveBigIntegerField(db_index=True)
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_alocacao_atendimento',
    )
    ator_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    ator_rotulo_snapshot = models.CharField(max_length=64)
    nf_entrada_historica_item_id_snapshot = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        db_index=True,
    )
    pedido_venda_item_id_snapshot = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        db_index=True,
    )
    antes = models.JSONField(default=dict, blank=True)
    depois = models.JSONField(default=dict, blank=True)
    motivo = models.CharField(max_length=255, blank=True, default='')
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        default_permissions = ('view',)
        verbose_name = 'Evento de alocação de atendimento'
        verbose_name_plural = 'Eventos de alocação de atendimento'
        indexes = [
            models.Index(
                fields=['alocacao_id_snapshot', 'criado_em'],
                name='fisc_aloc_evt_aloc_cri_idx',
            ),
            models.Index(
                fields=['nf_entrada_historica_item_id_snapshot', 'criado_em'],
                name='fisc_aloc_evt_hist_cri_idx',
            ),
            models.Index(
                fields=['pedido_venda_item_id_snapshot', 'criado_em'],
                name='fisc_aloc_evt_pvi_cri_idx',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.evento} aloc={self.alocacao_id_snapshot}@{self.criado_em}'

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Eventos de alocação de atendimento são imutáveis.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Eventos de alocação de atendimento são imutáveis.')

    # Append-only na camada de aplicação: save/delete de instância bloqueados.
    # QuerySet.update/delete do ORM continuam tecnicamente possíveis (necessário para
    # SET_NULL legítimo ao remover AlocacaoAtendimento ou User). Não há Manager
    # bloqueador no projeto que preserve esse SET_NULL — proteção via API read-only,
    # default_permissions=('view',), ausência de Admin e único writer
    # ``registrar_evento_alocacao``.


class NFeEntradaAgrupamentoConferencia(models.Model):
    """Agrupamento conferencial NF-e entrada ↔ produto interno — ERP 4.0.13.7."""

    class TipoAgrupamento(models.TextChoices):
        EQUIVALENCIA_SIMPLES = 'equivalencia_simples', 'Equivalência simples'
        EQUIVALENCIA_COMPOSTA = 'equivalencia_composta', 'Equivalência composta'
        MONTAGEM_PLANEJADA = 'montagem_planejada', 'Montagem planejada'
        DIVERGENTE = 'divergente', 'Divergente'

    class Status(models.TextChoices):
        SUGERIDO = 'sugerido', 'Sugerido'
        CONFIRMADO = 'confirmado', 'Confirmado'
        REJEITADO = 'rejeitado', 'Rejeitado'
        DIVERGENTE = 'divergente', 'Divergente'

    conferencia = models.ForeignKey(
        NFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='agrupamentos',
    )
    pedido_compra = models.ForeignKey(
        'comercial.PedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agrupamentos_nfe_entrada',
    )
    item_pedido_compra = models.ForeignKey(
        'comercial.ItemPedidoCompra',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agrupamentos_nfe_entrada',
    )
    produto_interno_resultante = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.PROTECT,
        related_name='agrupamentos_nfe_entrada',
    )
    tipo_agrupamento = models.CharField(max_length=32, choices=TipoAgrupamento.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUGERIDO)
    confianca = models.PositiveSmallIntegerField(default=0)
    quantidade_equivalente = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    valor_total_agrupado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    valor_pedido_referencia = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    diferenca_valor = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    diferenca_quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    motivo_confirmacao = models.TextField(blank=True)
    regra_equivalencia_composta = models.ForeignKey(
        'produtos.FornecedorComposicaoEquivalencia',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agrupamentos_conferencia',
    )
    regra_equivalencia_simples = models.ForeignKey(
        'produtos.FornecedorProdutoEquivalencia',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agrupamentos_conferencia',
    )
    usuario_confirmacao = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agrupamentos_nfe_entrada_confirmados',
    )
    data_confirmacao = models.DateTimeField(null=True, blank=True)
    salvar_regra_fornecedor = models.BooleanField(default=False)
    snapshot_rastreabilidade = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['conferencia_id', '-confianca', 'id']

    def __str__(self) -> str:
        return f'Agrupamento {self.pk} → produto {self.produto_interno_resultante_id}'


class NFeEntradaAgrupamentoItem(models.Model):
    agrupamento = models.ForeignKey(
        NFeEntradaAgrupamentoConferencia,
        on_delete=models.CASCADE,
        related_name='itens',
    )
    item_nfe_conferencia = models.ForeignKey(
        ItemNFeEntradaConferencia,
        on_delete=models.CASCADE,
        related_name='agrupamentos',
    )
    quantidade_usada = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    valor_usado = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['agrupamento_id', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['item_nfe_conferencia'],
                name='uq_nfe_entrada_agrup_item_conf_unico',
            ),
        ]

    def __str__(self) -> str:
        return f'Agrup. {self.agrupamento_id} item conf {self.item_nfe_conferencia_id}'


class NFeDestinadaManifestacao(models.Model):
    """Monitor de NF-e destinada ao CNPJ da empresa — distribuição DF-e / manifestação."""

    class StatusManifestacao(models.TextChoices):
        PENDENTE = 'PENDENTE', 'Pendente manifestação'
        CIENTE = 'CIENTE', 'Ciência registrada'
        CONFIRMADA = 'CONFIRMADA', 'Confirmação da operação'
        DESCONHECIDA = 'DESCONHECIDA', 'Desconhecimento'
        NAO_REALIZADA = 'NAO_REALIZADA', 'Operação não realizada'
        ERRO = 'ERRO', 'Erro SEFAZ'

    class StatusXml(models.TextChoices):
        RESUMO = 'RESUMO', 'Resumo recebido'
        DISPONIVEL = 'DISPONIVEL', 'XML disponível'
        BAIXADO = 'BAIXADO', 'XML baixado'
        PENDENTE = 'PENDENTE', 'Pendente XML'
        ERRO = 'ERRO', 'Erro'

    class Ambiente(models.TextChoices):
        PRODUCAO = '1', 'Produção'
        HOMOLOGACAO = '2', 'Homologação'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='nfe_destinadas_manifestacao',
    )
    chave_acesso = models.CharField(max_length=44, db_index=True)
    nsu = models.CharField(max_length=20, blank=True, db_index=True)
    cnpj_destinatario = models.CharField(max_length=14, db_index=True)
    cnpj_emitente = models.CharField(max_length=14, blank=True, db_index=True)
    razao_social_emitente = models.CharField(max_length=255, blank=True)
    ie_emitente = models.CharField(max_length=20, blank=True)
    dh_emissao = models.DateTimeField(null=True, blank=True)
    valor_nf = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    status_manifestacao = models.CharField(
        max_length=24,
        choices=StatusManifestacao.choices,
        default=StatusManifestacao.PENDENTE,
        db_index=True,
    )
    status_xml = models.CharField(
        max_length=16,
        choices=StatusXml.choices,
        default=StatusXml.RESUMO,
        db_index=True,
    )
    ambiente = models.CharField(
        max_length=1,
        choices=Ambiente.choices,
        default=Ambiente.PRODUCAO,
        db_index=True,
    )
    classificacao_dfe = models.CharField(max_length=32, default='BASE_DFE_IMPORTADA', blank=True)
    ultimo_cstat = models.CharField(max_length=8, blank=True)
    ultimo_xmotivo = models.CharField(max_length=255, blank=True)
    resumo_json = models.JSONField(default=dict, blank=True)
    nf_entrada_historica = models.ForeignKey(
        'NFeEntradaHistoricaImportada',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nfe_destinadas_manifestacao',
    )
    manifestado_em = models.DateTimeField(null=True, blank=True)
    xml_baixado_em = models.DateTimeField(null=True, blank=True)
    consultado_em = models.DateTimeField(auto_now=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-dh_emissao', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'chave_acesso'],
                name='uq_nfe_destinada_manifestacao_empresa_chave',
            ),
        ]
        indexes = [
            models.Index(fields=['empresa', 'status_manifestacao']),
            models.Index(fields=['empresa', 'status_xml']),
            models.Index(fields=['empresa', '-dh_emissao']),
        ]
        verbose_name = 'NF-e destinada (manifestação)'
        verbose_name_plural = 'NF-e destinadas (manifestação)'

    def __str__(self) -> str:
        return f'{self.chave_acesso} — {self.razao_social_emitente or self.cnpj_emitente}'


class NFeDestinadaManifestacaoEvento(models.Model):
    """Trilha auditável de consulta, manifestação e download XML."""

    class TipoAcao(models.TextChoices):
        CONSULTA = 'CONSULTA', 'Consulta DF-e'
        MANIFESTACAO = 'MANIFESTACAO', 'Manifestação do destinatário'
        BAIXA_XML = 'BAIXA_XML', 'Download XML'

    documento = models.ForeignKey(
        NFeDestinadaManifestacao,
        on_delete=models.CASCADE,
        related_name='eventos',
        null=True,
        blank=True,
    )
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='eventos_manifestacao_destinatario',
        null=True,
        blank=True,
    )
    tipo_acao = models.CharField(max_length=16, choices=TipoAcao.choices)
    codigo_evento = models.CharField(max_length=16, blank=True)
    descricao = models.TextField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_manifestacao_destinatario',
    )
    ambiente = models.CharField(max_length=1, blank=True)
    resultado_resumido = models.CharField(max_length=255, blank=True)
    cstat = models.CharField(max_length=8, blank=True)
    xmotivo = models.CharField(max_length=255, blank=True)
    dados_json = models.JSONField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        indexes = [
            models.Index(fields=['documento', '-criado_em']),
        ]
        verbose_name = 'Evento manifestação destinatário'
        verbose_name_plural = 'Eventos manifestação destinatário'

    def __str__(self) -> str:
        return f'{self.tipo_acao} doc={self.documento_id} {self.criado_em:%Y-%m-%d %H:%M}'



class ContingenciaSefaz(models.Model):
    """Registro de contingência SEFAZ por empresa (NF-e).

    Ativa o modo de emissão alternativo quando a SEFAZ estadual e as virtuais
    (SVC-AN/SVC-RS) ficam indisponíveis. O modo é definido por tp_emis conforme
    o Manual de Operações (MOC): 4 (EPEC), 6 (SVC-AN) ou 7 (SVC-RS).
    """

    class TpEmisContingencia(models.TextChoices):
        NORMAL = '1', 'Normal'
        EPEC = '4', 'EPEC'
        SVC_AN = '6', 'SVC-AN'
        SVC_RS = '7', 'SVC-RS'

    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.CASCADE,
        related_name='contingencias_sefaz',
    )
    tp_emis = models.CharField(max_length=1, choices=TpEmisContingencia.choices)
    motivo = models.TextField(blank=True, max_length=500)
    inicio = models.DateTimeField()
    encerrada_em = models.DateTimeField(null=True, blank=True)
    ativa = models.BooleanField(default=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='contingencias_sefaz_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-inicio']
        verbose_name = 'Contingência SEFAZ'
        verbose_name_plural = 'Contingências SEFAZ'

    def __str__(self) -> str:
        estado = 'ativa' if self.ativa else 'encerrada'
        return f'Contingência {self.get_tp_emis_display()} {self.empresa} ({estado})'


class ConfiguracaoGuiaDifalUf(models.Model):
    """Configuração de recolhimento DIFAL/FCP por UF de destino.

    Espelha ``guia_difal_config_uf.CONFIG_PADRAO_POR_UF`` (populada na
    migration 0088) para permitir ajuste manual sem deploy. Campos de
    receita em branco = código ainda não confirmado para o canal da UF
    (ex.: DARE-SP) — a geração assistida avisa em vez de inventar.
    """

    class Canal(models.TextChoices):
        GNRE = 'GNRE', 'GNRE On-Line (Portal GNRE)'
        DAR_UF = 'DAR_UF', 'DAR próprio da UF'
        DARE_SP = 'DARE_SP', 'DARE-SP'
        DUA_ES = 'DUA_ES', 'DUA Eletrônico (ES)'

    uf = models.CharField(max_length=2, unique=True)
    canal = models.CharField(max_length=12, choices=Canal.choices)
    portal_nome = models.CharField(max_length=160, blank=True)
    portal_url = models.URLField(max_length=300, blank=True)
    receita_difal_operacao = models.CharField(max_length=20, blank=True)
    receita_difal_apuracao = models.CharField(max_length=20, blank=True)
    receita_fcp_operacao = models.CharField(max_length=20, blank=True)
    receita_fcp_apuracao = models.CharField(max_length=20, blank=True)
    # None = a confirmar se a UF exige FCP em guia separada
    # (Convênio ICMS 236/2021, cláusula quinta, § 2º — critério da UF).
    fcp_guia_separada = models.BooleanField(null=True, blank=True)
    receitas_confirmadas = models.BooleanField(default=False)
    observacoes = models.TextField(blank=True)
    fonte = models.CharField(max_length=255, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['uf']
        verbose_name = 'Configuração de guia DIFAL/FCP por UF'
        verbose_name_plural = 'Configurações de guias DIFAL/FCP por UF'

    def __str__(self) -> str:
        return f'{self.uf} — {self.get_canal_display()}'


class GuiaDifalFcp(models.Model):
    """Guia de recolhimento DIFAL ou FCP vinculada a uma NF-e de saída.

    Geração assistida: o ERP prepara todos os dados, o operador emite a
    guia no portal da UF (GNRE/DAR/DARE/DUA) e registra aqui número,
    linha digitável e o PDF; o pagamento é baixado com o comprovante.
    Status GERADA = registro/título criados no ERP (não significa guia
    emitida no portal — isso é ``emitida_no_portal_em``).
    """

    class Tipo(models.TextChoices):
        DIFAL = 'DIFAL', 'DIFAL (ICMS UF destino)'
        FCP = 'FCP', 'FCP/FECOEP (fundo de combate à pobreza)'

    class Regime(models.TextChoices):
        OPERACAO = 'OPERACAO', 'Por operação (nota a nota)'
        APURACAO = 'APURACAO', 'Por apuração (inscrição na UF destino)'

    class Status(models.TextChoices):
        GERADA = 'GERADA', 'Gerada (aguardando emissão/pagamento)'
        PAGA = 'PAGA', 'Paga'
        CANCELADA = 'CANCELADA', 'Cancelada'

    nfe_saida = models.ForeignKey(
        NFeSaida,
        on_delete=models.PROTECT,
        related_name='guias_difal_fcp',
    )
    tipo = models.CharField(max_length=8, choices=Tipo.choices, db_index=True)
    uf_destino = models.CharField(max_length=2, db_index=True)
    canal = models.CharField(
        max_length=12,
        choices=ConfiguracaoGuiaDifalUf.Canal.choices,
    )
    portal_nome = models.CharField(max_length=160, blank=True)
    portal_url = models.URLField(max_length=300, blank=True)
    regime = models.CharField(
        max_length=10,
        choices=Regime.choices,
        default=Regime.OPERACAO,
    )
    receita_codigo = models.CharField(max_length=20, blank=True)
    receita_confirmada = models.BooleanField(default=False)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    vencimento = models.DateField(db_index=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.GERADA,
        db_index=True,
    )
    # Dados devolvidos pelo portal da UF (preenchidos pelo operador).
    numero_guia = models.CharField(max_length=80, blank=True)
    linha_digitavel = models.CharField(max_length=120, blank=True)
    codigo_barras = models.CharField(max_length=120, blank=True)
    emitida_no_portal_em = models.DateTimeField(null=True, blank=True)
    pdf_guia = models.FileField(
        upload_to='guias-difal-fcp/guias/%Y/%m/', null=True, blank=True,
    )
    comprovante_pagamento = models.FileField(
        upload_to='guias-difal-fcp/comprovantes/%Y/%m/', null=True, blank=True,
    )
    paga_em = models.DateField(null=True, blank=True)
    valor_pago = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
    )
    titulo_pagar = models.ForeignKey(
        'financeiro.TituloFinanceiro',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='guias_difal_fcp',
    )
    # Snapshot dos dados assistidos (emitente, destinatário, chave,
    # origem dos valores) no momento da geração — trilha de auditoria.
    snapshot_dados = models.JSONField(default=dict, blank=True)
    observacoes = models.TextField(blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    cancelada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='guias_difal_fcp_canceladas',
    )
    motivo_cancelamento = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='guias_difal_fcp_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-vencimento', '-id']
        verbose_name = 'Guia DIFAL/FCP'
        verbose_name_plural = 'Guias DIFAL/FCP'
        constraints = [
            # Idempotência: uma guia ativa por nota + tipo. Cancelada
            # libera nova geração (ex.: guia emitida errada no portal).
            models.UniqueConstraint(
                fields=['nfe_saida', 'tipo'],
                condition=~models.Q(status='CANCELADA'),
                name='guia_difal_fcp_nota_tipo_ativa_uniq',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'vencimento']),
            models.Index(fields=['uf_destino', 'status']),
        ]

    def __str__(self) -> str:
        return (
            f'Guia {self.tipo} NF-e saída #{self.nfe_saida_id} '
            f'{self.uf_destino} R$ {self.valor} [{self.status}]'
        )


# ---------------------------------------------------------------------------
# Estoque avancado (Onda 2, Modulo 7)
#
# Camada sobre o estoque fisico existente (EstoqueCorrida produto+corrida,
# EstoqueBarra por peca, AtendimentoEstoque como compromisso de NF-e e
# kardex derivado). Nada aqui duplica saldo: deposito/localizacao sao a
# atribuicao fisica do saldo, parametro e a politica de reposicao por
# empresa+produto, reserva e o compromisso pre-NF-e para pedido de venda,
# inventario rotativo e a contagem com divergencia e movimentacao manual
# e a trilha rastreavel de ajustes (tambem entra no kardex).
# ---------------------------------------------------------------------------


class DepositoEstoque(models.Model):
    """Deposito fisico de uma empresa (ex.: matriz, galpao, terceiros)."""

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT, related_name='depositos_estoque',
    )
    codigo = models.CharField(max_length=32)
    nome = models.CharField(max_length=160)
    endereco = models.CharField(max_length=255, blank=True)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['empresa_id', 'codigo']
        verbose_name = 'Depósito de estoque'
        verbose_name_plural = 'Depósitos de estoque'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'codigo'], name='uniq_deposito_empresa_codigo',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.codigo} — {self.nome}'


class LocalizacaoEstoque(models.Model):
    """Endereco interno do deposito (rua/prateleira/nivel/caixa)."""

    deposito = models.ForeignKey(
        DepositoEstoque, on_delete=models.CASCADE, related_name='localizacoes',
    )
    codigo = models.CharField(max_length=64)
    descricao = models.CharField(max_length=255, blank=True)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['deposito_id', 'codigo']
        verbose_name = 'Localização de estoque'
        verbose_name_plural = 'Localizações de estoque'
        constraints = [
            models.UniqueConstraint(
                fields=['deposito', 'codigo'], name='uniq_localizacao_deposito_codigo',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.deposito.codigo}/{self.codigo}'


class ParametroEstoqueProduto(models.Model):
    """Politica de reposicao por empresa+produto.

    ``estoque_minimo`` nulo herda ``Produto.estoque_minimo`` (legado).
    Ponto de pedido nulo/zero = usa o minimo efetivo como gatilho.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='parametros_estoque_produtos',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.CASCADE,
        related_name='parametros_estoque',
    )
    deposito_padrao = models.ForeignKey(
        DepositoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='parametros_produtos',
    )
    localizacao_padrao = models.ForeignKey(
        LocalizacaoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='parametros_produtos',
    )
    estoque_minimo = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    estoque_maximo = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    ponto_pedido = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    lead_time_dias = models.PositiveSmallIntegerField(default=0)
    lote_compra = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['empresa_id', 'produto__codigo_completo']
        verbose_name = 'Parâmetro de estoque do produto'
        verbose_name_plural = 'Parâmetros de estoque dos produtos'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'produto'], name='uniq_parametro_estoque_empresa_produto',
            ),
            models.CheckConstraint(
                condition=models.Q(estoque_maximo__isnull=True)
                | models.Q(estoque_minimo__isnull=True)
                | models.Q(estoque_maximo__gte=models.F('estoque_minimo')),
                name='ck_parametro_estoque_max_gte_min',
            ),
        ]

    def __str__(self) -> str:
        return f'Parâmetro estoque produto #{self.produto_id} empresa #{self.empresa_id}'


class StatusReservaEstoque(models.TextChoices):
    ATIVA = 'ATIVA', 'Ativa'
    CONSUMIDA = 'CONSUMIDA', 'Consumida'
    CANCELADA = 'CANCELADA', 'Cancelada'
    EXPIRADA = 'EXPIRADA', 'Expirada'


class ReservaEstoque(models.Model):
    """Reserva de saldo para pedido de venda (compromisso pre-NF-e).

    Nao baixa o saldo fisico: reduz o disponivel. O compromisso de NF-e
    continua sendo o AtendimentoEstoque; os dois entram no disponivel.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT, related_name='reservas_estoque',
    )
    corrida = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    deposito = models.ForeignKey(
        DepositoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    item_pedido_venda = models.ForeignKey(
        'comercial.ItemPedidoVenda', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque',
    )
    # Ordem de Montagem (Onda 2, Modulo 9): reserva de componente.
    ordem_montagem = models.ForeignKey(
        'fiscal.OrdemMontagem', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_componentes',
    )
    quantidade = models.DecimalField(max_digits=14, decimal_places=3)
    status = models.CharField(
        max_length=16, choices=StatusReservaEstoque.choices,
        default=StatusReservaEstoque.ATIVA, db_index=True,
    )
    validade = models.DateField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reservas_estoque_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    encerrado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Reserva de estoque'
        verbose_name_plural = 'Reservas de estoque'
        indexes = [
            models.Index(fields=['produto', 'status']),
            models.Index(fields=['pedido_venda', 'status']),
            models.Index(fields=['status', 'validade']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade__gt=0),
                name='ck_reserva_estoque_qtd_pos',
            ),
        ]

    def __str__(self) -> str:
        return f'Reserva #{self.pk} produto #{self.produto_id} {self.quantidade} [{self.status}]'


class StatusInventarioEstoque(models.TextChoices):
    ABERTO = 'ABERTO', 'Aberto'
    EM_CONTAGEM = 'EM_CONTAGEM', 'Em contagem'
    CONCLUIDO = 'CONCLUIDO', 'Concluído'
    CANCELADO = 'CANCELADO', 'Cancelado'


class InventarioEstoque(models.Model):
    """Inventario rotativo: contagem parcial/total com divergencias.

    Concluir nao altera saldo. O ajuste fisico e uma acao explicita
    (``aplicar-ajustes``) que gera MovimentacaoEstoqueManual rastreavel.
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='inventarios_estoque',
    )
    deposito = models.ForeignKey(
        DepositoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='inventarios_estoque',
    )
    titulo = models.CharField(max_length=200)
    status = models.CharField(
        max_length=16, choices=StatusInventarioEstoque.choices,
        default=StatusInventarioEstoque.ABERTO, db_index=True,
    )
    data_contagem = models.DateField(null=True, blank=True)
    responsavel = models.CharField(max_length=160, blank=True)
    observacao = models.TextField(blank=True)
    ajustes_aplicados_em = models.DateTimeField(null=True, blank=True)
    ajustes_aplicados_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='inventarios_estoque_ajustes_aplicados',
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='inventarios_estoque_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    concluido_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Inventário de estoque'
        verbose_name_plural = 'Inventários de estoque'
        indexes = [models.Index(fields=['status', '-criado_em'])]

    def __str__(self) -> str:
        return f'Inventário #{self.pk} {self.titulo} [{self.status}]'


class ItemInventarioEstoque(models.Model):
    inventario = models.ForeignKey(
        InventarioEstoque, on_delete=models.CASCADE, related_name='itens',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='itens_inventario_estoque',
    )
    corrida = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_inventario_estoque',
    )
    localizacao = models.ForeignKey(
        LocalizacaoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_inventario_estoque',
    )
    saldo_sistema = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    quantidade_contada = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    observacao = models.CharField(max_length=255, blank=True)
    contado_em = models.DateTimeField(null=True, blank=True)
    contado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_inventario_estoque_contados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['produto__codigo_completo', 'corrida__numero', 'id']
        verbose_name = 'Item de inventário de estoque'
        verbose_name_plural = 'Itens de inventário de estoque'
        constraints = [
            models.UniqueConstraint(
                fields=['inventario', 'produto', 'corrida'],
                condition=models.Q(corrida__isnull=False),
                name='uniq_item_inventario_produto_corrida',
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade_contada__isnull=True)
                | models.Q(quantidade_contada__gte=0),
                name='ck_item_inventario_contada_nao_neg',
            ),
        ]

    @property
    def divergencia(self):
        if self.quantidade_contada is None:
            return None
        return self.quantidade_contada - self.saldo_sistema

    def __str__(self) -> str:
        return f'Item inventário #{self.pk} produto #{self.produto_id}'


class TipoMovimentacaoEstoqueManual(models.TextChoices):
    AJUSTE_INVENTARIO = 'AJUSTE_INVENTARIO', 'Ajuste de inventário'
    ENTRADA_MANUAL = 'ENTRADA_MANUAL', 'Entrada manual'
    SAIDA_MANUAL = 'SAIDA_MANUAL', 'Saída manual'
    TRANSFERENCIA = 'TRANSFERENCIA', 'Transferência de depósito/localização'
    # Ordem de Montagem (Onda 2, Modulo 9): baixa de componente e
    # entrada do produto montado, sempre com ordem_montagem vinculada.
    BAIXA_MONTAGEM = 'BAIXA_MONTAGEM', 'Baixa de componente (montagem)'
    ENTRADA_MONTAGEM = 'ENTRADA_MONTAGEM', 'Entrada de produto montado'
    # RNC/RMA (Onda 2, Modulo 10): quarentena da devolucao/troca.
    ENTRADA_QUARENTENA_RMA = 'ENTRADA_QUARENTENA_RMA', 'Entrada em quarentena (RMA)'
    SAIDA_QUARENTENA_RMA = 'SAIDA_QUARENTENA_RMA', 'Saída da quarentena (RMA)'
    LIBERACAO_QUARENTENA_RMA = 'LIBERACAO_QUARENTENA_RMA', 'Liberação da quarentena (RMA)'
    # Ordem de corte (benchmark leva 2): saída da barra/chapa original.
    BAIXA_CORTE = 'BAIXA_CORTE', 'Baixa por ordem de corte'


class MovimentacaoEstoqueManual(models.Model):
    """Trilha rastreavel de ajuste/movimentacao manual de saldo.

    Entra no kardex como natureza AJUSTE (quantidade assinada). A
    transferencia nao muda o saldo do produto: muda a atribuicao
    deposito/localizacao do EstoqueCorrida (quantidade assinada zero).
    """

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque_manuais',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='movimentacoes_estoque_manuais',
    )
    corrida = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque_manuais',
    )
    deposito = models.ForeignKey(
        DepositoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque_manuais',
    )
    localizacao = models.ForeignKey(
        LocalizacaoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque_manuais',
    )
    inventario = models.ForeignKey(
        InventarioEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_ajuste',
    )
    ordem_montagem = models.ForeignKey(
        'fiscal.OrdemMontagem', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque',
    )
    tipo = models.CharField(max_length=24, choices=TipoMovimentacaoEstoqueManual.choices)
    quantidade_assinada = models.DecimalField(max_digits=14, decimal_places=3)
    saldo_antes = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    saldo_depois = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    motivo = models.CharField(max_length=255, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='movimentacoes_estoque_manuais_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Movimentação manual de estoque'
        verbose_name_plural = 'Movimentações manuais de estoque'
        indexes = [
            models.Index(fields=['produto', '-criado_em']),
            models.Index(fields=['tipo', '-criado_em']),
        ]

    def __str__(self) -> str:
        return f'Mov. manual #{self.pk} {self.tipo} produto #{self.produto_id} {self.quantidade_assinada}'


# ---------------------------------------------------------------------------
# Ordem de Montagem (Onda 2, Modulo 9)
#
# Camada de EXECUCAO sobre a composicao/BOM que ja existia
# (produtos.ProdutoComposicao + itens + ProcessoMontagem, cadastro
# informativo "nao executa estoque"). A ordem snapshotta os componentes,
# reserva pelo ReservaEstoque (M7), baixa o saldo fisico por corrida
# (FIFO) e da entrada no produto montado numa corrida propria da ordem,
# tudo com trilha em MovimentacaoEstoqueManual (kardex).
# ---------------------------------------------------------------------------


class StatusOrdemMontagem(models.TextChoices):
    ABERTA = 'ABERTA', 'Aberta'
    EM_MONTAGEM = 'EM_MONTAGEM', 'Em montagem'
    CONCLUIDA = 'CONCLUIDA', 'Concluída'
    CANCELADA = 'CANCELADA', 'Cancelada'


class OrigemOrdemMontagem(models.TextChoices):
    PEDIDO_VENDA = 'PEDIDO_VENDA', 'Pedido de venda'
    AVULSA = 'AVULSA', 'Avulsa (estoque)'


class OrdemMontagem(models.Model):
    """Ordem para montar conjunto/kit (valvula + conexoes + flanges...).

    Nasce de um item de pedido de venda ou avulsa para estoque. Os
    componentes vem da composicao (BOM) do produto final — snapshot em
    ``ItemOrdemMontagem`` — ou de lista manual informada na criacao.
    """

    numero = models.CharField(max_length=32, unique=True, db_index=True)
    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem',
    )
    produto_final = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='ordens_montagem',
    )
    composicao = models.ForeignKey(
        'produtos.ProdutoComposicao', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordens_montagem',
    )
    origem = models.CharField(
        max_length=16, choices=OrigemOrdemMontagem.choices,
        default=OrigemOrdemMontagem.AVULSA,
    )
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordens_montagem',
    )
    item_pedido_venda = models.ForeignKey(
        'comercial.ItemPedidoVenda', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordens_montagem',
    )
    cliente = models.ForeignKey(
        'cadastros.Cliente', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem',
    )
    deposito = models.ForeignKey(
        DepositoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem',
    )
    localizacao = models.ForeignKey(
        LocalizacaoEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem',
    )
    quantidade_planejada = models.DecimalField(max_digits=14, decimal_places=3)
    quantidade_produzida = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    status = models.CharField(
        max_length=16, choices=StatusOrdemMontagem.choices,
        default=StatusOrdemMontagem.ABERTA, db_index=True,
    )
    responsavel = models.CharField(max_length=160, blank=True)
    data_prevista = models.DateField(null=True, blank=True)
    iniciada_em = models.DateTimeField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    cancelada_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)
    # Custos acumulados das conclusoes (parciais somam).
    custo_componentes = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    custo_mao_obra = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    custo_outros = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    custo_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    custo_unitario_montado = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal('0'),
    )
    # Corrida gerada para o produto montado (rastreabilidade da entrada).
    corrida_produto_montado = models.ForeignKey(
        'corridas.Corrida', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem_produto_montado',
    )
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ordens_montagem_criadas',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'Ordem de montagem'
        verbose_name_plural = 'Ordens de montagem'
        indexes = [
            models.Index(fields=['status', '-criado_em']),
            models.Index(fields=['empresa', 'status']),
            models.Index(fields=['produto_final', 'status']),
            models.Index(fields=['pedido_venda', 'status']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantidade_planejada__gt=0),
                name='ck_ordem_montagem_qtd_planejada_pos',
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade_produzida__gte=0),
                name='ck_ordem_montagem_qtd_produzida_nao_neg',
            ),
        ]

    @property
    def quantidade_restante(self):
        restante = self.quantidade_planejada - self.quantidade_produzida
        return restante if restante > 0 else Decimal('0')

    @property
    def percentual_produzido(self):
        if not self.quantidade_planejada:
            return Decimal('0')
        return (self.quantidade_produzida / self.quantidade_planejada) * Decimal('100')

    def __str__(self) -> str:
        return f'{self.numero} produto #{self.produto_final_id} [{self.status}]'


class ItemOrdemMontagem(models.Model):
    """Componente da ordem (snapshot da BOM na criacao).

    ``quantidade_necessaria`` ja inclui a perda percentual da BOM.
    ``quantidade_baixada`` acumula as baixas das conclusoes parciais.
    """

    ordem = models.ForeignKey(
        OrdemMontagem, on_delete=models.CASCADE, related_name='componentes',
    )
    componente_produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='itens_ordem_montagem',
    )
    composicao_item = models.ForeignKey(
        'produtos.ProdutoComposicaoItem', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='itens_ordem_montagem',
    )
    quantidade_por_unidade = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal('1'),
    )
    perda_percentual = models.DecimalField(
        max_digits=7, decimal_places=4, null=True, blank=True,
    )
    quantidade_necessaria = models.DecimalField(max_digits=14, decimal_places=3)
    quantidade_reservada = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_baixada = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    custo_unitario_snapshot = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal('0'),
    )
    obrigatorio = models.BooleanField(default=True)
    reserva = models.ForeignKey(
        ReservaEstoque, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='itens_ordem_montagem',
    )
    observacao = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ordem_id', 'id']
        verbose_name = 'Componente da ordem de montagem'
        verbose_name_plural = 'Componentes da ordem de montagem'
        constraints = [
            models.UniqueConstraint(
                fields=['ordem', 'componente_produto'],
                name='uniq_item_ordem_montagem_componente',
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade_necessaria__gt=0),
                name='ck_item_ordem_montagem_qtd_necessaria_pos',
            ),
        ]

    @property
    def quantidade_faltante_baixar(self):
        faltante = self.quantidade_necessaria - self.quantidade_baixada
        return faltante if faltante > 0 else Decimal('0')

    @property
    def custo_estimado(self):
        return self.quantidade_necessaria * self.custo_unitario_snapshot

    @property
    def custo_baixado(self):
        return self.quantidade_baixada * self.custo_unitario_snapshot

    def __str__(self) -> str:
        return f'OM #{self.ordem_id} componente #{self.componente_produto_id}'


class TipoApontamentoMontagem(models.TextChoices):
    INICIO = 'INICIO', 'Início da montagem'
    REGISTRO = 'REGISTRO', 'Registro / andamento'
    CONCLUSAO_PARCIAL = 'CONCLUSAO_PARCIAL', 'Conclusão parcial'
    CONCLUSAO = 'CONCLUSAO', 'Conclusão'
    CANCELAMENTO = 'CANCELAMENTO', 'Cancelamento'


class ApontamentoMontagem(models.Model):
    """Apontamento de montagem: quem, quando, quanto produziu."""

    ordem = models.ForeignKey(
        OrdemMontagem, on_delete=models.CASCADE, related_name='apontamentos',
    )
    tipo = models.CharField(
        max_length=20, choices=TipoApontamentoMontagem.choices,
        default=TipoApontamentoMontagem.REGISTRO,
    )
    responsavel = models.CharField(max_length=160, blank=True)
    quantidade_produzida = models.DecimalField(
        max_digits=14, decimal_places=3, null=True, blank=True,
    )
    observacao = models.TextField(blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='apontamentos_montagem',
    )
    registrado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['registrado_em', 'id']
        verbose_name = 'Apontamento de montagem'
        verbose_name_plural = 'Apontamentos de montagem'

    def __str__(self) -> str:
        return f'Apontamento {self.tipo} OM #{self.ordem_id}'


class Mdfe(models.Model):
    """MDF-e (modelo 58) — gestão operacional (redesenho Fiscal Onda 2).

    Era o documento que faltava no módulo: NF-e, CT-e e NFS-e existiam,
    MDF-e não. Esta fase cobre cadastro/importação do XML, vínculo com
    NF-e/CT-e pela chave, encerramento e cancelamento como registro
    operacional. Transmissão à SEFAZ fica para decisão do Bruno (ele
    emite documentos fiscais; nada é transmitido daqui).
    """

    class Status(models.TextChoices):
        RASCUNHO = 'RASCUNHO', 'Rascunho'
        AUTORIZADO = 'AUTORIZADO', 'Autorizado'
        ENCERRADO = 'ENCERRADO', 'Encerrado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='mdfes', default=empresa_padrao_pk,
    )
    numero = models.CharField(max_length=16, blank=True)
    serie = models.CharField(max_length=4, blank=True)
    chave_acesso = models.CharField(max_length=44, blank=True, db_index=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.RASCUNHO,
        db_index=True,
    )
    data_emissao = models.DateField(null=True, blank=True, db_index=True)
    uf_inicio = models.CharField(max_length=2, blank=True)
    uf_fim = models.CharField(max_length=2, blank=True)
    municipio_inicio = models.CharField(max_length=120, blank=True)
    municipio_fim = models.CharField(max_length=120, blank=True)
    placa_veiculo = models.CharField(max_length=16, blank=True)
    motorista_nome = models.CharField(max_length=160, blank=True)
    motorista_cpf = models.CharField(max_length=11, blank=True)
    valor_carga = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'),
    )
    peso_bruto_kg = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('0'),
    )
    quantidade_documentos = models.PositiveIntegerField(default=0)
    chaves_nfe_vinculadas = models.JSONField(default=list, blank=True)
    chaves_cte_vinculadas = models.JSONField(default=list, blank=True)
    protocolo_autorizacao = models.CharField(max_length=30, blank=True)
    protocolo_encerramento = models.CharField(max_length=30, blank=True)
    encerrado_em = models.DateTimeField(null=True, blank=True)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    motivo_cancelamento = models.CharField(max_length=255, blank=True)
    xml_importado = models.TextField(blank=True)
    observacoes = models.TextField(blank=True)
    # Fase 2 do redesenho: MDF-e ligado à expedição/motorista da viagem.
    # Vínculo operacional clicável; nenhuma transmissão à SEFAZ daqui.
    expedicao = models.ForeignKey(
        'expedicao.Expedicao', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mdfes',
    )
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mdfes_criados',
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_emissao', '-id']
        verbose_name = 'MDF-e'
        verbose_name_plural = 'MDF-e'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'chave_acesso'],
                condition=models.Q(chave_acesso__gt=''),
                name='mdfe_empresa_chave_unica',
            ),
        ]

    def __str__(self) -> str:
        return f'MDF-e {self.numero or self.pk} ({self.status})'


# Ordem de corte barra/chapa (benchmark leva 2).
from apps.fiscal.models_ordem_corte import (  # noqa: E402,F401
    ItemOrdemCorte,
    OrdemCorte,
)
