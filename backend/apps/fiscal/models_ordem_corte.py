"""Ordem de corte de barra/chapa (benchmark).

A partir de um pedido de venda (opcional) e de um produto barra/chapa:
medida original, peças cortadas (itens), perda de corte (kerf) por
corte e sobra calculada. Status ABERTA -> EM_CORTE -> CONCLUIDA (ou
CANCELADA). Ao concluir com ``baixar_estoque``, registra a saída da
peça original no kardex (``MovimentacaoEstoqueManual`` tipo
BAIXA_CORTE) — ligação simples com o estoque, sem mexer em corrida.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar

MEDIDA = dict(max_digits=14, decimal_places=3, default=Decimal('0'))


class OrdemCorte(models.Model):
    class TipoMaterial(models.TextChoices):
        BARRA = 'BARRA', 'Barra / tubo (comprimento)'
        CHAPA = 'CHAPA', 'Chapa (largura x comprimento)'

    class Status(models.TextChoices):
        ABERTA = 'ABERTA', 'Aberta'
        EM_CORTE = 'EM_CORTE', 'Em corte'
        CONCLUIDA = 'CONCLUIDA', 'Concluída'
        CANCELADA = 'CANCELADA', 'Cancelada'

    empresa = models.ForeignKey(
        'cadastros.Empresa', on_delete=models.PROTECT,
        related_name='ordens_corte', default=empresa_padrao_pk,
    )
    numero = models.CharField(max_length=32, blank=True, db_index=True)
    pedido_venda = models.ForeignKey(
        'comercial.PedidoVenda', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordens_corte',
    )
    produto = models.ForeignKey(
        'produtos.Produto', on_delete=models.PROTECT,
        related_name='ordens_corte',
    )
    tipo_material = models.CharField(
        max_length=8, choices=TipoMaterial.choices,
        default=TipoMaterial.BARRA,
    )
    # Medida da peça original.
    comprimento_original_mm = models.DecimalField(**MEDIDA)
    largura_original_mm = models.DecimalField(
        **MEDIDA, help_text='Só chapa; barra deixa 0.',
    )
    espessura_mm = models.DecimalField(**MEDIDA)
    quantidade_original = models.DecimalField(
        max_digits=14, decimal_places=3, default=Decimal('1'),
        help_text='Quantas barras/chapas serão cortadas.',
    )
    perda_corte_mm = models.DecimalField(
        max_digits=8, decimal_places=3, default=Decimal('3'),
        help_text='Perda (kerf) por corte, em mm; só barra.',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices,
        default=Status.ABERTA, db_index=True,
    )
    baixar_estoque = models.BooleanField(
        default=False,
        help_text='Ao concluir, baixa a peça original no kardex.',
    )
    estoque_baixado = models.BooleanField(default=False)
    data_prevista = models.DateField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='ordens_corte_criadas',
    )
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-criado_em', '-id']
        verbose_name = 'ordem de corte'
        verbose_name_plural = 'ordens de corte'
        constraints = [
            models.UniqueConstraint(
                fields=['empresa', 'numero'],
                condition=~Q(numero=''),
                name='uniq_ordem_corte_empresa_numero',
            ),
        ]

    def __str__(self) -> str:
        return f'OC {self.numero or self.pk} {self.produto} ({self.get_status_display()})'

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        if self._state.adding and not self.numero:
            ultimo = (
                OrdemCorte.objects.filter(empresa_id=self.empresa_id)
                .order_by('-id').values_list('id', flat=True).first()
            )
            self.numero = f'OC-{(ultimo or 0) + 1:06d}'
        super().save(*args, **kwargs)


class ItemOrdemCorte(models.Model):
    """Peça a cortar: medida x quantidade (por peça original)."""

    ordem = models.ForeignKey(
        OrdemCorte, on_delete=models.CASCADE, related_name='itens',
    )
    comprimento_mm = models.DecimalField(**MEDIDA)
    largura_mm = models.DecimalField(
        **MEDIDA, help_text='Só chapa; barra deixa 0.',
    )
    quantidade = models.PositiveIntegerField(default=1)
    descricao = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'item de ordem de corte'
        verbose_name_plural = 'itens de ordem de corte'
