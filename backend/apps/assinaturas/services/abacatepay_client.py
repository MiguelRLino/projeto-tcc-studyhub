"""Cliente HTTP da AbacatePay API v2 (sem SDK legado)."""

from __future__ import annotations

import logging
from typing import Any

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class AbacatePayError(Exception):
    def __init__(self, mensagem: str, status_code: int | None = None, payload=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status_code = status_code
        self.payload = payload


class AbacatePayClient:
    def __init__(self):
        self.base_url = getattr(
            settings, "ABACATEPAY_BASE_URL", "https://api.abacatepay.com/v2"
        ).rstrip("/")
        self.api_key = getattr(settings, "ABACATEPAY_API_KEY", "").strip()
        self.timeout = 30

    @property
    def configurado(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise AbacatePayError(
                "ABACATEPAY_API_KEY não configurada. Adicione a chave no .env."
            )
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _request(self, method: str, path: str, *, json: dict | None = None, params=None) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = requests.request(
                method,
                url,
                headers=self._headers(),
                json=json,
                params=params,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            logger.warning("Falha de rede AbacatePay: %s", type(exc).__name__)
            raise AbacatePayError("Falha de comunicação com a AbacatePay.") from exc

        try:
            body = resp.json()
        except ValueError:
            body = {"raw": resp.text[:500]}

        if resp.status_code >= 400 or (
            isinstance(body, dict) and body.get("success") is False
        ):
            erro = None
            if isinstance(body, dict):
                erro = body.get("error") or body.get("message")
            raise AbacatePayError(
                str(erro or f"Erro AbacatePay HTTP {resp.status_code}"),
                status_code=resp.status_code,
                payload=body,
            )

        if isinstance(body, dict) and "data" in body:
            return body["data"]
        return body

    def criar_cliente(
        self,
        *,
        email: str,
        name: str | None = None,
        tax_id: str | None = None,
        cellphone: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        payload: dict[str, Any] = {"email": email.strip().lower()}
        if name:
            payload["name"] = name
        if tax_id:
            payload["taxId"] = tax_id
        if cellphone:
            payload["cellphone"] = cellphone
        if metadata:
            payload["metadata"] = metadata
        return self._request("POST", "/customers/create", json=payload)

    def criar_produto_plus(self) -> dict:
        """Cria produto MONTHLY R$ 29,90 se ainda não existir no .env."""
        external_id = "studyhub-plus-mensal"
        return self._request(
            "POST",
            "/products/create",
            json={
                "externalId": external_id,
                "name": "StudyHub Plus",
                "description": "Caderno Digital, Assistente IA, Telegram e Responsáveis",
                "price": 2990,
                "currency": "BRL",
                "cycle": "MONTHLY",
            },
        )

    def criar_checkout_assinatura(
        self,
        *,
        product_id: str,
        customer_id: str | None,
        external_id: str,
        return_url: str,
        completion_url: str,
        methods: list[str] | None = None,
        metadata: dict | None = None,
    ) -> dict:
        payload: dict[str, Any] = {
            "items": [{"id": product_id, "quantity": 1}],
            "externalId": external_id,
            "returnUrl": return_url,
            "completionUrl": completion_url,
            "methods": methods
            or [
                m.strip().upper()
                for m in getattr(settings, "ABACATEPAY_METHODS", "CARD").split(",")
                if m.strip()
            ],
            "retryPolicy": {"maxRetry": 3, "retryEvery": 2},
        }
        if customer_id:
            payload["customerId"] = customer_id
        if metadata:
            payload["metadata"] = metadata
        return self._request("POST", "/subscriptions/create", json=payload)

    def obter_assinatura(self, subscription_id: str) -> dict:
        return self._request(
            "GET", "/subscriptions/get", params={"id": subscription_id}
        )

    def obter_checkout_assinatura(self, checkout_id: str) -> dict:
        return self._request(
            "GET",
            "/subscriptions/checkouts/get",
            params={"id": checkout_id},
        )

    def cancelar_assinatura(self, subscription_id: str) -> dict:
        return self._request(
            "POST",
            "/subscriptions/cancel",
            json={"id": subscription_id},
        )

    def listar_assinaturas(self, **params) -> Any:
        return self._request("GET", "/subscriptions/list", params=params or None)
