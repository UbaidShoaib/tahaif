"""load Bouquet Bar's first real catalogue and hide the SAMPLE products

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-02

Data only. Adds the 32 products the shop priced in its product sheet, each with its
own photo (served by the storefront from apps/web/public/catalog/products), and
switches off every "SAMPLE ..." product, including the two sample builders and their
items. Nothing is deleted: products are hidden with is_active, as the catalogue rules
require, so the sample builders and their layouts can be switched back on later.

It does nothing on a database without the bouquet-bar vendor and the Lahore city,
never touches a product whose slug already exists, and is safe to run twice.
After it runs the search index is stale until scripts/reindex_search.py runs
(start-api.sh does that on every start).
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

VENDOR = "bouquet-bar"
CITY = "lahore"
DELIVERY_FEE_PKR = 100_000  # Rs 1,000 in paisa, as on the shop's existing Lahore products
LEAD_TIME_HOURS = 24
PAISA = 100

NEW_CATEGORIES = [("cash-bouquets", "Cash Bouquets", 14)]
NEW_OCCASIONS = [("sorry", "Sorry"), ("get-well-soon", "Get Well Soon")]
EID = ["eid-ul-fitr", "eid-ul-azha"]

# (slug, name, price in whole rupees, category, occasions, description)
PRODUCTS: list[tuple[str, str, int, str, list[str], str]] = [
    ("happy-birthday-balloon-box-pink", "Happy Birthday Balloon Box (Pink)", 7000, "combo-gifts", ["birthday"],
     'A clear "Happy Birthday" balloon rising from a pink hat box filled with pink roses, a soft toy and chocolates.'),
    ("sorry-balloon-box-black-gold", "Sorry Balloon Box (Black & Gold)", 7000, "combo-gifts", ["sorry"],
     'A "Sorry" balloon with gold balloons inside, over a black hat box of sunflowers with two teddy bears.'),
    ("get-well-soon-balloon-box-purple", "Get Well Soon Balloon Box (Purple)", 7000, "combo-gifts", ["get-well-soon"],
     'A purple "Get Well Soon" balloon over a white hat box with dark roses, a soft toy and chocolates.'),
    ("congratulations-balloon-box-blue", "Congratulations Balloon Box (Blue)", 7000, "combo-gifts", [],
     'A "Congratulations" balloon with blue balloons inside, over a white hat box with blue flowers, '
     "a penguin soft toy and chocolates."),
    ("balloon-tower-flower-box", "Balloon Tower Flower Box", 7000, "flowers", ["birthday", "anniversary"],
     "A white hat box of peach and pink roses topped with a tower of pink and white balloons."),
    ("chocolate-bouquet-red", "Chocolate Bouquet (Red)", 7000, "chocolates", ["birthday", "anniversary"],
     "A bouquet of chocolate bars with white filler flowers in a deep red wrap."),
    ("cash-bouquet", "Cash Bouquet", 9000, "cash-bouquets", ["birthday", "anniversary", *EID],
     "A large hand-folded cash bouquet in pink with a dark red rose centre. Made with fresh notes: "
     "Rs 5,000 in cash plus Rs 4,000 making charges."),
    ("chocolate-rose-bouquet-cream", "Chocolate & Rose Bouquet (Cream)", 3500, "chocolates", ["birthday"],
     "Chocolate bars and red roses with baby's breath in a cream wrap."),
    ("imported-rose-bouquet", "Imported Rose Bouquet", 6000, "flowers", ["birthday", "anniversary", "mothers-day"],
     "Pink-edged and white roses with baby's breath in a pink wrap, with a greeting card."),
    ("sunflower-mixed-flower-bouquet", "Sunflower & Mixed Flower Bouquet", 6000, "flowers", EID,
     "A sunflower, a pink rose, chrysanthemums and daisies in a cream wrap."),
    ("chocolate-gerbera-bouquet-lilac", "Chocolate & Gerbera Bouquet (Lilac)", 10000, "chocolates", ["birthday"],
     "White gerberas, tuberose and chocolate bars in a lilac wrap with a birthday card."),
    ("red-pink-rose-bouquet", "Red & Pink Rose Bouquet", 12000, "flowers", ["anniversary", "wedding"],
     "Red, pink and cream roses in a sparkly pink net wrap."),
    ("welcome-flower-tray", "Welcome Flower Tray", 15000, "flowers", ["wedding"],
     'White and pink gerberas, chrysanthemums and lisianthus in a wooden tray with a ribbon and a "Welcome" card.'),
    ("chocolate-teddy-hamper-red", "Chocolate & Teddy Hamper (Red)", 18000, "combo-gifts", ["birthday", "anniversary"],
     "A large red hamper with a teddy bear, a Ferrero box, chocolates, snacks and two heart balloons."),
    ("blue-penguin-gift-hamper", "Blue Penguin Gift Hamper", 20000, "combo-gifts", ["birthday"],
     "A blue-themed hamper with a penguin soft toy, wrapped gifts and blue flowers."),
    ("pink-birthday-deal", "Pink Birthday Deal: Balloon Box, Cake & Hearts", 8000, "combo-gifts", ["birthday"],
     'A "Happy Birthday" balloon box of peach roses, a cake in a gift box and three pink heart balloons.'),
    ("pink-treat-deal", "Pink Treat Deal: Rose Bouquet, Snack Bouquet & Cake", 8000, "combo-gifts", ["birthday"],
     "A peach rose bouquet, a chocolate and snack bouquet, a cake in a gift box and pink heart balloons."),
    ("pink-lily-deal", "Pink Lily Deal: Bouquet, Cake & Balloons", 15000, "combo-gifts", ["birthday", "anniversary"],
     "A pink bouquet of lilies, roses and gladioli, a cake in a clear box, confetti balloons and pink hearts."),
    ("pink-birthday-deal-with-teddy", "Pink Birthday Deal with Teddy", 25000, "combo-gifts", ["birthday"],
     "A birthday balloon box, a pink lily bouquet, a pink teddy, a cake and confetti and heart balloons."),
    ("grand-pink-deal", "Grand Pink Deal: 100 Roses, Teddy, Cake & Balloons", 30000, "combo-gifts",
     ["birthday", "anniversary"],
     "A very large peach rose bouquet, a pink teddy, a cake, a treat tray and pink balloons."),
    ("red-black-deal", "Red & Black Deal: Rose Box, Cake & Balloon Tower", 12000, "combo-gifts",
     ["anniversary", "birthday"],
     "A black hat box of red roses topped with a red and black balloon tower, and a cake in a black gift box."),
    ("red-romance-deal", "Red Romance Deal: Roses, Chocolate Basket & Cake", 9000, "combo-gifts",
     ["anniversary", "birthday"],
     "A red rose bouquet in black wrap, a chocolate basket, a cake in a gift box and red heart balloons."),
    ("love-deal", "Love Deal: Red Rose Bouquet, Cake & Balloons", 7000, "combo-gifts", ["anniversary"],
     "A red rose bouquet in black wrap with a 'Love' topper, a cake in a gift box and black and silver balloons."),
    ("black-love-deal", "Black Love Deal: Balloon Box, Cake & Hearts", 8000, "combo-gifts", ["anniversary"],
     "A black balloon box of red roses, a cake in a black gift box and black heart balloons."),
    ("black-white-birthday-deal", "Black & White Birthday Deal", 18000, "combo-gifts", ["birthday"],
     "A white rose bouquet in black wrap, a gift basket, a cake and black, white and silver balloons."),
    ("black-silver-gift-deal", "Black & Silver Gift Deal", 30000, "combo-gifts", ["birthday", "anniversary"],
     "A chocolate bouquet, a newspaper-wrap bouquet, a flower box, a cake, a gift set and black and silver "
     "heart balloons."),
    ("pink-black-deal", "Pink & Black Deal: Snack Hamper, Teddy, Cake & Balloon Arch", 30000, "combo-gifts",
     ["birthday"],
     "A snack hamper, a pink teddy on a tray with a small cake, a rose box and a pink and black balloon arch."),
    ("sunflower-deal", "Sunflower Deal: Chocolate Bouquet, Flower Box & Balloons", 45000, "combo-gifts", ["birthday"],
     "A large chocolate bouquet with a teddy and sunflowers, a sunflower box with grey balloons and a boxed gift set."),
    ("soft-toy-bouquet-balloon-ring-deal", "Soft Toy Bouquet & Balloon Ring Deal", 38000, "combo-gifts", ["birthday"],
     "A bouquet made of small soft toys, a pink and white balloon ring with a gift tray and heart balloons."),
    ("grand-red-deal", "Grand Red Deal: Giant Teddy, Hamper, 100 Roses & Balloons", 30000, "combo-gifts",
     ["anniversary"],
     "A giant red teddy, a chocolate hamper, a large red rose bouquet and red heart balloons."),
    ("black-silver-deal", "Black & Silver Deal: Rose Box, Cake, Teddy & Balloons", 15000, "combo-gifts",
     ["birthday", "anniversary"],
     "A black balloon box of white roses, a cake in a gift box, a teddy and black and silver balloons."),
    ("pink-deal", "Pink Deal: Bouquet, Two Cakes & Balloons", 12000, "combo-gifts", ["birthday"],
     "A pink rose bouquet, two cakes in gift boxes and pink heart and round balloons."),
]


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    vendor_id = scalar("SELECT id FROM vendors WHERE slug = :s", s=VENDOR)
    city_id = scalar("SELECT id FROM cities WHERE slug = :s", s=CITY)
    if vendor_id is None or city_id is None:
        return

    for slug, name, order in NEW_CATEGORIES:
        if scalar("SELECT 1 FROM categories WHERE slug = :s", s=slug) is None:
            db.execute(
                sa.text(
                    "INSERT INTO categories (id, name, slug, sort_order, created_at, updated_at) "
                    "VALUES (:id, :name, :slug, :order, now(), now())"
                ),
                {"id": uuid.uuid4(), "name": name, "slug": slug, "order": order},
            )
    for slug, name in NEW_OCCASIONS:
        if scalar("SELECT 1 FROM occasions WHERE slug = :s", s=slug) is None:
            db.execute(
                sa.text(
                    "INSERT INTO occasions (id, slug, name, created_at, updated_at) "
                    "VALUES (:id, :slug, :name, now(), now())"
                ),
                {"id": uuid.uuid4(), "slug": slug, "name": name},
            )

    for slug, name, rupees, category, occasions, description in PRODUCTS:
        if scalar("SELECT 1 FROM products WHERE slug = :s", s=slug) is not None:
            continue
        product_id = uuid.uuid4()
        db.execute(
            sa.text(
                "INSERT INTO products (id, vendor_id, category_id, name, slug, description, base_price_pkr, "
                "created_at, updated_at) VALUES (:id, :vendor, (SELECT id FROM categories WHERE slug = :category), "
                ":name, :slug, :description, :price, now(), now())"
            ),
            {
                "id": product_id, "vendor": vendor_id, "category": category, "name": name, "slug": slug,
                "description": description, "price": rupees * PAISA,
            },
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
                "INSERT INTO product_cities (id, product_id, city_id, delivery_fee_pkr, lead_time_hours) "
                "VALUES (:id, :product, :city, :fee, :hours)"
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

    # The sample catalogue (scripts/examples/catalog.sample.json): hidden, not deleted.
    db.execute(sa.text("UPDATE products SET is_active = false, updated_at = now() WHERE name LIKE 'SAMPLE %'"))
    db.execute(
        sa.text(
            "UPDATE vendors SET name = 'Bouquet Bar', "
            "description = CASE WHEN description LIKE 'SAMPLE%' THEN NULL ELSE description END, "
            "updated_at = now() WHERE slug = :s AND name = 'Bouquet Bar (SAMPLE)'"
        ),
        {"s": VENDOR},
    )


def downgrade() -> None:
    # Data only, and the catalogue may have been edited since: leave it in place.
    pass
