from django.urls import path

from apps.assinaturas import views

urlpatterns = [
    path("planos/", views.PlanosListAPIView.as_view(), name="planos-list"),
    path(
        "assinatura/minha/",
        views.MinhaAssinaturaAPIView.as_view(),
        name="assinatura-minha",
    ),
    path(
        "assinatura/checkout/",
        views.CheckoutPlusAPIView.as_view(),
        name="assinatura-checkout",
    ),
    path(
        "assinatura/cancelar/",
        views.CancelarAssinaturaAPIView.as_view(),
        name="assinatura-cancelar",
    ),
    path(
        "assinatura/sincronizar/",
        views.SincronizarAssinaturaAPIView.as_view(),
        name="assinatura-sincronizar",
    ),
    path(
        "assinatura/pagamentos/",
        views.MeusPagamentosAPIView.as_view(),
        name="assinatura-pagamentos",
    ),
    path(
        "pagamentos/webhooks/abacatepay/",
        views.AbacatePayWebhookAPIView.as_view(),
        name="webhook-abacatepay",
    ),
]
