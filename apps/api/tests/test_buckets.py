"""Custom buckets (ADR 0014): building, limits, pricing and checkout into the cart."""

import uuid
from dataclasses import dataclass
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bucket import BuilderComponent, BuilderKind, ComponentRole
from app.models.catalog import Product, ProductCity, Vendor
from tests.test_cart import _login, _make_city, _make_user, _make_vendor
from tests.test_guest_checkout import _place_body


@dataclass(frozen=True)
class _Ref:
    """Plain ids/slugs: the client fixture expires ORM objects after each request."""

    id: uuid.UUID
    slug: str
    city_id: uuid.UUID | None = None


async def _make_builder(db: AsyncSession, max_items: int = 5) -> tuple[_Ref, _Ref, _Ref]:
    """A bouquet base (PKR 500) with roses (PKR 250, max 3) and lilies (PKR 350)."""
    city = await _make_city(db)
    vendor = await _make_vendor(db, city)
    s = uuid.uuid4().hex[:6]
    base = Product(
        vendor_id=vendor.id, name="Build a Bouquet", slug=f"byo-{s}", base_price_pkr=50000,
        builder_kind=BuilderKind.BOUQUET, builder_min_items=2, builder_max_items=max_items,
    )
    rose = Product(vendor_id=vendor.id, name="Rose", slug=f"rose-{s}", base_price_pkr=25000)
    lily = Product(vendor_id=vendor.id, name="Lily", slug=f"lily-{s}", base_price_pkr=35000)
    db.add_all([base, rose, lily])
    await db.flush()
    db.add_all([
        BuilderComponent(builder_product_id=base.id, component_product_id=rose.id, role=ComponentRole.STEM, max_qty=3),
        BuilderComponent(builder_product_id=base.id, component_product_id=lily.id, role=ComponentRole.STEM, max_qty=5),
    ])
    db.add(ProductCity(product_id=base.id, city_id=city.id, delivery_fee_pkr=25000))
    await db.commit()
    base_ref = _Ref(base.id, base.slug, city.id)
    rose_ref, lily_ref = (_Ref(p.id, p.slug) for p in (rose, lily))
    return base_ref, rose_ref, lily_ref


async def _start(client: AsyncClient, base: _Ref, headers: dict[str, str] | None = None) -> tuple[str, str]:
    resp = await client.post("/api/v1/buckets", json={"builder_slug": base.slug}, headers=headers or {})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    return body["id"], body["share_token"]


async def _edit(client: AsyncClient, bucket_id: str, token: str, edit: dict[str, object]):  # type: ignore[no-untyped-def]
    return await client.post(f"/api/v1/buckets/{bucket_id}/edits?t={token}", json={"edit": edit})


@pytest.mark.asyncio
async def test_builder_lists_components(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, lily = await _make_builder(db)
    resp = await client.get(f"/api/v1/builders/{base.slug}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["kind"] == "bouquet"
    assert {c["product_id"] for c in body["components"]} == {str(rose.id), str(lily.id)}
    # The shop's name travels with the builder: a deal shows it on the sign behind its counter.
    vendor_name = (
        await db.execute(select(Vendor.name).join(Product, Product.vendor_id == Vendor.id).where(Product.id == base.id))
    ).scalar_one()
    assert body["shop_name"] == vendor_name


@pytest.mark.asyncio
async def test_edits_update_pieces_and_server_side_total(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, lily = await _make_builder(db)
    bucket_id, token = await _start(client, base)

    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 2, "x": 0.3, "y": 0.4})
    assert resp.status_code == 200, resp.text
    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(lily.id)})
    body = resp.json()
    assert body["version"] == 2
    assert body["item_count"] == 3
    assert body["total_pkr"] == 50000 + 2 * 25000 + 35000

    key = body["pieces"][0]["key"]
    body = (await _edit(client, bucket_id, token, {"op": "move", "key": key, "x": 0.9, "y": 0.1, "rotation": 15})).json()
    assert (body["pieces"][0]["x"], body["pieces"][0]["rotation"]) == (0.9, 15)

    body = (await _edit(client, bucket_id, token, {"op": "remove", "key": key})).json()
    assert body["item_count"] == 1 and body["version"] == 4
    # The token is never echoed after creation.
    assert body["share_token"] is None


@pytest.mark.asyncio
async def test_limits_are_enforced(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, lily = await _make_builder(db, max_items=4)
    bucket_id, token = await _start(client, base)

    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 4})
    assert resp.status_code == 409  # rose max_qty is 3

    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(lily.id), "qty": 3})
    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 2})
    assert resp.status_code == 409  # bucket holds at most 4

    stranger = await _make_vendor(db, await _make_city(db))
    other = Product(vendor_id=stranger.id, name="Other", slug=f"o-{uuid.uuid4().hex[:6]}", base_price_pkr=1)
    db.add(other)
    await db.commit()
    other_id = other.id
    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(other_id)})
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_edit_on_removed_piece_conflicts(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, _ = await _make_builder(db)
    bucket_id, token = await _start(client, base)
    key = (await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id)})).json()["pieces"][0]["key"]
    await _edit(client, bucket_id, token, {"op": "remove", "key": key})
    resp = await _edit(client, bucket_id, token, {"op": "move", "key": key, "x": 0.1, "y": 0.1})
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_wrong_token_is_not_found(client: AsyncClient, db: AsyncSession) -> None:
    base, _, _ = await _make_builder(db)
    bucket_id, _ = await _start(client, base)
    resp = await client.get(f"/api/v1/buckets/{bucket_id}?t={'x' * 32}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_add_to_cart_prices_line_and_locks_bucket(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, lily = await _make_builder(db)
    bucket_id, token = await _start(client, base)

    resp = await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")
    assert resp.status_code == 409  # min 2 items

    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 2})
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(lily.id)})
    resp = await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")
    assert resp.status_code == 201, resp.text
    cart = resp.json()
    assert cart["guest_token"]
    [line] = cart["items"]
    assert line["product_id"] == str(base.id)
    assert line["line_total_pkr"] == 50000 + 2 * 25000 + 35000
    # The buyer sees what the line holds, not just the builder's name.
    assert sorted(line["bucket_contents"]) == ["1 × Lily", "2 × Rose"]

    # Locked once it's in a cart.
    resp = await _edit(client, bucket_id, token, {"op": "clear"})
    assert resp.status_code == 409

    # A second bucket from the same base is its own cart line, not merged.
    second_id, second_token = await _start(client, base)
    await _edit(client, second_id, second_token, {"op": "add", "component_id": str(lily.id), "qty": 2})
    resp = await client.post(
        f"/api/v1/buckets/{second_id}/cart?t={second_token}", headers={"X-Cart-Token": cart["guest_token"]}
    )
    assert len(resp.json()["items"]) == 2


@pytest.mark.asyncio
async def test_only_signed_in_owner_can_check_out(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, _ = await _make_builder(db)
    owner = await _make_user(db)
    await db.commit()
    email = owner.email
    auth = {"Authorization": f"Bearer {await _login(client, email)}"}
    bucket_id, token = await _start(client, base, headers=auth)
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 2})

    resp = await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")
    assert resp.status_code == 403
    resp = await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}", headers=auth)
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_checkout_keeps_bucket_price_and_contents(client: AsyncClient, db: AsyncSession) -> None:
    base, rose, lily = await _make_builder(db)
    bucket_id, token = await _start(client, base)
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 3})
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(lily.id)})
    cart = (await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")).json()

    with patch("app.workers.notification_tasks.enqueue_order_confirmation", new_callable=AsyncMock):
        resp = await client.post(
            "/api/v1/checkout/place",
            json=_place_body(str(base.city_id), contact_email="b@example.com", contact_phone="+447700900123"),
            headers={"X-Cart-Token": cart["guest_token"], "Idempotency-Key": str(uuid.uuid4())},
        )
    assert resp.status_code == 201, resp.text
    order = resp.json()
    assert order["subtotal_pkr"] == 50000 + 3 * 25000 + 35000
    [item] = order["items"]
    assert item["bucket_contents"] == ["3 × Rose", "1 × Lily"]


# ── Slots and deals (ADR 0016) ───────────────────────────────────────────────

async def _make_deal(db: AsyncSession) -> tuple[_Ref, dict[str, _Ref], dict[str, uuid.UUID]]:
    """A hamper (PKR 800) with a large, a medium and two small places.

    The large place comes with a teddy (locked: part of the deal); the medium one
    starts with a candle the buyer may swap out. Chocolates are small.
    """
    from app.models.bucket import BuilderSlot

    city = await _make_city(db)
    vendor = await _make_vendor(db, city)
    s = uuid.uuid4().hex[:6]
    base = Product(
        vendor_id=vendor.id, name="Deal Hamper", slug=f"deal-{s}", base_price_pkr=80000,
        builder_kind=BuilderKind.HAMPER, builder_min_items=1, builder_max_items=None,
    )
    teddy = Product(vendor_id=vendor.id, name="Teddy", slug=f"teddy-{s}", base_price_pkr=90000)
    candle = Product(vendor_id=vendor.id, name="Candle", slug=f"candle-{s}", base_price_pkr=40000)
    choc = Product(vendor_id=vendor.id, name="Chocolate", slug=f"choc-{s}", base_price_pkr=20000)
    db.add_all([base, teddy, candle, choc])
    await db.flush()
    db.add_all([
        BuilderComponent(builder_product_id=base.id, component_product_id=teddy.id, size="l", max_qty=5),
        BuilderComponent(builder_product_id=base.id, component_product_id=candle.id, size="m", max_qty=5),
        BuilderComponent(builder_product_id=base.id, component_product_id=choc.id, size="s", max_qty=5),
    ])
    slots = {
        "large": BuilderSlot(
            builder_product_id=base.id, label="Back", x=0.5, y=0.4, size="l", z=1, sort_order=0,
            preset_component_id=teddy.id, preset_locked=True,
        ),
        "medium": BuilderSlot(
            builder_product_id=base.id, label="Middle", x=0.3, y=0.6, size="m", z=2, sort_order=1,
            preset_component_id=candle.id,
        ),
        "small_a": BuilderSlot(builder_product_id=base.id, label="Front left", x=0.3, y=0.8, size="s", z=3, sort_order=2),
        "small_b": BuilderSlot(builder_product_id=base.id, label="Front right", x=0.7, y=0.8, size="s", z=3, sort_order=3),
    }
    db.add_all(slots.values())
    db.add(ProductCity(product_id=base.id, city_id=city.id, delivery_fee_pkr=25000))
    await db.commit()
    items = {"teddy": _Ref(teddy.id, teddy.slug), "candle": _Ref(candle.id, candle.slug), "choc": _Ref(choc.id, choc.slug)}
    return _Ref(base.id, base.slug, city.id), items, {k: v.id for k, v in slots.items()}


def _by_name(body: dict, name: str) -> list[dict]:  # type: ignore[type-arg]
    return [p for p in body["pieces"] if p["name"] == name]


@pytest.mark.asyncio
async def test_deal_starts_with_presets_and_included_items_are_free(client: AsyncClient, db: AsyncSession) -> None:
    base, _, slots = await _make_deal(db)
    bucket_id, token = await _start(client, base)
    body = (await client.get(f"/api/v1/buckets/{bucket_id}?t={token}")).json()

    assert len(body["builder"]["slots"]) == 4
    assert (body["slots_total"], body["slots_free"]) == (4, 2)
    [teddy] = _by_name(body, "Teddy")
    [candle] = _by_name(body, "Candle")
    assert (teddy["locked"], teddy["unit_price_pkr"], teddy["slot_id"]) == (True, 0, str(slots["large"]))
    assert (teddy["x"], teddy["y"], teddy["size"]) == (0.5, 0.4, "l")
    assert (candle["locked"], candle["unit_price_pkr"]) == (False, 40000)
    # The teddy is covered by the deal price; the suggested candle is paid for.
    assert body["total_pkr"] == 80000 + 40000


@pytest.mark.asyncio
async def test_items_go_in_places_that_fit_until_the_bucket_is_full(client: AsyncClient, db: AsyncSession) -> None:
    base, items, slots = await _make_deal(db)
    bucket_id, token = await _start(client, base)

    # No slot named: the snuggest free one is used.
    body = (await _edit(client, bucket_id, token, {"op": "add", "component_id": str(items["choc"].id)})).json()
    assert _by_name(body, "Chocolate")[0]["slot_id"] == str(slots["small_a"])

    # A medium item doesn't fit a small place, and the large one is taken.
    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(items["candle"].id)})
    assert resp.status_code == 409 and "No place left" in resp.json()["detail"]
    resp = await _edit(
        client, bucket_id, token,
        {"op": "add", "component_id": str(items["candle"].id), "slot_id": str(slots["small_b"])},
    )
    assert resp.status_code == 409 and "doesn't fit" in resp.json()["detail"]

    body = (await _edit(
        client, bucket_id, token,
        {"op": "add", "component_id": str(items["choc"].id), "slot_id": str(slots["small_b"])},
    )).json()
    assert body["slots_free"] == 0
    resp = await _edit(client, bucket_id, token, {"op": "add", "component_id": str(items["choc"].id)})
    assert resp.status_code == 409

    # Quantities don't exist here: one item, one place.
    key = _by_name(body, "Chocolate")[0]["key"]
    assert (await _edit(client, bucket_id, token, {"op": "set_qty", "key": key, "qty": 2})).status_code == 409


@pytest.mark.asyncio
async def test_swapping_takes_the_place_of_what_is_there(client: AsyncClient, db: AsyncSession) -> None:
    base, items, slots = await _make_deal(db)
    bucket_id, token = await _start(client, base)
    choc = {"op": "add", "component_id": str(items["choc"].id)}

    # While a place that fits is free, a swap is a plain add: nothing is pushed out.
    body = (await _edit(client, bucket_id, token, {**choc, "replace": True})).json()
    assert sorted(p["name"] for p in body["pieces"]) == ["Candle", "Chocolate", "Teddy"]
    body = (await _edit(client, bucket_id, token, choc)).json()
    assert body["slots_free"] == 0

    # Full: the snuggest place that fits gives way, here the first small one.
    first = next(p["key"] for p in body["pieces"] if p["slot_id"] == str(slots["small_a"]))
    body = (await _edit(client, bucket_id, token, {**choc, "replace": True})).json()
    assert len(_by_name(body, "Chocolate")) == 2 and body["slots_free"] == 0
    assert first not in {p["key"] for p in body["pieces"]}

    # A named place: the candle makes way for a chocolate, and the total follows.
    body = (await _edit(client, bucket_id, token, {**choc, "slot_id": str(slots["medium"]), "replace": True})).json()
    assert _by_name(body, "Candle") == [] and len(_by_name(body, "Chocolate")) == 3
    assert body["total_pkr"] == 80000 + 3 * 20000

    # What comes with the deal is never pushed out, and a swap still has to fit.
    resp = await _edit(client, bucket_id, token, {**choc, "slot_id": str(slots["large"]), "replace": True})
    assert resp.status_code == 409 and "taken" in resp.json()["detail"]
    resp = await _edit(
        client, bucket_id, token,
        {"op": "add", "component_id": str(items["candle"].id), "slot_id": str(slots["small_a"]), "replace": True},
    )
    assert resp.status_code == 409 and "doesn't fit" in resp.json()["detail"]
    after = (await client.get(f"/api/v1/buckets/{bucket_id}?t={token}")).json()
    assert len(after["pieces"]) == 4


@pytest.mark.asyncio
async def test_moving_and_removing_respects_locks_and_occupancy(client: AsyncClient, db: AsyncSession) -> None:
    base, items, slots = await _make_deal(db)
    bucket_id, token = await _start(client, base)
    body = (await _edit(client, bucket_id, token, {"op": "add", "component_id": str(items["choc"].id)})).json()
    teddy, candle, choc = (_by_name(body, n)[0]["key"] for n in ("Teddy", "Candle", "Chocolate"))

    # The included teddy stays put.
    assert (await _edit(client, bucket_id, token, {"op": "remove", "key": teddy})).status_code == 409
    resp = await _edit(client, bucket_id, token, {"op": "move", "key": teddy, "slot_id": str(slots["small_b"])})
    assert resp.status_code == 409

    # A chocolate can hop to the other small place, but not onto the candle.
    body = (await _edit(client, bucket_id, token, {"op": "move", "key": choc, "slot_id": str(slots["small_b"])})).json()
    moved = _by_name(body, "Chocolate")[0]
    assert (moved["slot_id"], moved["x"]) == (str(slots["small_b"]), 0.7)
    resp = await _edit(client, bucket_id, token, {"op": "move", "key": choc, "slot_id": str(slots["medium"])})
    assert resp.status_code == 409 and "taken" in resp.json()["detail"]

    # The suggested candle can go, freeing a place a chocolate also fits in.
    body = (await _edit(client, bucket_id, token, {"op": "remove", "key": candle})).json()
    assert body["slots_free"] == 2
    body = (await _edit(client, bucket_id, token, {"op": "move", "key": choc, "slot_id": str(slots["medium"])})).json()
    assert _by_name(body, "Chocolate")[0]["slot_id"] == str(slots["medium"])

    # Clear puts the deal back as it started.
    body = (await _edit(client, bucket_id, token, {"op": "clear"})).json()
    assert sorted(p["name"] for p in body["pieces"]) == ["Candle", "Teddy"]


@pytest.mark.asyncio
async def test_deal_checkout_keeps_the_layout_for_the_shop(client: AsyncClient, db: AsyncSession) -> None:
    base, items, _ = await _make_deal(db)
    bucket_id, token = await _start(client, base)
    candle = _by_name((await client.get(f"/api/v1/buckets/{bucket_id}?t={token}")).json(), "Candle")[0]["key"]
    await _edit(client, bucket_id, token, {"op": "remove", "key": candle})

    # Only the included teddy is left: the buyer still has to choose something.
    assert (await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")).status_code == 409

    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(items["choc"].id), "qty": 2})
    cart = (await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")).json()
    assert cart["items"][0]["line_total_pkr"] == 80000 + 2 * 20000

    with patch("app.workers.notification_tasks.enqueue_order_confirmation", new_callable=AsyncMock):
        resp = await client.post(
            "/api/v1/checkout/place",
            json=_place_body(str(base.city_id), contact_email="b@example.com", contact_phone="+447700900123"),
            headers={"X-Cart-Token": cart["guest_token"], "Idempotency-Key": str(uuid.uuid4())},
        )
    assert resp.status_code == 201, resp.text
    [item] = resp.json()["items"]
    assert item["bucket_contents"] == ["1 × Teddy (included)", "2 × Chocolate"]
    layout = item["bucket_layout"]["pieces"]
    assert [(p["slot_label"], p["name"], p["included"]) for p in layout] == [
        ("Back", "Teddy", True), ("Front left", "Chocolate", False), ("Front right", "Chocolate", False),
    ]


@pytest.mark.asyncio
async def test_pieces_placed_before_slots_existed_are_settled(client: AsyncClient, db: AsyncSession) -> None:
    from app.models.bucket import BuilderSlot

    base, rose, lily = await _make_builder(db)
    bucket_id, token = await _start(client, base)
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(rose.id), "qty": 2})
    await _edit(client, bucket_id, token, {"op": "add", "component_id": str(lily.id)})

    # The admin now gives the bouquet two places: two stems find a home, one is left over.
    db.add_all([
        BuilderSlot(builder_product_id=base.id, label="Left", x=0.3, y=0.5, size="m", sort_order=0),
        BuilderSlot(builder_product_id=base.id, label="Right", x=0.7, y=0.5, size="m", sort_order=1),
    ])
    await db.commit()

    body = (await client.get(f"/api/v1/buckets/{bucket_id}?t={token}")).json()
    assert [p["qty"] for p in body["pieces"]] == [1, 1, 1]
    loose = [p for p in body["pieces"] if p["slot_id"] is None]
    assert [p["name"] for p in loose] == ["Lily"]
    resp = await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")
    assert resp.status_code == 409 and "no longer fit" in resp.json()["detail"]

    await _edit(client, bucket_id, token, {"op": "remove", "key": loose[0]["key"]})
    assert (await client.post(f"/api/v1/buckets/{bucket_id}/cart?t={token}")).status_code == 201
