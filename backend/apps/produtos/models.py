from decimal import Decimal

from django.db import models

# Material é definido em módulo separado para não sobrecarregar este arquivo.
# Re-exportado aqui para que `from apps.produtos.models import Material` funcione.
from apps.produtos.material_models import Material  # noqa: E402  (import após models)


def _norm_polegada(polegada: str) -> str:
    return (polegada or '').replace('"', '').strip()


def q_produto_sem_ncm_efetivo() -> models.Q:
    """Filtro ORM para produtos sem NCM próprio (ncm/ncm_especifico) nem NCM padrão herdado da família."""
    return (
        (models.Q(ncm='') | models.Q(ncm__isnull=True))
        & (models.Q(ncm_especifico='') | models.Q(ncm_especifico__isnull=True))
        & (
            models.Q(familia__isnull=True)
            | models.Q(familia__ncm_padrao__isnull=True)
            | models.Q(familia__ncm_padrao__codigo='')
        )
    )


class Ncm(models.Model):
    codigo = models.CharField(max_length=16, unique=True)
    descricao = models.CharField(max_length=512, blank=True)
    aliquota_ipi = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    ex_tipi = models.CharField(max_length=16, blank=True)
    vigencia_inicio = models.DateField(null=True, blank=True)
    vigencia_fim = models.DateField(null=True, blank=True)
    ativo = models.BooleanField(default=True)
    fonte = models.CharField(max_length=64, blank=True)
    observacoes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['codigo']
        verbose_name = 'NCM'

    def __str__(self):
        return self.codigo


class Polegada(models.Model):
    """Cadastro mestre de polegadas com código oficial operacional."""

    class TipoMedida(models.TextChoices):
        NPS = 'NPS', 'NPS / nominal'
        OD = 'OD', 'OD / diâmetro externo real'

    tipo_medida = models.CharField(max_length=8, choices=TipoMedida.choices, default=TipoMedida.OD, db_index=True)
    codigo = models.CharField(max_length=4)
    codigo_oficial = models.CharField(max_length=8, null=True, blank=True)
    descricao = models.CharField(max_length=64)
    valor_decimal = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)
    valor_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    aliases = models.JSONField(default=list, blank=True)
    ativo = models.BooleanField(default=True)
    origem = models.CharField(max_length=32, blank=True)
    observacoes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['tipo_medida', 'valor_decimal', 'codigo_oficial']
        verbose_name = 'Polegada'
        constraints = [
            models.UniqueConstraint(
                fields=['tipo_medida', 'codigo_oficial'],
                name='uq_polegada_tipo_codigo_oficial',
            ),
            models.UniqueConstraint(
                fields=['tipo_medida', 'descricao'],
                name='uq_polegada_tipo_descricao',
            ),
        ]

    def __str__(self):
        return f'{self.codigo_oficial} — {self.descricao}'

    def save(self, *args, **kwargs):
        if self.valor_mm is None and self.valor_decimal is not None:
            self.valor_mm = (self.valor_decimal * Decimal('25.4')).quantize(Decimal('0.001'))
        if not self.codigo_oficial:
            self.codigo_oficial = self.codigo
        if not self.codigo:
            self.codigo = self.codigo_oficial
        super().save(*args, **kwargs)


class RoscaConexao(models.Model):
    """Rosca / conexão (antigo conceito de sufixo no código interno)."""

    codigo = models.CharField(
        max_length=16,
        unique=True,
        help_text='Código no produto (ex.: N, S). Vazio = BSP / padrão da família.',
    )
    descricao = models.CharField(max_length=128)
    observacao = models.CharField(max_length=256, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['codigo']
        verbose_name = 'Rosca / Conexão'
        verbose_name_plural = 'Roscas / Conexões'

    def __str__(self):
        return f'{self.codigo or "∅"} — {self.descricao}'


class ScheduleEspessura(models.Model):
    class Aplicacao(models.TextChoices):
        CARBONO = 'CARBONO', 'Carbono'
        INOX = 'INOX', 'Inox'
        AMBOS = 'AMBOS', 'Ambos'
        OUTRO = 'OUTRO', 'Outro'

    codigo_schedule = models.CharField(max_length=32, unique=True)
    codigo = models.CharField(max_length=32, blank=True, db_index=True)
    descricao = models.CharField(max_length=128, blank=True)
    aplicacao = models.CharField(max_length=16, choices=Aplicacao.choices, default=Aplicacao.AMBOS)
    ordem = models.PositiveIntegerField(null=True, blank=True)
    ativo = models.BooleanField(default=True)
    observacoes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['ordem', 'codigo_schedule']
        verbose_name = 'Schedule / Espessura'

    def __str__(self):
        return f'{self.codigo_schedule} — {self.descricao}'

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = self.codigo_schedule
        super().save(*args, **kwargs)


class FamiliaProduto(models.Model):
    """Família / figura base para geração de código interno."""
    class CategoriaProduto(models.TextChoices):
        PRODUTO_TECNICO = 'PRODUTO_TECNICO', 'Produto técnico'
        MATERIAL_DIMENSIONAL = 'MATERIAL_DIMENSIONAL', 'Material dimensional'
        MANUAL_FABRICANTE = 'MANUAL_FABRICANTE', 'Produto manual/fabricante'

    class TipoDimensional(models.TextChoices):
        SIMPLES = 'SIMPLES', 'Simples (somente regra de código)'
        NPS = 'NPS', 'NPS — polegada nominal'
        NPS_SCHEDULE = 'NPS_SCHEDULE', 'NPS + Schedule (SCH)'
        REDUCAO_NPS = 'REDUCAO_NPS', 'Redução NPS + Schedule'
        ROSCA = 'ROSCA', 'Rosca / conexão (orientação)'
        ROSCA_X_ROSCA = 'ROSCA_X_ROSCA', 'Rosca x Rosca (orientação)'
        NPS_X_ROSCA = 'NPS_X_ROSCA', 'NPS x Rosca'
        OD_POLEGADA = 'OD_POLEGADA', 'OD em polegada (não é NPS/SCH)'
        OD_POLEGADA_X_ESPESSURA = 'OD_POLEGADA_X_ESPESSURA', 'OD em polegada + espessura mm'
        OD_POLEGADA_X_ROSCA = 'OD_POLEGADA_X_ROSCA', 'OD em polegada x Rosca'
        OD_MM = 'OD_MM', 'OD em mm (tubo / dimensional)'
        DN_MM = 'DN_MM', 'DN / medida em mm (PVC, CPVC, PPR, etc.)'
        DN_MM_REDUCAO = 'DN_MM_REDUCAO', 'DN mm × DN mm (redução)'
        BITOLA_POLEGADA = 'BITOLA_POLEGADA', 'Bitola em polegada (condulete / elétrico; tabela oficial)'
        OD_MM_REDUCAO = 'OD_MM_REDUCAO', 'OD mm maior × menor (PU / pneumático)'
        OD_MM_X_ROSCA = 'OD_MM_X_ROSCA', 'OD mm × rosca ou bitola (PU / push-in)'
        OD_MM_X_ESPESSURA = 'OD_MM_X_ESPESSURA', 'OD mm + espessura mm'
        OD_MM_X_ESPESSURA_X_COMPRIMENTO = 'OD_MM_X_ESPESSURA_X_COMPRIMENTO', 'OD mm + espessura + comprimento'
        CHAPA_MM = 'CHAPA_MM', 'Chapa em mm (espessura x largura x comprimento)'
        CHAPA_FURO_MM = 'CHAPA_FURO_MM', 'Chapa com furo em mm (furo x espessura x largura x comprimento)'
        BARRA_CHATA_MM = 'BARRA_CHATA_MM', 'Barra chata em mm (largura x espessura [x comprimento])'
        METALON_MM = 'METALON_MM', 'Metalon em mm (altura x largura x espessura)'
        CANTONEIRA_MM = 'CANTONEIRA_MM', 'Cantoneira em mm (aba x espessura [x comprimento])'
        CANTONEIRA_POLEGADA = 'CANTONEIRA_POLEGADA', 'Cantoneira em polegada (aba x espessura)'
        PERFIL_RETANGULAR_MM = 'PERFIL_RETANGULAR_MM', 'Perfil retangular em mm (altura x largura x espessura)'
        DIMENSIONAL_LIVRE_CONTROLADO = 'DIMENSIONAL_LIVRE_CONTROLADO', 'Dimensional livre controlado'
        FLANGE = 'FLANGE', 'Flange (orientação)'
        ESPIGAO_X_FLANGE = 'ESPIGAO_X_FLANGE', 'Espigão x Flange (duas NPS + texto flange na base)'
        VALVULA = 'VALVULA', 'Válvula (orientação)'
        MANOMETRO = 'MANOMETRO', 'Manômetro (descrição técnica)'
        JUNTA_VEDACAO = 'JUNTA_VEDACAO', 'Junta de vedação (ID x OD x espessura em mm)'
        JUNTA_EXPANSAO = 'JUNTA_EXPANSAO', 'Junta de expansão (polegada + comprimento em mm)'
        MANUAL = 'MANUAL', 'Dimensional manual / sem padrão automático'
        LEGADO = 'LEGADO', 'Legado / misto (orientação)'

    class TipoRegraCodigo(models.TextChoices):
        BASE_POLEGADA = 'BASE_POLEGADA', 'Base + polegada principal'
        BASE_ROSCA_POLEGADA = 'BASE_ROSCA_POLEGADA', 'Base + rosca/conexão + polegada principal'
        BASE_DUAS_POLEGADAS = 'BASE_DUAS_POLEGADAS', 'Base + duas polegadas (IDs)'
        BASE_ROSCA_DUAS_POLEGADAS = 'BASE_ROSCA_DUAS_POLEGADAS', 'Base + rosca + duas polegadas'
        BASE_SCHEDULE_POLEGADA = 'BASE_SCHEDULE_POLEGADA', 'Base + schedule + polegada principal'
        BASE_SCHEDULE_DUAS_POLEGADAS = 'BASE_SCHEDULE_DUAS_POLEGADAS', 'Base + schedule + duas polegadas'
        BASE_ROSCA_SCHEDULE_POLEGADA = 'BASE_ROSCA_SCHEDULE_POLEGADA', 'Base + rosca + schedule + polegada principal'
        BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS = (
            'BASE_ROSCA_SCHEDULE_DUAS_POLEGADAS',
            'Base + rosca + schedule + duas polegadas',
        )
        BASE_DOIS_SCHEDULES_DUAS_POLEGADAS = (
            'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
            'Base + dois schedules + duas polegadas (ex.: 015340X80.0908)',
        )
        BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS = (
            'BASE_ROSCA_DOIS_SCHEDULES_DUAS_POLEGADAS',
            'Base + rosca + dois schedules + duas polegadas (ex.: 0153S40X80.0908)',
        )
        UNDERSCORE_POLEGADA = 'UNDERSCORE_POLEGADA', 'Base + underscore + ID polegada (3 dígitos)'
        BASE_OD_MM_ESPESSURA = 'BASE_OD_MM_ESPESSURA', 'Base + OD mm + espessura mm (ex.: 6119OD.1002)'
        BASE_OD_POLEGADA_ESPESSURA = (
            'BASE_OD_POLEGADA_ESPESSURA',
            'Base + OD polegada + espessura mm (ex.: 6119OD.040150)',
        )
        BASE_DN_MM = 'BASE_DN_MM', 'Base + DN/mm (3 dígitos)'
        BASE_DN_MM_REDUCAO = 'BASE_DN_MM_REDUCAO', 'Base + DN maior × menor (3+3 dígitos)'
        BASE_BITOLA_POLEGADA = 'BASE_BITOLA_POLEGADA', 'Base + bitola (código da tabela de polegadas)'
        BASE_OD_MM = 'BASE_OD_MM', 'Base + OD mm (3 dígitos; PU / pneumático)'
        BASE_OD_MM_REDUCAO = 'BASE_OD_MM_REDUCAO', 'Base + OD mm maior × menor (3+3 dígitos)'
        BASE_OD_MM_X_ROSCA = 'BASE_OD_MM_X_ROSCA', 'Base + OD mm + rosca e/ou bitola'
        BASE_ESPIGAO_FLANGE_NPS = 'BASE_ESPIGAO_FLANGE_NPS', 'Base + espigão NPS + flange NPS'
        BASE_JUNTA_VEDACAO = (
            'BASE_JUNTA_VEDACAO',
            'Base + ID mm × OD mm × espessura mm (junta de vedação)',
        )
        BASE_JUNTA_EXPANSAO = (
            'BASE_JUNTA_EXPANSAO',
            'Base + polegada × comprimento mm (junta de expansão)',
        )
        MANUAL_FABRICANTE = 'MANUAL_FABRICANTE', 'Manual / fabricante (sem código automático por família)'

    class TipoControleUnidade(models.TextChoices):
        PECA = 'PECA', 'Peça'
        DIMENSIONAL = 'DIMENSIONAL', 'Dimensional'
        PESO = 'PESO', 'Peso'
        LINEAR = 'LINEAR', 'Linear'
        LINEAR_PESO = 'LINEAR_PESO', 'Linear + Peso'
        CHAPA = 'CHAPA', 'Chapa'
        TUBO = 'TUBO', 'Tubo'
        BARRA = 'BARRA', 'Barra'
        PERFIL = 'PERFIL', 'Perfil'

    class TipoFisico(models.TextChoices):
        PECA = 'PECA', 'Peça'
        TUBO = 'TUBO', 'Tubo'
        BARRA_REDONDA = 'BARRA_REDONDA', 'Barra redonda'
        BARRA_CHATA = 'BARRA_CHATA', 'Barra chata'
        BARRA_SEXTAVADA = 'BARRA_SEXTAVADA', 'Barra sextavada'
        CHAPA = 'CHAPA', 'Chapa'
        DISCO = 'DISCO', 'Disco'
        PERFIL = 'PERFIL', 'Perfil'
        CANTONEIRA = 'CANTONEIRA', 'Cantoneira'
        OUTRO = 'OUTRO', 'Outro'

    class TipoComposicaoFisica(models.TextChoices):
        BARRA_M = 'BARRA_M', 'Barra (comprimento em metros)'
        PECA_KG = 'PECA_KG', 'Peça/chapa (peso em kg)'

    codigo_figura = models.CharField(max_length=32, unique=True)
    descricao_base = models.CharField(max_length=512)
    tipo_regra_codigo = models.CharField(
        max_length=48,
        choices=TipoRegraCodigo.choices,
        default=TipoRegraCodigo.BASE_POLEGADA,
    )
    categoria_produto = models.CharField(
        max_length=32,
        choices=CategoriaProduto.choices,
        default=CategoriaProduto.PRODUTO_TECNICO,
    )
    tipo_dimensional = models.CharField(
        max_length=48,
        choices=TipoDimensional.choices,
        default=TipoDimensional.SIMPLES,
        help_text='Significado dimensional dos campos (rótulos, obrigatoriedade, descrição). '
        'A montagem do código continua definida apenas por tipo_regra_codigo.',
    )
    usa_rosca_conexao = models.BooleanField(default=False)
    usa_schedule = models.BooleanField(default=False)
    usa_polegada_principal = models.BooleanField(default=True)
    usa_polegada_secundaria = models.BooleanField(default=False)
    separador_base_medidas = models.CharField(
        max_length=1,
        default='.',
        help_text='Separador entre prefixo (figura[+rosca][+schedule]) e parte de polegadas; use _ para padrão tipo 6038_005.',
    )
    ncm_padrao = models.ForeignKey(
        'produtos.Ncm',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='familias_padrao',
    )
    unidade_padrao = models.CharField(max_length=16, blank=True)
    material_base = models.CharField(max_length=128, blank=True)
    # FK para o catálogo de materiais — preenchida pelo command migrar_material_para_fk.
    # O CharField material_base acima é mantido como legado durante a transição.
    material_base_ref = models.ForeignKey(
        'produtos.Material',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='familias',
        verbose_name='Material (ref)',
    )
    pressao_base = models.CharField(max_length=64, blank=True)
    norma_base = models.CharField(max_length=128, blank=True)
    conexao_base = models.CharField(max_length=128, blank=True)
    tipo_peca = models.CharField(max_length=50, blank=True, default='')
    material_vedacao = models.CharField(max_length=50, blank=True, default='')
    complemento_descricao_padrao = models.CharField(
        max_length=500,
        blank=True,
        default='',
        help_text='Detalhes técnicos complementares fora do <xProd> (ex.: extremidades, preparação de solda; destino infAdProd).',
    )
    ativo = models.BooleanField(default=True)
    tipo_fisico = models.CharField(max_length=24, choices=TipoFisico.choices, default=TipoFisico.PECA)
    tipo_controle_unidade = models.CharField(
        max_length=24,
        choices=TipoControleUnidade.choices,
        default=TipoControleUnidade.PECA,
    )
    unidade_estoque_padrao = models.CharField(max_length=16, blank=True)
    unidade_venda_padrao = models.CharField(max_length=16, blank=True)
    unidade_compra_padrao = models.CharField(max_length=16, blank=True)
    unidade_fiscal_padrao = models.CharField(max_length=16, blank=True)
    unidades_venda_permitidas = models.JSONField(default=list, blank=True)
    unidades_compra_permitidas = models.JSONField(default=list, blank=True)
    comprimento_padrao_barra_m = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    peso_por_metro_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    peso_por_peca_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    peso_por_chapa_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    densidade = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    usa_conversao_dimensional = models.BooleanField(default=False)
    controla_composicao_fisica = models.BooleanField(
        default=False,
        help_text='Exige composição física na conferência (barra em metros ou peça/chapa em kg).',
    )
    tipo_composicao_fisica = models.CharField(
        max_length=16,
        choices=TipoComposicaoFisica.choices,
        default=TipoComposicaoFisica.BARRA_M,
        help_text='BARRA_M: estoque base em metros por barra. PECA_KG: estoque base em kg por peça/chapa.',
    )
    observacoes_conversao = models.CharField(max_length=512, blank=True)
    exige_certificado_qualidade = models.BooleanField(
        default=False,
        help_text='Produtos desta família exigem Certificado de Qualidade (rastreabilidade).',
    )

    class Meta:
        ordering = ['codigo_figura']
        verbose_name = 'Família / Figura de produto'
        verbose_name_plural = 'Famílias / Figuras de produto'

    def __str__(self):
        return f'{self.codigo_figura} — {self.descricao_base[:48]}'

    def save(self, *args, **kwargs):
        from apps.produtos.familia_regra import aplicar_flags_derivadas_na_instancia

        aplicar_flags_derivadas_na_instancia(self)
        super().save(*args, **kwargs)

    def montar_descricao_molde_base(self) -> str:
        """Retorna a base comercial do molde já resolvida com os atributos estruturados."""
        from apps.produtos.codigo_produto import _base_descricao_comercial

        return _base_descricao_comercial(self)

    def gerar_descricao_para_produto(self, produto: 'Produto', *, validar_limite_xprod: bool = True) -> str:
        """Gera a descrição padronizada de um SKU a partir do molde estruturado desta família."""
        from apps.produtos.codigo_produto import (
            montar_descricao_sugerida,
            montar_dimensoes_efetivas_produto,
            polegadas_efetivas_produto,
        )

        pp_eff, ps_eff = polegadas_efetivas_produto(
            self,
            polegada_principal=produto.polegada_principal_ref,
            polegada_secundaria=produto.polegada_secundaria_ref,
            dim_aba_polegada=produto.dim_aba_polegada_ref,
            dim_espessura_polegada=produto.dim_espessura_polegada_ref,
        )
        dimensoes_eff = montar_dimensoes_efetivas_produto(
            dimensoes_json=produto.dimensoes_json,
            dim_espessura_mm=produto.dim_espessura_mm,
            dim_largura_mm=produto.dim_largura_mm,
            dim_comprimento_mm=produto.dim_comprimento_mm,
            dim_altura_mm=produto.dim_altura_mm,
            dim_furo_mm=produto.dim_furo_mm,
            dim_aba_mm=produto.dim_aba_mm,
            dim_aba_polegada_ref=produto.dim_aba_polegada_ref,
            dim_espessura_polegada_ref=produto.dim_espessura_polegada_ref,
            dimensao_codigo=produto.dimensao_codigo,
            dimensao_descricao=produto.dimensao_descricao,
            escala=produto.escala,
            unidade_escala=produto.unidade_escala,
            fluido=produto.fluido,
            colunas_manometro_mandam=True,
        )
        return montar_descricao_sugerida(
            self,
            rosca=produto.rosca_conexao,
            schedule=produto.schedule_ref,
            schedule_secundario=produto.schedule_secundario_ref,
            polegada_principal=pp_eff,
            polegada_secundaria=ps_eff,
            od_mm=produto.od_mm,
            espessura_mm=produto.espessura_mm,
            comprimento_mm=produto.comprimento_mm,
            diametro_interno_mm=produto.diametro_interno_mm,
            diametro_mostrador_mm=produto.diametro_mostrador_mm,
            dimensoes=dimensoes_eff,
            validar_limite_xprod=validar_limite_xprod,
        )


    def gerar_complemento_para_produto(self, produto: 'Produto | None' = None) -> str:
        """Gera complemento técnico normalizado fora do <xProd> (destino infAdProd)."""
        from apps.produtos.codigo_produto import montar_complemento_descricao_sugerido

        extra = (getattr(produto, 'complemento_descricao', '') or '').strip() if produto is not None else ''
        return montar_complemento_descricao_sugerido(
            self,
            dimensoes={'complemento_descricao': extra} if extra else None,
        )


class Produto(models.Model):
    """Produto comercial; código por regra da família, legado ou manual."""

    class ModoCodigo(models.TextChoices):
        LEGADO = 'LEGADO', 'Legado (campos texto figura/sufixo/schedule/polegada)'
        INTERNO = 'INTERNO', 'Código interno por família e bases'
        MANUAL = 'MANUAL', 'Código manual / fabricante'

    modo_codigo = models.CharField(
        max_length=16,
        choices=ModoCodigo.choices,
        default=ModoCodigo.LEGADO,
        db_index=True,
    )
    familia = models.ForeignKey(
        FamiliaProduto,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos',
    )
    rosca_conexao = models.ForeignKey(
        RoscaConexao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos',
    )
    schedule_ref = models.ForeignKey(
        ScheduleEspessura,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos',
    )
    schedule_secundario_ref = models.ForeignKey(
        ScheduleEspessura,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos_schedule_secundario',
    )
    polegada_principal_ref = models.ForeignKey(
        Polegada,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos_principal',
    )
    polegada_secundaria_ref = models.ForeignKey(
        Polegada,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos_secundaria',
    )

    figura = models.CharField(max_length=32, blank=True)
    sufixo = models.CharField(max_length=32, blank=True)
    schedule = models.CharField(max_length=32, blank=True)
    polegada_principal = models.CharField(max_length=32, blank=True)
    polegada_secundaria = models.CharField(max_length=32, blank=True)
    descricao = models.CharField(max_length=512)
    complemento_descricao = models.CharField(
        max_length=500,
        blank=True,
        default='',
        help_text='Detalhes técnicos complementares fora do <xProd> (herda da família se vazio; destino infAdProd).',
    )
    material = models.CharField(max_length=128, blank=True)
    # FK para o catálogo de materiais — preenchida pelo command migrar_material_para_fk.
    # O CharField material acima é mantido como legado durante a transição.
    material_ref = models.ForeignKey(
        'produtos.Material',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='produtos',
        verbose_name='Material (ref)',
    )
    tipo_peca = models.CharField(max_length=128, blank=True)
    pressao_nominal = models.CharField(max_length=64, blank=True)
    norma = models.CharField(max_length=128, blank=True)
    conexao = models.CharField(max_length=128, blank=True)
    ncm = models.CharField(max_length=16, blank=True)
    unidade = models.CharField(max_length=16, blank=True)
    ncm_especifico = models.CharField(max_length=16, blank=True)
    unidade_especifica = models.CharField(max_length=16, blank=True)
    preco_custo = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    preco_venda = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    estoque_minimo = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal('0'))
    foto = models.ImageField(
        upload_to='produtos/fotos/', null=True, blank=True,
        help_text='Foto do produto exibida na proposta (tela e PDF).',
    )
    codigo_completo = models.CharField(max_length=128, blank=True, db_index=True)
    tipo_controle_unidade = models.CharField(
        max_length=24,
        choices=FamiliaProduto.TipoControleUnidade.choices,
        blank=True,
    )
    tipo_fisico = models.CharField(max_length=24, choices=FamiliaProduto.TipoFisico.choices, blank=True)
    unidade_estoque = models.CharField(max_length=16, blank=True)
    unidade_venda_padrao = models.CharField(max_length=16, blank=True)
    unidade_compra_padrao = models.CharField(max_length=16, blank=True)
    unidade_fiscal = models.CharField(max_length=16, blank=True)
    unidades_venda_permitidas = models.JSONField(default=list, blank=True)
    unidades_compra_permitidas = models.JSONField(default=list, blank=True)
    observacoes_conversao = models.CharField(max_length=512, blank=True)
    comprimento_padrao_barra_m = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    peso_por_metro_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    peso_por_peca_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    peso_por_chapa_kg = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    densidade = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True)
    usa_conversao_dimensional = models.BooleanField(default=False)
    controla_composicao_fisica = models.BooleanField(default=False)
    tipo_composicao_fisica = models.CharField(
        max_length=16,
        choices=FamiliaProduto.TipoComposicaoFisica.choices,
        blank=True,
        help_text='Vazio herda da família. BARRA_M: metros por barra. PECA_KG: kg por peça/chapa.',
    )
    exige_certificado_qualidade = models.BooleanField(
        default=False,
        help_text='Falso herda da família: se a família exige certificado, o produto exige.',
    )
    od_mm = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='OD externo em mm (tubo / dimensional; não confundir com NPS).',
    )
    diametro_interno_mm = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='ID interno em mm (junta de vedação).',
    )
    espessura_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    comprimento_mm = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    diametro_mostrador_mm = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='Manômetro: diâmetro do mostrador em mm (ex.: 100, 150).',
    )
    escala = models.CharField(
        max_length=32,
        blank=True,
        default='',
        help_text='Manômetro: faixa da escala (ex.: 0 A 16).',
    )
    unidade_escala = models.CharField(
        max_length=16,
        blank=True,
        default='',
        help_text='Manômetro: unidade da escala (ex.: BAR, PSI).',
    )
    fluido = models.CharField(
        max_length=32,
        blank=True,
        default='',
        help_text='Manômetro: preenchimento (ex.: GLICERINA, SECO).',
    )
    dimensoes_json = models.JSONField(default=dict, blank=True)
    dim_espessura_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dim_largura_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dim_comprimento_mm = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    dim_altura_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dim_furo_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dim_aba_mm = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dim_aba_polegada_ref = models.ForeignKey(
        Polegada,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos_dim_aba',
    )
    dim_espessura_polegada_ref = models.ForeignKey(
        Polegada,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='produtos_dim_espessura',
    )
    dimensao_codigo = models.CharField(max_length=64, blank=True)
    dimensao_descricao = models.CharField(max_length=256, blank=True)

    class Meta:
        ordering = ['codigo_completo']
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_completo'],
                condition=models.Q(codigo_completo__gt=''),
                name='uq_produto_codigo_completo_nao_vazio',
            ),
        ]

    def gerar_codigo_legado(self) -> str:
        """Monta código a partir dos campos texto (compatibilidade com cadastros antigos)."""
        partes: list[str] = []
        for x in (self.figura, self.sufixo, self.schedule):
            s = (x or '').strip()
            if s:
                partes.append(s)
        p1 = _norm_polegada(self.polegada_principal)
        p2 = _norm_polegada(self.polegada_secundaria)
        if p1 and p2:
            partes.append(f'{p1}x{p2}')
        elif p1:
            partes.append(p1)
        elif p2:
            partes.append(p2)
        return '.'.join(partes) if partes else ''

    def save(self, *args, **kwargs):
        from apps.produtos.codigo_produto import produto_aplicar_codigo_completo
        from apps.produtos.manometro_sku import (
            familia_e_manometro,
            produto_e_manometro_interno,
            reservar_codigo_manometro,
        )

        anterior = None
        if self.pk:
            anterior = type(self).objects.select_related('familia').filter(pk=self.pk).first()
        if anterior and familia_e_manometro(anterior.familia):
            mudou_estrutura = (
                self.familia_id != anterior.familia_id
                or self.rosca_conexao_id != anterior.rosca_conexao_id
                or self.polegada_principal_ref_id != anterior.polegada_principal_ref_id
            )
            if mudou_estrutura:
                raise ValueError(
                    'Família, rosca ou polegada alteram a identidade estrutural deste SKU. '
                    'Cadastre um novo Produto para essa nova configuração.',
                )
            if produto_e_manometro_interno(self) and anterior.modo_codigo == self.ModoCodigo.INTERNO:
                self.codigo_completo = anterior.codigo_completo
            else:
                produto_aplicar_codigo_completo(self)
        elif produto_e_manometro_interno(self):
            from django.db import transaction

            # Mantém o lock da sequência ativo até o INSERT do Produto commitar,
            # evitando corrida entre reserva do código e gravação do SKU.
            with transaction.atomic():
                self.codigo_completo = reservar_codigo_manometro(self)
                super().save(*args, **kwargs)
            return
        else:
            produto_aplicar_codigo_completo(self)
        super().save(*args, **kwargs)

    def _fallback_familia_attr(self, attr: str):
        # Campos herdados da família (ex.: unidade_estoque_padrao) não existem no modelo Produto;
        # getattr sem default quebrava a serialização da listagem GET /produtos/.
        value = getattr(self, attr, None)
        if isinstance(value, str):
            if value.strip():
                return value
        elif value is not None:
            return value
        if self.familia_id:
            return getattr(self.familia, attr, None)
        return value

    def get_tipo_controle_unidade_efetivo(self) -> str:
        return self._fallback_familia_attr('tipo_controle_unidade') or FamiliaProduto.TipoControleUnidade.PECA

    def get_tipo_fisico_efetivo(self) -> str:
        return self._fallback_familia_attr('tipo_fisico') or FamiliaProduto.TipoFisico.PECA

    def get_unidade_estoque_efetiva(self) -> str:
        return self._fallback_familia_attr('unidade_estoque') or self._fallback_familia_attr('unidade_estoque_padrao') or self.unidade

    def get_unidade_venda_efetiva(self) -> str:
        return self._fallback_familia_attr('unidade_venda_padrao') or self.unidade

    def get_unidade_compra_efetiva(self) -> str:
        return self._fallback_familia_attr('unidade_compra_padrao') or self.unidade

    def get_unidade_fiscal_efetiva(self) -> str:
        return self._fallback_familia_attr('unidade_fiscal') or self._fallback_familia_attr('unidade_fiscal_padrao') or self.unidade

    def get_unidades_venda_permitidas_efetivas(self) -> list[str]:
        own = self.unidades_venda_permitidas or []
        if own:
            return own
        if self.familia_id:
            return self.familia.unidades_venda_permitidas or []
        return []

    def get_unidades_compra_permitidas_efetivas(self) -> list[str]:
        own = self.unidades_compra_permitidas or []
        if own:
            return own
        if self.familia_id:
            return self.familia.unidades_compra_permitidas or []
        return []

    def get_comprimento_padrao_barra_m_efetivo(self):
        return self._fallback_familia_attr('comprimento_padrao_barra_m')

    def get_peso_por_metro_kg_efetivo(self):
        return self._fallback_familia_attr('peso_por_metro_kg')

    def get_peso_por_peca_kg_efetivo(self):
        return self._fallback_familia_attr('peso_por_peca_kg')

    def get_peso_por_chapa_kg_efetivo(self):
        return self._fallback_familia_attr('peso_por_chapa_kg')

    def get_densidade_efetiva(self):
        return self._fallback_familia_attr('densidade')

    def get_usa_conversao_dimensional_efetivo(self) -> bool:
        if self.usa_conversao_dimensional:
            return True
        if self.familia_id:
            return bool(self.familia.usa_conversao_dimensional)
        return False

    def get_controla_composicao_fisica_efetivo(self) -> bool:
        if self.controla_composicao_fisica:
            return True
        if self.familia_id:
            return bool(self.familia.controla_composicao_fisica)
        return False

    def get_exige_certificado_qualidade_efetivo(self) -> bool:
        if self.exige_certificado_qualidade:
            return True
        if self.familia_id:
            return bool(self.familia.exige_certificado_qualidade)
        return False

    def get_tipo_composicao_fisica_efetivo(self) -> str:
        if (self.tipo_composicao_fisica or '').strip():
            return self.tipo_composicao_fisica
        if self.familia_id and (self.familia.tipo_composicao_fisica or '').strip():
            return self.familia.tipo_composicao_fisica
        return FamiliaProduto.TipoComposicaoFisica.BARRA_M

    def get_unidade_base_composicao_fisica(self) -> str:
        """Unidade base do estoque físico da composição: M para barra, KG para peça."""
        if self.get_tipo_composicao_fisica_efetivo() == FamiliaProduto.TipoComposicaoFisica.PECA_KG:
            return 'KG'
        return 'M'

    def get_ncm_efetivo(self, ncm_por_codigo=None):
        codigo = (self.ncm or '').strip() or (self.ncm_especifico or '').strip()
        if codigo:
            if ncm_por_codigo is not None:
                ncm_obj = ncm_por_codigo.get(codigo)
            else:
                ncm_obj = Ncm.objects.filter(codigo=codigo).first()
            if ncm_obj:
                return ncm_obj
            return type('NcmInline', (), {'id': None, 'codigo': codigo, 'descricao': ''})()
        if self.familia_id and self.familia.ncm_padrao_id:
            return self.familia.ncm_padrao
        return None

    def get_ncm_origem(self):
        if (self.ncm or '').strip() or (self.ncm_especifico or '').strip():
            return 'produto'
        if self.familia_id and self.familia.ncm_padrao_id:
            return 'familia'
        return 'nao_definido'

    def get_ncm_efetivo_codigo(self) -> str:
        ncm = self.get_ncm_efetivo()
        return (getattr(ncm, 'codigo', '') or '').strip()

    def get_complemento_descricao_efetivo(self) -> str:
        own = (self.complemento_descricao or '').strip()
        if own:
            return own
        if self.familia_id:
            return (getattr(self.familia, 'complemento_descricao_padrao', '') or '').strip()
        return ''


class FamiliaProdutoPolegadaPermitida(models.Model):
    class TipoPolegada(models.TextChoices):
        PRINCIPAL = 'principal', 'Principal'
        SECUNDARIA = 'secundaria', 'Secundária'
        AMBAS = 'ambas', 'Ambas'

    familia = models.ForeignKey(
        FamiliaProduto,
        on_delete=models.CASCADE,
        related_name='polegadas_permitidas',
    )
    polegada = models.ForeignKey(Polegada, on_delete=models.PROTECT, related_name='familias_permitidas')
    tipo = models.CharField(max_length=16, choices=TipoPolegada.choices, default=TipoPolegada.AMBAS)
    ordem = models.PositiveIntegerField(null=True, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['familia_id', 'ordem', 'polegada__codigo']
        constraints = [
            models.UniqueConstraint(
                fields=['familia', 'polegada', 'tipo'],
                name='uq_familia_polegada_permitida_tipo',
            ),
        ]

    def __str__(self):
        return f'{self.familia.codigo_figura} - {self.polegada.codigo} ({self.tipo})'


class FamiliaProdutoRoscaConexaoPermitida(models.Model):
    familia = models.ForeignKey(
        FamiliaProduto,
        on_delete=models.CASCADE,
        related_name='roscas_permitidas',
    )
    rosca_conexao = models.ForeignKey(
        RoscaConexao,
        on_delete=models.PROTECT,
        related_name='familias_permitidas',
    )
    padrao_da_familia = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['familia_id', '-padrao_da_familia', 'rosca_conexao__codigo']
        constraints = [
            models.UniqueConstraint(
                fields=['familia', 'rosca_conexao'],
                name='uq_familia_rosca_permitida',
            ),
            models.UniqueConstraint(
                fields=['familia'],
                condition=models.Q(padrao_da_familia=True),
                name='uq_familia_rosca_padrao_unica',
            ),
        ]

    def __str__(self):
        return f'{self.familia.codigo_figura} - {self.rosca_conexao.codigo or "∅"}'


class FamiliaProdutoSchedulePermitido(models.Model):
    familia = models.ForeignKey(
        FamiliaProduto,
        on_delete=models.CASCADE,
        related_name='schedules_permitidos',
    )
    schedule = models.ForeignKey(
        ScheduleEspessura,
        on_delete=models.PROTECT,
        related_name='familias_permitidas',
    )
    padrao_da_familia = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ['familia_id', '-padrao_da_familia', 'schedule__codigo_schedule']
        constraints = [
            models.UniqueConstraint(
                fields=['familia', 'schedule'],
                name='uq_familia_schedule_permitido',
            ),
            models.UniqueConstraint(
                fields=['familia'],
                condition=models.Q(padrao_da_familia=True),
                name='uq_familia_schedule_padrao_unico',
            ),
        ]

    def __str__(self):
        return f'{self.familia.codigo_figura} - {self.schedule.codigo_schedule}'


class ProdutoManometroSkuSequencia(models.Model):
    """Sequência transacional isolada por variante estrutural de MANOMETRO."""

    codigo_base = models.CharField(max_length=128, unique=True, db_index=True)
    familia = models.ForeignKey(FamiliaProduto, on_delete=models.PROTECT, related_name='sequencias_sku_manometro')
    rosca_conexao = models.ForeignKey(RoscaConexao, on_delete=models.PROTECT, related_name='sequencias_sku_manometro')
    polegada_principal = models.ForeignKey(Polegada, on_delete=models.PROTECT, related_name='sequencias_sku_manometro')
    proximo_numero = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(proximo_numero__gte=1),
                name='ck_manometro_sku_seq_proximo_ge_1',
            ),
        ]


class FamiliaProdutoCodigoSequencia(models.Model):
    """
    Mutex / marca d'água para geração automática de codigo_figura (padrão NNNN).

    Com PREFIXO_GLOBAL_UNICIDADE a busca do menor livre começa em 0001; este
    registro serializa reservas via SELECT FOR UPDATE e guarda proximo_numero
    como último reservado+1 (nunca reduz). Não é SEQUENCE nativa do PostgreSQL.

    Rollback: reverter migration 0027 remove esta tabela; códigos já gerados
    em FamiliaProduto permanecem e não devem ser renumerados.
    """

    proximo_numero = models.PositiveIntegerField(
        default=1,
        help_text='Próximo inteiro a formatar como codigo_figura (4 dígitos). Não reutiliza excluídos.',
    )

    class Meta:
        verbose_name = 'Sequência código figura (família)'
        verbose_name_plural = 'Sequência código figura (família)'


from apps.produtos.models_equivalencia import (  # noqa: E402, F401
    FornecedorComposicaoEquivalencia,
    FornecedorComposicaoEquivalenciaItem,
    FornecedorProdutoEquivalencia,
    ProcessoMontagem,
    ProdutoComposicao,
    ProdutoComposicaoItem,
)
