from rest_framework import serializers

from apps.assinaturas.models import Pagamento, Plano


class PlanoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plano
        fields = (
            "codigo",
            "nome",
            "preco_centavos",
            "periodicidade",
            "ativo",
        )


class PagamentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pagamento
        fields = (
            "id_pagamento",
            "id_externo",
            "valor_centavos",
            "moeda",
            "status",
            "metodo",
            "data_cobranca",
            "data_confirmacao",
            "recibo_url",
        )
