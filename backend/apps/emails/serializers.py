from rest_framework import serializers

from apps.emails.models import CaixaEmailUsuario


class CaixaEmailSerializer(serializers.ModelSerializer):
    """Senha é somente escrita: entra, é criptografada e nunca volta."""

    senha = serializers.CharField(write_only=True, required=False, allow_blank=True)
    tem_senha = serializers.BooleanField(read_only=True)
    empresa_nome = serializers.SerializerMethodField()
    dominio = serializers.CharField(read_only=True)

    class Meta:
        model = CaixaEmailUsuario
        fields = [
            'id', 'empresa', 'empresa_nome', 'endereco', 'nome_exibicao',
            'login', 'senha', 'tem_senha', 'imap_host', 'imap_porta',
            'imap_ssl', 'smtp_host', 'smtp_porta', 'smtp_starttls',
            'smtp_ssl', 'assinatura_texto', 'assinatura_html', 'cor',
            'padrao', 'ativa', 'dominio', 'ultimo_teste_em',
            'ultimo_teste_ok', 'ultimo_teste_mensagem',
            'criado_em', 'atualizado_em',
        ]
        read_only_fields = [
            'id', 'ultimo_teste_em', 'ultimo_teste_ok',
            'ultimo_teste_mensagem', 'criado_em', 'atualizado_em',
        ]

    def get_empresa_nome(self, obj):
        empresa = obj.empresa
        return empresa.nome_fantasia or empresa.razao_social

    def validate_endereco(self, valor):
        return valor.strip().lower()

    def create(self, validated_data):
        senha = validated_data.pop('senha', '')
        caixa = CaixaEmailUsuario(**validated_data)
        if senha:
            caixa.definir_senha(senha)
        caixa.save()
        return caixa

    def update(self, instance, validated_data):
        senha = validated_data.pop('senha', None)
        for campo, valor in validated_data.items():
            setattr(instance, campo, valor)
        if senha:
            instance.definir_senha(senha)
        instance.save()
        return instance
