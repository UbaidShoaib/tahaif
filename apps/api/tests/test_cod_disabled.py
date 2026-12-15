"""Cash on delivery switched off (COD_ENABLED=false, the production setting)."""
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.whatsapp import WhatsAppConversation
from app.services import whatsapp_bot_service
from tests.test_guest_checkout import _catalog, _guest_add, _place_body


@pytest.fixture
def cod_off(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(get_settings(), "cod_enabled", False)
    yield


async def test_checkout_refuses_cash_on_delivery(client: AsyncClient, db: AsyncSession, cod_off: None) -> None:
    product_id, city_id = await _catalog(db)
    token = (await _guest_add(client, product_id))["guest_token"]
    body = _place_body(city_id, contact_email="buyer@example.com", contact_phone="+923001234567")

    resp = await client.post("/api/v1/checkout/place", json=body, headers={"X-Cart-Token": token})

    assert resp.status_code == 400
    assert "Cash on delivery isn't available" in resp.json()["detail"]


async def test_checkout_defaults_to_bank_transfer(client: AsyncClient, db: AsyncSession, cod_off: None) -> None:
    product_id, city_id = await _catalog(db)
    token = (await _guest_add(client, product_id))["guest_token"]
    body = _place_body(city_id, contact_email="buyer@example.com", contact_phone="+923001234567")
    del body["payment_method"]

    resp = await client.post("/api/v1/checkout/place", json=body, headers={"X-Cart-Token": token})

    assert resp.status_code == 201, resp.text
    assert resp.json()["payment_method"] == "bank_transfer"


async def test_quote_refuses_cash_on_delivery_and_defaults_to_bank_transfer(
    client: AsyncClient, db: AsyncSession, cod_off: None
) -> None:
    product_id, city_id = await _catalog(db)
    headers = {"X-Cart-Token": (await _guest_add(client, product_id))["guest_token"]}

    refused = await client.post(
        "/api/v1/checkout/quote", params={"city_id": city_id, "payment_method": "cod"}, headers=headers
    )
    default = await client.post("/api/v1/checkout/quote", params={"city_id": city_id}, headers=headers)

    assert refused.status_code == 400
    assert default.status_code == 200, default.text


def test_whatsapp_bot_offers_only_bank_transfer(cod_off: None) -> None:
    conv = WhatsAppConversation(phone="+923001234567", data={}, updated_at=datetime.now(UTC))

    reply = whatsapp_bot_service._ask_payment(conv)

    assert "pay:cod" not in str(reply)
    assert "pay:bank_transfer" in str(reply)
