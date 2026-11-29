"""Automatic cutouts for build-your-own items (ADR 0016).

Takes each builder item whose cutout is ``pending``, removes the background from
the product's main photo and stores the result as a transparent PNG. Only photos
in our own storage are read: the worker never fetches a URL someone typed in.

Background removal uses ``rembg``, installed only with the worker's ``cutout``
extra. Without it every pending item is marked ``failed`` and admins upload a
cutout by hand instead.
"""

import asyncio
import io
import uuid
from collections.abc import Callable

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations import s3_client
from app.models.bucket import BuilderComponent, CutoutSource, CutoutStatus
from app.repositories.bucket_repository import BuilderRepository

logger = structlog.get_logger()

BATCH = 5
# Small general-purpose model (about 4 MB): good enough for product photos on plain backgrounds.
MODEL = "u2netp"

Remover = Callable[[bytes], bytes]


def _load_remover() -> Remover | None:
    try:
        from rembg import (  # type: ignore[import-not-found, unused-ignore]
            new_session,
            remove,
        )
    except ImportError:
        return None
    session = new_session(MODEL)

    def _remove(data: bytes) -> bytes:
        out = remove(data, session=session)
        if isinstance(out, bytes):
            return out
        buf = io.BytesIO()
        out.save(buf, format="PNG")
        return buf.getvalue()

    return _remove


def _photo_url(component: BuilderComponent) -> str | None:
    images = component.component.images
    primary = next((img for img in images if img.is_primary), None)
    chosen = primary or (images[0] if images else None)
    return chosen.url if chosen else None


def _make(component_product_id: uuid.UUID, key: str, remover: Remover) -> str:
    cutout = remover(s3_client.download_sync(key))
    out_key = f"{s3_client.PRODUCT_IMAGE_PREFIX}{component_product_id}/cutout-{uuid.uuid4().hex}.png"
    return s3_client.upload_sync(out_key, cutout, "image/png")


async def generate_pending_cutouts(db: AsyncSession, remover: Remover | None = None) -> int:
    """Process one batch of pending cutouts; returns how many were made."""
    pending = await BuilderRepository(db).list_pending_cutouts(BATCH)
    if not pending:
        return 0
    remover = remover or await asyncio.to_thread(_load_remover)
    made = 0
    for component in pending:
        key = s3_client.product_image_key(_photo_url(component))
        if component.cutout_source == CutoutSource.MANUAL and component.cutout_url:
            # A hand-made cutout wins; nothing to do.
            component.cutout_status = CutoutStatus.READY
            continue
        if remover is None or key is None:
            component.cutout_status = CutoutStatus.FAILED
            await logger.awarning(
                "cutout_skipped",
                component_id=str(component.id),
                reason="rembg not installed" if remover is None else "photo is not in our storage",
            )
            continue
        try:
            component.cutout_url = await asyncio.to_thread(_make, component.component_product_id, key, remover)
        except Exception:  # noqa: BLE001 — one bad photo must not stop the batch
            component.cutout_status = CutoutStatus.FAILED
            await logger.aexception("cutout_failed", component_id=str(component.id))
            continue
        component.cutout_source = CutoutSource.AUTO
        component.cutout_status = CutoutStatus.READY
        made += 1
    await db.commit()
    return made
