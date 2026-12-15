"""add 33 more Bouquet Bar bouquets from the shop's second set of photos

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-16

Data only. Adds 33 bouquets, rose boxes and teddy bouquets, each with the shop's own
photo (served by the storefront from apps/web/public/catalog/products). Names and
descriptions are generic on purpose: flower type and wrap colour only. Prices were set
against Lahore florists and the shop's own current prices.

It does nothing on a database without the bouquet-bar vendor and the Lahore city,
never touches a product whose slug already exists, and is safe to run twice.
After it runs the search index is stale until scripts/reindex_search.py runs
(start-api.sh does that on every start).
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

VENDOR = "bouquet-bar"
CITY = "lahore"
DELIVERY_FEE_PKR = 100_000  # Rs 1,000 in paisa, as on the shop's other Lahore products
LEAD_TIME_HOURS = 24
PAISA = 100

# (slug, name, price in whole rupees, category, occasions, description)
PRODUCTS: list[tuple[str, str, int, str, list[str], str]] = [
    ('happy-birthday-rose-box-with-heart-balloons', 'Happy Birthday Rose Box with Heart Balloons', 13000, 'combo-gifts', ['birthday'],
     'A box of red roses with Happy Birthday lettering and red heart balloons.'),
    ('rose-box-with-heart-balloons', 'Rose Box with Heart Balloons', 12000, 'combo-gifts', ['anniversary'],
     'A box of red roses with red heart balloons.'),
    ('red-rose-bouquet-black-polka-dot', 'Red Rose Bouquet (Black Polka Dot)', 8000, 'flowers', ['anniversary'],
     'A red rose bouquet in a black polka dot wrap.'),
    ('tall-pink-lily-bouquet', 'Tall Pink Lily Bouquet', 9000, 'flowers', ['birthday', 'anniversary', 'mothers-day', 'wedding'],
     'A tall pink flower bouquet in a pink heart-print wrap.'),
    ('heart-rose-box', 'Heart Rose Box', 9500, 'flowers', ['anniversary', 'wedding'],
     'Red roses arranged in a heart shape in a black box.'),
    ('sunflower-rose-bouquet-red', 'Sunflower & Rose Bouquet (Red)', 5500, 'flowers', ['birthday', 'anniversary', 'get-well-soon'],
     'A sunflower and red rose bouquet in a red wrap.'),
    ('pink-lily-rose-bouquet', 'Pink Lily & Rose Bouquet', 7000, 'flowers', ['birthday', 'anniversary', 'mothers-day'],
     'A pink lily and rose bouquet in a pink wrap.'),
    ('sunflower-teddy-bouquet', 'Sunflower & Teddy Bouquet', 4500, 'combo-gifts', ['birthday', 'get-well-soon'],
     'A sunflower bouquet with a teddy bear in a black wrap.'),
    ('red-lily-teddy-bouquet', 'Red Lily & Teddy Bouquet', 4500, 'combo-gifts', ['anniversary', 'birthday'],
     'A red flower bouquet with a teddy bear in a red and pink wrap.'),
    ('pink-lily-teddy-bouquet', 'Pink Lily & Teddy Bouquet', 4500, 'combo-gifts', ['birthday', 'mothers-day'],
     'A pink flower bouquet with a teddy bear in a pink and white wrap.'),
    ('rose-mixed-flower-bouquet-black', 'Rose & Mixed Flower Bouquet (Black)', 4000, 'flowers', ['birthday'],
     'A mixed flower bouquet with red roses in a black wrap.'),
    ('black-white-bouquet-newspaper-wrap', 'Black & White Bouquet (Newspaper Wrap)', 4500, 'flowers', ['birthday'],
     'A black and white flower bouquet in a newspaper-print wrap.'),
    ('mixed-rose-bouquet-pink', 'Mixed Rose Bouquet (Pink)', 6500, 'flowers', ['anniversary', 'birthday', 'mothers-day'],
     'A mixed rose bouquet in a pink wrap.'),
    ('blue-rose-bouquet', 'Blue Rose Bouquet', 4500, 'flowers', ['anniversary', 'birthday'],
     'A blue rose bouquet in a navy wrap.'),
    ('pink-lily-gladiolus-bouquet', 'Pink Lily & Gladiolus Bouquet', 7000, 'flowers', ['mothers-day', 'birthday', 'anniversary'],
     'A pink lily, rose and gladiolus bouquet in a pink wrap.'),
    ('round-mixed-rose-bouquet-black', 'Round Mixed Rose Bouquet (Black)', 9000, 'flowers', ['birthday', 'anniversary', 'mothers-day'],
     'A round bouquet of mixed roses and flowers in a black wrap.'),
    ('red-rose-bouquet-cream', 'Red Rose Bouquet (Cream)', 4500, 'flowers', ['anniversary'],
     'A red rose bouquet in a cream and maroon wrap.'),
    ('sunflower-bouquet-brown', 'Sunflower Bouquet (Brown)', 6000, 'flowers', ['birthday', 'get-well-soon'],
     'A sunflower bouquet in a brown wrap.'),
    ('white-rose-bouquet', 'White Rose Bouquet', 3500, 'flowers', ['wedding', 'get-well-soon'],
     'A white rose bouquet in a white and gold wrap.'),
    ('white-flower-bouquet-black', 'White Flower Bouquet (Black)', 5000, 'flowers', ['birthday', 'get-well-soon'],
     'A white flower bouquet in a black wrap.'),
    ('pink-rose-bouquet-white', 'Pink Rose Bouquet (White)', 5500, 'flowers', ['birthday', 'anniversary', 'mothers-day'],
     'A pink rose bouquet in a white and pink wrap.'),
    ('mixed-flower-bouquet-dusty-pink', 'Mixed Flower Bouquet (Dusty Pink)', 4500, 'flowers', ['birthday', 'mothers-day', 'get-well-soon'],
     'A mixed flower bouquet in a dusty pink wrap.'),
    ('large-red-rose-bouquet-black', 'Large Red Rose Bouquet (Black)', 8000, 'flowers', ['anniversary'],
     'A large red rose bouquet in a black wrap.'),
    ('red-white-flower-bouquet-black-cream', 'Red & White Flower Bouquet (Black & Cream)', 5500, 'flowers', ['anniversary', 'birthday'],
     'A red and white flower bouquet in a black and cream wrap.'),
    ('red-white-flower-bouquet-white-gold', 'Red & White Flower Bouquet (White & Gold)', 5500, 'flowers', ['anniversary', 'birthday'],
     'A red and white flower bouquet in a white and gold wrap.'),
    ('maroon-white-flower-bouquet-grey', 'Maroon & White Flower Bouquet (Grey)', 5000, 'flowers', ['sorry'],
     'A maroon and white flower bouquet in a grey wrap.'),
    ('maroon-white-flower-bouquet-red', 'Maroon & White Flower Bouquet (Red)', 5000, 'flowers', ['anniversary'],
     'A maroon and white flower bouquet in a red wrap.'),
    ('sunflower-rose-bouquet-black', 'Sunflower & Rose Bouquet (Black)', 6000, 'flowers', ['sorry'],
     'A sunflower and red rose bouquet in a black wrap.'),
    ('pink-white-flower-bouquet-pink-polka-dot', 'Pink & White Flower Bouquet (Pink Polka Dot)', 4500, 'flowers', ['birthday', 'mothers-day'],
     'A pink and white flower bouquet in a pink polka dot wrap.'),
    ('sunflower-bouquet-black', 'Sunflower Bouquet (Black)', 5500, 'flowers', ['birthday', 'anniversary'],
     'A sunflower bouquet in a black wrap.'),
    ('chocolate-rose-bouquet-black', 'Chocolate & Rose Bouquet (Black)', 6000, 'chocolates', ['anniversary', 'birthday'],
     'A red rose bouquet with chocolate bars in a black wrap.'),
    ('three-pink-roses', 'Three Pink Roses', 2000, 'flowers', ['birthday', 'mothers-day'],
     'Three pink roses tied with a ribbon.'),
    ('pink-rose-bouquet-pink-polka-dot', 'Pink Rose Bouquet (Pink Polka Dot)', 5500, 'flowers', ['birthday', 'anniversary', 'mothers-day'],
     'A pink rose bouquet in a pink polka dot wrap.'),
]


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    vendor_id = scalar("SELECT id FROM vendors WHERE slug = :s", s=VENDOR)
    city_id = scalar("SELECT id FROM cities WHERE slug = :s", s=CITY)
    if vendor_id is None or city_id is None:
        return

    for slug, name, rupees, category, occasions, description in PRODUCTS:
        if scalar("SELECT 1 FROM products WHERE slug = :s", s=slug) is not None:
            continue
        product_id = uuid.uuid4()
        db.execute(
            sa.text(
                "INSERT INTO products (id, vendor_id, category_id, name, slug, description, base_price_pkr, "
                "is_active, created_at, updated_at) VALUES (:id, :vendor, "
                "(SELECT id FROM categories WHERE slug = :category), :name, :slug, :description, :price, "
                "true, now(), now())"
            ),
            {
                "id": product_id, "vendor": vendor_id, "category": category, "name": name, "slug": slug,
                "description": description, "price": rupees * PAISA,
            },
        )
        db.execute(
            sa.text(
                "INSERT INTO product_categories (product_id, category_id) "
                "SELECT :product, id FROM categories WHERE slug = :category"
            ),
            {"product": product_id, "category": category},
        )
        db.execute(
            sa.text(
                "INSERT INTO product_images (id, product_id, url, alt_text, sort_order, is_primary) "
                "VALUES (:id, :product, :url, :alt, 0, true)"
            ),
            {"id": uuid.uuid4(), "product": product_id, "url": f"/catalog/products/{slug}.jpg", "alt": name},
        )
        db.execute(
            sa.text(
                "INSERT INTO product_cities (id, product_id, city_id, delivery_fee_pkr, lead_time_hours, "
                "is_available) VALUES (:id, :product, :city, :fee, :hours, true)"
            ),
            {
                "id": uuid.uuid4(), "product": product_id, "city": city_id,
                "fee": DELIVERY_FEE_PKR, "hours": LEAD_TIME_HOURS,
            },
        )
        for occasion in occasions:
            db.execute(
                sa.text(
                    "INSERT INTO product_occasions (product_id, occasion_id) "
                    "SELECT :product, id FROM occasions WHERE slug = :occasion"
                ),
                {"product": product_id, "occasion": occasion},
            )


def downgrade() -> None:
    # Data only, and the catalogue may have been edited since: leave it in place.
    pass
