from rest_framework import serializers

from .models import Notificacao


class NotificacaoSerializer(serializers.ModelSerializer):
    modulo_label = serializers.CharField(source='get_modulo_display', read_only=True)
    tipo_label = serializers.CharField(source='get_tipo_display', read_only=True)
    prioridade_label = serializers.CharField(source='get_prioridade_display', read_only=True)
    empresa_nome = serializers.SerializerMethodField()

    def get_empresa_nome(self, obj):
        empresa = getattr(obj, 'empresa', None)
        if empresa is None:
            return ''
        return empresa.nome_fantasia or empresa.razao_social or ''

    class Meta:
        model = Notificacao
        fields = (
            'id',
            'modulo',
            'modulo_label',
            'tipo',
            'tipo_label',
            'prioridade',
            'prioridade_label',
            'empresa',
            'empresa_nome',
            'titulo',
            'mensagem',
            'url_destino',
            'objeto_tipo',
            'objeto_id',
            'lida',
            'arquivada',
            'criado_em',
            'lida_em',
            'arquivada_em',
        )
        read_only_fields = fields
