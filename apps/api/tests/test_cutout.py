"""Automatic cutouts for build-your-own items (ADR 0016)."""

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.bucket import BuilderComponent, BuilderKind
from app.models.catalog import Product, ProductImage
from app.workers.cutout_tasks import generate_pending_cutouts
from tests.test_cart import _make_city, _make_vendor


async def _pending(db: AsyncSession, photo_url: str | None, **fields: object) -> uuid.UUID:
    vendor = await _make_vendor(db, await _make_city(db))
    s = uuid.uuid4().hex[:6]
    base = Product(vendor_id=vendor.id, name="Base", slug=f"b-{s}", base_price_pkr=1, builder_kind=BuilderKind.HAMPER)
    item = Product(vendor_id=vendor.id, name="Item", slug=f"i-{s}", base_price_pkr=1)
    db.add_all([base, item])
    await db.flush()
    if photo_url:
        db.add(ProductImage(product_id=item.id, url=photo_url, is_primary=True, sort_order=0))
    component = BuilderComponent(
        builder_product_id=base.id, component_product_id=item.id, cutout_status="pending", **fields
    )
    db.add(component)
    await db.commit()
    return component.id


async def _reload(db: AsyncSession, component_id: uuid.UUID) -> BuilderComponent:
    db.expire_all()
    component = await db.get(BuilderComponent, component_id)
    assert component is not None
    return component


@pytest.mark.asyncio
async def test_cutout_is_made_from_a_photo_in_our_storage(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "s3_public_url", "https://cdn.test/media")
    ours = await _pending(db, "https://cdn.test/media/products/abc/photo.jpg")
    # Someone else's server is never fetched: that one needs a hand-made cutout.
    elsewhere = await _pending(db, "https://example.com/photo.jpg")
    manual = await _pending(db, "https://cdn.test/media/products/abc/p.jpg", cutout_url="https://x/c.png", cutout_source="manual")

    uploads: list[tuple[str, bytes, str]] = []

    def upload(key: str, data: bytes, content_type: str) -> str:
        uploads.append((key, data, content_type))
        return f"https://cdn.test/media/{key}"

    with (
        patch("app.integrations.s3_client.download_sync", return_value=b"photo") as download,
        patch("app.integrations.s3_client.upload_sync", side_effect=upload),
    ):
        made = await generate_pending_cutouts(db, remover=lambda data: b"cut:" + data)

    assert made == 1
    download.assert_called_once_with("products/abc/photo.jpg")
    [(key, data, content_type)] = uploads
    assert key.startswith("products/") and "/cutout-" in key and (data, content_type) == (b"cut:photo", "image/png")

    done = await _reload(db, ours)
    assert (done.cutout_status, done.cutout_source, done.cutout_url) == ("ready", "auto", f"https://cdn.test/media/{key}")
    assert (await _reload(db, elsewhere)).cutout_status == "failed"
    kept = await _reload(db, manual)
    assert (kept.cutout_status, kept.cutout_url) == ("ready", "https://x/c.png")


@pytest.mark.asyncio
async def test_without_rembg_pending_items_fail_so_admins_upload_by_hand(
    db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "s3_public_url", "https://cdn.test/media")
    component = await _pending(db, "https://cdn.test/media/products/abc/photo.jpg")
    with patch("app.workers.cutout_tasks._load_remover", return_value=None):
        assert await generate_pending_cutouts(db) == 0
    assert (await _reload(db, component)).cutout_status == "failed"
