"""give the sample build-your-own bouquet its places and flower artwork

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-02

Data only, like 0025. The sample bouquet gets a fan of twelve stem places, three
places for greenery behind them, one for a ribbon and one holding the kraft wrap,
which is included (the built-in wrap drawing is already kraft paper). The ribbon and
the wrap tag use layers above 1100 so they sit in front of the wrap. It does nothing
where the sample bouquet is absent or already has places, and never replaces a cutout
an item already has.
"""

import json
import uuid

import sqlalchemy as sa

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

BUILDER_SLUG = "sample-build-your-own-bouquet"
WRAP = "SAMPLE Kraft Paper Wrap"


def _fan(x: float) -> float:
    """Flowers lean outwards from the middle of the bouquet."""
    return round((x - 0.5) * 60, 1)


def _row(name: str, points: list[tuple[float, float]], z: int, role: str) -> list[tuple[str, float, float, str, int, float, str]]:
    return [(f"{name} {i + 1}", x, y, "m", z, _fan(x), role) for i, (x, y) in enumerate(points)]


# (label, x, y, size, z, rotation, role): where an item stands, back row first.
SLOTS = [
    *_row("Greenery", [(0.2, 0.36), (0.5, 0.3), (0.8, 0.36)], 1, "filler"),
    *_row("Back", [(0.27, 0.42), (0.42, 0.42), (0.58, 0.42), (0.73, 0.42)], 2, "stem"),
    *_row("Middle", [(0.2, 0.5), (0.35, 0.53), (0.5, 0.54), (0.65, 0.53), (0.8, 0.5)], 4, "stem"),
    *_row("Front", [(0.38, 0.63), (0.5, 0.65), (0.62, 0.63)], 6, "stem"),
    ("Ribbon", 0.5, 0.94, "m", 1150, 0.0, "ribbon"),
    ("Wrap", 0.7, 0.93, "s", 1151, 12.0, "wrap"),
]

# Item name -> (size, cutout).
ITEMS = {
    "SAMPLE Red Rose (stem)": ("s", "/builder/rose.svg"),
    "SAMPLE White Lily (stem)": ("m", "/builder/lily.svg"),
    "SAMPLE Tulip (stem)": ("s", "/builder/tulip.svg"),
    "SAMPLE Baby's Breath": ("m", "/builder/babys-breath.svg"),
    WRAP: ("s", "/builder/kraft-tag.svg"),
    "SAMPLE Satin Ribbon": ("m", "/builder/satin-bow.svg"),
}


def upgrade() -> None:
    db = op.get_bind()
    builder_id = db.execute(
        sa.text("SELECT id FROM products WHERE slug = :slug AND builder_kind IS NOT NULL"), {"slug": BUILDER_SLUG}
    ).scalar()
    if builder_id is None:
        return
    if db.execute(
        sa.text("SELECT 1 FROM builder_slots WHERE builder_product_id = :id LIMIT 1"), {"id": builder_id}
    ).first():
        return

    for name, (size, cutout) in ITEMS.items():
        db.execute(
            sa.text(
                "UPDATE builder_components c SET size = :size, cutout_url = :cutout, "
                "cutout_source = 'manual', cutout_status = 'ready' "
                "FROM products p WHERE p.id = c.component_product_id "
                "AND c.builder_product_id = :id AND p.name = :name AND c.cutout_url IS NULL"
            ),
            {"size": size, "cutout": cutout, "id": builder_id, "name": name},
        )
    wrap_id = db.execute(
        sa.text(
            "SELECT c.component_product_id FROM builder_components c "
            "JOIN products p ON p.id = c.component_product_id "
            "WHERE c.builder_product_id = :id AND p.name = :name AND c.is_active AND c.role = 'wrap'"
        ),
        {"id": builder_id, "name": WRAP},
    ).scalar()
    for order, (label, x, y, size, z, rotation, role) in enumerate(SLOTS):
        preset = wrap_id if role == "wrap" else None
        db.execute(
            sa.text(
                "INSERT INTO builder_slots (id, builder_product_id, label, x, y, size, z, rotation, "
                "accepts_roles, preset_component_id, preset_locked, sort_order) "
                "VALUES (:slot_id, :id, :label, :x, :y, :size, :z, :rotation, "
                "CAST(:roles AS JSONB), :preset, :locked, :order)"
            ),
            {
                "slot_id": uuid.uuid4(), "id": builder_id, "label": label, "x": x, "y": y, "size": size,
                "z": z, "rotation": rotation, "roles": json.dumps([role]), "preset": preset,
                "locked": preset is not None, "order": order,
            },
        )


def downgrade() -> None:
    # Data only, and the layout may have been edited since: leave it in place.
    pass
