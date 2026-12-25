from django.db import models

from apps.core.empresa_escopo import empresa_padrao_pk, empresa_padrao_pk_ou_criar


class Corrida(models.Model):
    # Mesmo nº de corrida/heat pode existir em produtos diferentes (comum em mill certificates).
    # A unicidade é por produto + número — não global só pelo número.
    numero = models.CharField(max_length=64, db_index=True)
    # Multiempresa: corrida (heat/lote) pertence a empresa operante que
    # recebeu o material. Default Nexus (legado monoempresa); a
    # conferencia de entrada herda a empresa destinataria da NF.
    # NOTA: a unicidade (numero, produto) ainda e global — o mesmo heat
    # no mesmo produto em duas empresas exige rever a constraint
    # (decisao pendente; nao alterada aqui para nao quebrar get_or_create).
    empresa = models.ForeignKey(
        'cadastros.Empresa',
        on_delete=models.PROTECT,
        related_name='corridas',
        default=empresa_padrao_pk,
    )
    produto = models.ForeignKey(
        'produtos.Produto',
        on_delete=models.PROTECT,
        related_name='corridas',
    )
    fornecedor = models.ForeignKey(
        'cadastros.Fornecedor',
        on_delete=models.PROTECT,
        related_name='corridas',
    )
    data_recebimento = models.DateField()
    nf_entrada = models.CharField(max_length=64, blank=True)
    composicao_quimica = models.JSONField(default=dict)
    tracao = models.JSONField(default=dict)
    impacto = models.JSONField(default=dict)

    class Meta:
        ordering = ['-data_recebimento', 'numero']
        constraints = [
            models.UniqueConstraint(
                fields=['numero', 'produto'],
                name='corridas_corrida_numero_produto_uniq',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.empresa_id:
            self.empresa_id = empresa_padrao_pk_ou_criar()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.numero
