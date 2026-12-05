"""list cakes from Layers, Pie in the Sky and Delizia

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-06

Data only. Adds three bakeries as shops and 95 of their cakes, each with a photo
served by the storefront from apps/web/public/catalog/products. Buyers ask for these
bakeries by name, so the cakes are listed under the bakery's own name and every
description says we deliver independently.

Price = the bakery's menu price + MARKUP_PKR. Pie in the Sky runs two menus with
different prices; the higher one is used. Delizia sells two sizes: Medium is the base
price and Large is a variant. A cake is offered in every city its bakery serves that
exists here, with the delivery fee and lead time Bouquet Bar's Lahore products use.

Skips a bakery whose home city is missing, never touches a product whose slug already
exists, and is safe to run twice. After it runs the search index is stale until
scripts/reindex_search.py runs (start-api.sh does that on every start).
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

MARKUP_PKR = 200  # whole rupees added to the bakery's price
DELIVERY_FEE_PKR = 100_000  # Rs 1,000 in paisa
LEAD_TIME_HOURS = 24
PAISA = 100
CATEGORY = ("cakes", "Cakes", 1)
OCCASIONS = ["birthday", "anniversary"]
NOTE = "Baked by {bakery}. We deliver it as an independent service and are not affiliated with {bakery}."

# (shop slug, name, home city, delivery cities,
#  [(product slug, name, bakery price in whole rupees, large-size bakery price or None, description)])
BAKERIES: list[tuple[str, str, str, list[str], list[tuple[str, str, int, int | None, str]]]] = [
    ('layers', 'Layers', 'lahore', ['lahore'], [
        ('layers-ferrero-rocher-cake', 'Ferrero Rocher Cake', 3800, None, 'A hazelnut chocolate cake with roasted nuts, finished with whole Ferrero Rocher chocolates on top. About 2.5 lb.'),
        ('layers-ferrero-classic-cake', 'Ferrero Classic Cake', 2800, None, 'A hazelnut chocolate cake with roasted nuts, for anyone who loves Ferrero. About 2.5 lb.'),
        ('layers-heaven-cake', 'Heaven Cake', 2400, None, 'Two layers of soft chocolate sponge under a light chocolate icing. About 2.5 lb.'),
        ('layers-belgian-malt-cake', 'Belgian Malt Cake', 2700, None, 'A smooth chocolate cake made with Belgian chocolate. About 2.5 lb.'),
        ('layers-mousse-cake', 'Mousse Cake', 2300, None, 'A very light, airy chocolate mousse cake. About 2.5 lb.'),
        ('layers-coffee-cake', 'Coffee Cake', 2500, None, 'A light cream cheese icing with a gentle coffee flavour. About 2.5 lb.'),
        ('layers-london-cheesecake', 'London Cheesecake', 2400, None, 'Cream cheese on a biscuit crust, topped with toasted meringue. Best eaten straight from the freezer. About 2.5 lb.'),
        ('layers-red-velvet-cake', 'Red Velvet Cake', 2500, None, 'Soft red velvet sponge with cream cheese frosting. About 2.5 lb.'),
        ('layers-raffaello-cake', 'Raffaello Cake', 3400, None, 'Moist vanilla sponge with white chocolate and plenty of Raffaello. About 2.5 lb.'),
        ('layers-dairy-milk-cake', 'Dairy Milk Cake', 2700, None, 'A light milk chocolate cake made with Dairy Milk. About 2.5 lb.'),
        ('layers-german-fudge-cake', 'German Fudge Cake', 2300, None, 'A soft, light chocolate fudge cake that melts in the mouth. About 2.5 lb.'),
        ('layers-three-milk-cake', 'Three Milk Cake', 2500, None, 'Vanilla sponge soaked in three kinds of milk: whole, evaporated and condensed. About 2.5 lb.'),
        ('layers-nutella-cake', 'Nutella Cake', 2600, None, 'A Nutella and cream cake for hazelnut chocolate lovers. About 2.5 lb.'),
        ('layers-all-chocolate-dreamcake', 'All Chocolate Dreamcake', 3100, None, 'Creamy chocolate icing under a chocolate disc, dusted with cocoa. About 2.5 lb.'),
        ('layers-milky-malt-cake', 'Milky Malt Cake', 2000, None, 'Malt blended with cocoa and fresh cream. About 2.5 lb.'),
        ('layers-salted-caramel-cake', 'Salted Caramel Cake', 2700, None, 'Moist vanilla sponge with cream cheese and salted caramel. About 2.5 lb.'),
        ('layers-honey-cake', 'Honey Cake', 2900, None, 'Seven thin layers of caramelised honey cake with burnt honey and dulce de leche whipped cream between them. About 2.5 lb.'),
        ('layers-lotus-cake', 'Lotus Cake', 3200, None, 'Fluffy vanilla sponge with cream cheese and Lotus Biscoff spread, topped with crushed Lotus biscuits. About 2.5 lb.'),
        ('layers-lotus-three-milk-cake', 'Lotus Three Milk Cake', 3400, None, 'A milk-soaked vanilla sponge with cream cheese, Lotus Biscoff spread on top and Lotus crumbs around the sides. About 2.5 lb.'),
        ('layers-pistachio-three-milk-cake', 'Pistachio Three Milk Cake', 2900, None, 'A pistachio tres leches cake covered in chocolate ganache, with crushed pistachios on the sides. About 2.5 lb.'),
        ('layers-pistachio-cake', 'Pistachio Cake', 3300, None, 'Vanilla sponge layered with pistachio cream and finished with ground pistachios. About 2.5 lb.'),
        ('layers-dubai-dreamcake', 'Dubai Dreamcake', 3500, None, 'Moist sponge with crisp pistachio kadayif and milk chocolate under a thick chocolate disc.'),
        ('layers-parisian-7-layers-cake', 'Parisian 7 Layers Cake', 3000, None, 'Moist chocolate sponge layered with dark, milk and white chocolate mousses under a chocolate icing. About 2.5 lb.'),
        ('layers-hersheys-cake', "Hershey's Cake", 2100, None, 'Chocolate sponge with creamy fudge icing and a thin layer of chocolate. About 2.5 lb.'),
    ]),
    ('pie-in-the-sky', 'Pie in the Sky', 'karachi', ['karachi', 'hyderabad', 'lahore'], [
        ('pie-in-the-sky-ny-style-cheesecake', 'N.Y. Style Cheesecake', 4050, None, 'A baked New York style cream cheesecake with a biscuit base and sides. About 2 lb.'),
        ('pie-in-the-sky-mocha-java-cake', 'Mocha Java Cake', 2500, None, 'Two layers of light chocolate cake with chocolate and coffee mousse, topped with dark chocolate ganache. About 2 lb.'),
        ('pie-in-the-sky-chocolate-malt-cake', 'Chocolate Malt Cake', 2855, None, 'Soft, moist chocolate cake layered and iced with a light malt chocolate icing. About 2 lb.'),
        ('pie-in-the-sky-chocolate-truffle-ring-cake', 'Chocolate Truffle Ring Cake', 1900, None, 'A ring of soft chocolate cake covered in ganache and garnished with chocolate truffle. About 1.5 lb.'),
        ('pie-in-the-sky-nutella-chocolate-cake', 'Nutella Chocolate Cake', 2860, None, 'Dark chocolate sponge topped with Nutella cream cheese icing. About 2 lb.'),
        ('pie-in-the-sky-red-velvet-cake', 'Red Velvet Cake', 2645, None, 'Moist red velvet sponge coloured with beetroot, layered with cream cheese frosting. About 2.5 lb.'),
        ('pie-in-the-sky-death-by-chocolate-cake', 'Death by Chocolate Cake', 3285, None, 'Chocolate cake layered with triple chocolate brownie, meringue, fudge and chocolate mousse, covered in ganache. About 3.5 lb.'),
        ('pie-in-the-sky-vanilla-caramel-cake', 'Vanilla Caramel Cake', 2935, None, 'Vanilla sponge with cream cheese icing and caramel sauce on top. About 2 lb.'),
        ('pie-in-the-sky-vanilla-tri-milk-cake', 'Vanilla Tri Milk Cake', 2700, None, 'A vanilla three milk cake, soft and soaked through. About 2 lb.'),
        ('pie-in-the-sky-chocolate-fudge-cake', 'Chocolate Fudge Cake (2.5 lb)', 2820, None, 'Rich chocolate sponge layered with ganache and drizzled with fudge sauce. About 2.5 lb.'),
        ('pie-in-the-sky-chocolate-heaven-cake', 'Chocolate Heaven Cake', 2505, None, 'Soft, moist chocolate cake layered and iced with a light milk chocolate icing. About 2 lb.'),
        ('pie-in-the-sky-ferrero-nutella-delight', 'Ferrero Nutella Delight', 3580, None, 'A chocolate hazelnut cake with roasted nuts, topped with Ferrero chocolates. About 2.5 lb.'),
        ('pie-in-the-sky-cadbury-chunks-cake', 'Cadbury Chunks Cake', 2680, None, 'A moist chocolate cake with Cadbury chocolate flavour. About 2.5 lb.'),
        ('pie-in-the-sky-pineapple-gateau', 'Pineapple Gateau', 2330, None, 'Vanilla cake layered with fresh cream and pineapple, with more cream on top. About 2.5 lb.'),
        ('pie-in-the-sky-lotus-cream-cake', 'Lotus Cream Cake', 3340, None, 'Syrup-soaked vanilla sponge layered with Lotus spread and Lotus cream, topped with crushed Biscoff biscuits. About 2 lb.'),
        ('pie-in-the-sky-chocolate-lava-cake', 'Chocolate Lava Cake with Chocolate Crust', 3090, None, 'Moist chocolate sponge layered with ganache around a molten chocolate centre, with a cream cheese swirl on top. About 2 lb.'),
        ('pie-in-the-sky-choco-rose-fantasy', 'Choco-Rose Fantasy', 3520, None, 'A large chocolate celebration cake. About 3 lb.'),
        ('pie-in-the-sky-chocolate-glazed-cake', 'Chocolate Glazed Cake', 2690, None, 'A chocolate cake finished with a smooth chocolate glaze. About 2 lb.'),
        ('pie-in-the-sky-chocolate-tri-milk-cake', 'Chocolate Tri Milk Cake', 2735, None, 'Moist chocolate sponge soaked in tri milk syrup, with chocolate frosting, Nutella sauce on top and chocolate crumbs around the sides. About 2 lb.'),
        ('pie-in-the-sky-lotus-tri-milk-cake', 'Lotus Tri Milk Cake', 3090, None, 'Vanilla sponge soaked in tri milk syrup, topped with cream, swirls of Lotus spread and Lotus Biscoff biscuits. About 2 lb.'),
        ('pie-in-the-sky-chocolate-fudge-cake-small', 'Chocolate Fudge Cake (1.5 lb)', 1705, None, 'Chocolate sponge soaked in fudge sauce and topped with chocolate ganache. About 1.5 lb.'),
        ('pie-in-the-sky-black-forest-cake', 'Black Forest Cake', 1970, None, 'Chocolate sponge layered with cream, ganache, dark chocolate and black cherries, with a hint of cinnamon. About 2 lb.'),
        ('pie-in-the-sky-nutella-tri-milk-cake', 'Nutella Tri Milk Cake', 2575, None, 'Chocolate and vanilla sponge soaked in tri milk syrup, layered with chocolate cream cheese frosting and hazelnut spread under a milk chocolate top. About 1.5 lb.'),
        ('pie-in-the-sky-rainbow-cake', 'Rainbow Cake', 2820, None, 'Soft vanilla sponge layered with cream cheese frosting. About 2 lb.'),
        ('pie-in-the-sky-ultimate-crunch-cake', 'Ultimate Crunch Cake', 2655, None, 'Moist chocolate sponge with ganache, dark chocolate and a crunchy chocolate filling.'),
        ('pie-in-the-sky-viral-london-cake-individual', 'Viral London Cake (Individual)', 525, None, 'Moist chocolate sponge layered with chocolate and whipped caramel. Individual size.'),
        ('pie-in-the-sky-viral-london-cake', 'Viral London Cake (3 lb)', 3740, None, 'Chocolate layers with smooth caramel. About 3 lb.'),
        ('pie-in-the-sky-bento-cake', 'Bento Cake', 2040, None, 'A small cake sized for one or two people, good for a small celebration.'),
        ('pie-in-the-sky-checkerboard-tri-milk-cake', 'Checkerboard Tri Milk Cake', 2755, None, 'A tri milk cake with vanilla and chocolate sponge in a checkerboard pattern, finished with chocolate and vanilla frosting. About 2 lb.'),
        ('pie-in-the-sky-choco-caramel-bubble-cake', 'Choco Caramel Bubble Cake', 3680, None, 'Chocolate cake with caramel and a creamy topping. About 3.5 lb.'),
        ('pie-in-the-sky-mocha-cream-cheese-cake', 'Mocha Cream Cheese Cake', 3690, None, 'Mocha sponge with a cream cheese filling and mocha sauce. About 2 lb.'),
        ('pie-in-the-sky-cloud-cake', 'Cloud Cake', 795, None, 'Chocolate sponge layered with chocolate frosting and covered in a light cream. Individual size.'),
        ('pie-in-the-sky-chocolate-toffee-cake', 'Chocolate & Toffee Cake', 2855, None, 'A chocolate crust layered with chocolate and toffee sauce, roasted almonds, light coffee mousse and white chocolate sauce. About 2.5 lb.'),
        ('pie-in-the-sky-marvelous-chocolate-cake-tub', 'Marvelous Chocolate Cake Tub', 830, None, 'Moist chocolate sponge layered with ganache, served in a tub. 315 g.'),
        ('pie-in-the-sky-choco-kunafa-cake-small', 'Choco Kunafa Cake (Small)', 1065, None, 'Chocolate sponge layered with ganache and crisp kunafa, topped with pistachios and toasted sesame seeds. 365 g.'),
        ('pie-in-the-sky-ras-malai-milk-cake', 'Ras Malai Milk Cake', 1310, None, 'Soft milk cake soaked in saffron milk syrup and layered with ras malai.'),
        ('pie-in-the-sky-trilichious-tiramisu-cake', 'Trilichious Tiramisu Cake', 3005, None, 'Coffee-infused vanilla sponge soaked in tri milk syrup and finished with cream cheese frosting.'),
        ('pie-in-the-sky-opera-cake-pastry', 'Opera Cake Pastry', 520, None, 'A French-style pastry of almond sponge, coffee cream and chocolate ganache. 160 g.'),
        ('pie-in-the-sky-chocolate-dot-cake', 'Chocolate Dot Cake', 505, None, 'Moist chocolate sponge with cream cheese frosting and chocolate vermicelli. Individual size.'),
        ('pie-in-the-sky-velvet-dot-cake', 'Velvet Dot Cake', 410, None, 'Red velvet sponge with cream cheese frosting and pearl sprinkles. Individual size.'),
        ('pie-in-the-sky-mango-dot-cake', 'Mango Dot Cake', 410, None, 'Vanilla sponge with fresh mango and cream cheese frosting. Individual size.'),
    ]),
    ('delizia', 'Delizia', 'karachi', ['karachi'], [
        ('delizia-dairy-milk-cake', 'Dairy Milk Cake', 2290, 3690, 'A light milk chocolate cake made with Dairy Milk chocolate.'),
        ('delizia-chocolate-heaven-cake', 'Chocolate Heaven Cake', 1790, 2890, 'Two layers of soft chocolate sponge with a light chocolate icing.'),
        ('delizia-belgian-malt-cake', 'Belgian Malt Cake', 2100, 3490, 'A chocolate cake made with Belgian chocolate.'),
        ('delizia-ferrero-classic-cake', 'Ferrero Classic Cake', 2390, 3590, 'A hazelnut chocolate cake with roasted nuts.'),
        ('delizia-nutella-cake', 'Nutella Cake', 2090, 3390, 'A cake of Nutella and cream.'),
        ('delizia-red-velvet-cake', 'Red Velvet Cake', 2190, 3390, 'Soft red velvet sponge with cream cheese frosting.'),
        ('delizia-salted-caramel-cake', 'Salted Caramel Cake', 2390, 3790, 'Moist vanilla sponge with cream cheese and salted caramel.'),
        ('delizia-kitkat-cake', 'KitKat Cake', 2290, None, 'A chocolate cake made with KitKat wafers.'),
        ('delizia-german-fudge-cake', 'German Fudge Cake', 1890, 2990, 'A light chocolate fudge cake.'),
        ('delizia-chocolate-mousse-cake', 'Chocolate Mousse Cake', 1690, 2690, 'A very light chocolate mousse cake.'),
        ('delizia-coffee-cake', 'Coffee Cake', 1790, 3190, 'A light cream cheese icing with a gentle coffee flavour.'),
        ('delizia-lotus-cake', 'Lotus Cake', 2490, 3790, 'Fluffy vanilla sponge with cream cheese and Lotus Biscoff spread, topped with crushed Lotus biscuits.'),
        ('delizia-lotus-three-milk-cake', 'Lotus Three Milk Cake', 2190, 3490, 'A three milk cake flavoured with Lotus Biscoff.'),
        ('delizia-honey-cake', 'Honey Cake', 2490, 3490, 'Eight thin layers of caramelised honey cake with burnt honey and dulce de leche whipped cream.'),
        ('delizia-chocolate-decadence-cake', 'Chocolate Decadence Cake', 2490, 2950, 'A flourless sponge with three layers of chocolate and whipped cream.'),
        ('delizia-three-milk-cake', 'Three Milk Cake', 1990, 3250, 'Vanilla sponge soaked in whole, evaporated and condensed milk.'),
        ('delizia-milky-malt-cake', 'Milky Malt Cake', 1850, 2990, 'Malt blended with cocoa and fresh cream.'),
        ('delizia-lemon-cheesecake', 'Lemon Cheesecake', 1690, 2990, 'A cheesecake with a fresh lemon flavour.'),
        ('delizia-galaxy-cake', 'Galaxy Cake', 1990, 3490, 'Galaxy chocolate inside, with swirls of Galaxy chocolate on the outside.'),
        ('delizia-philadelphia-cheesecake', 'Philadelphia Cheesecake', 2290, 3350, 'A cheesecake made with Philadelphia cream cheese.'),
        ('delizia-raffaello-classic-cake', 'Raffaello Classic Cake', 2390, 3690, "A Raffaello cake from the bakery's classic range."),
        ('delizia-chocolate-cheesecake', 'Chocolate Cheesecake (7 inch)', 2190, None, 'A cream cheese cheesecake with Oreo and Belgian chocolate. 7 inch.'),
        ('delizia-molten-chocolate-ecstasy', 'Molten Chocolate Ecstasy', 2150, None, 'A rich chocolate cake.'),
        ('delizia-pistachio-three-milk-cake', 'Pistachio Three Milk Cake', 2590, None, 'A tres leches cake topped with whipped cream and a generous drizzle of pistachio paste.'),
        ('delizia-kunafa-chocolate-cheesecake', 'Kunafa Chocolate Cheesecake (7 inch)', 2900, None, 'A chocolate cheesecake with kunafa. 7 inch.'),
        ('delizia-supreme-lotus-cake', 'Supreme Lotus Cake', 2690, None, 'A Lotus Biscoff cake.'),
        ('delizia-royal-pineapple-cake', 'Royal Pineapple Cake', 1990, None, 'A pineapple cake.'),
        ('delizia-strawberry-velvet-cake', 'Strawberry Velvet Cake', 2190, None, 'Soft sponge layered with strawberries and chantilly cream.'),
        ('delizia-mango-velvet-cake', 'Mango Velvet Cake', 2190, None, 'A soft, moist velvet cake layered with creamy mango frosting.'),
        ('delizia-mango-three-milk-cake', 'Mango Three Milk Cake', 2490, None, 'A three milk cake flavoured with mango.'),
    ]),
]


def upgrade() -> None:
    db = op.get_bind()

    def scalar(sql: str, **params: object) -> object:
        return db.execute(sa.text(sql), params).scalar()

    slug, name, order = CATEGORY
    if scalar("SELECT 1 FROM categories WHERE slug = :s", s=slug) is None:
        db.execute(
            sa.text(
                "INSERT INTO categories (id, name, slug, sort_order, is_active, created_at, updated_at) "
                "VALUES (:id, :name, :slug, :order, true, now(), now())"
            ),
            {"id": uuid.uuid4(), "name": name, "slug": slug, "order": order},
        )

    for vendor_slug, bakery, home_city, city_slugs, cakes in BAKERIES:
        home_id = scalar("SELECT id FROM cities WHERE slug = :s", s=home_city)
        if home_id is None:
            continue
        vendor_id = scalar("SELECT id FROM vendors WHERE slug = :s", s=vendor_slug)
        if vendor_id is None:
            vendor_id = uuid.uuid4()
            db.execute(
                sa.text(
                    "INSERT INTO vendors (id, city_id, name, slug, description, is_active, approval_status, "
                    "created_at, updated_at) VALUES (:id, :city, :name, :slug, :description, true, 'approved', "
                    "now(), now())"
                ),
                {
                    "id": vendor_id, "city": home_id, "name": bakery, "slug": vendor_slug,
                    "description": f"Cakes from {bakery}, delivered by us. "
                    f"We are an independent delivery service and are not affiliated with {bakery}.",
                },
            )
        city_ids = [
            city_id
            for city_id in (scalar("SELECT id FROM cities WHERE slug = :s", s=c) for c in city_slugs)
            if city_id is not None
        ]

        for product_slug, product_name, rupees, large_rupees, description in cakes:
            if scalar("SELECT 1 FROM products WHERE slug = :s", s=product_slug) is not None:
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
                    "id": product_id, "vendor": vendor_id, "category": CATEGORY[0], "name": product_name,
                    "slug": product_slug, "description": f"{description} {NOTE.format(bakery=bakery)}",
                    "price": (rupees + MARKUP_PKR) * PAISA,
                },
            )
            db.execute(
                sa.text(
                    "INSERT INTO product_categories (product_id, category_id) "
                    "SELECT :product, id FROM categories WHERE slug = :category"
                ),
                {"product": product_id, "category": CATEGORY[0]},
            )
            db.execute(
                sa.text(
                    "INSERT INTO product_images (id, product_id, url, alt_text, sort_order, is_primary) "
                    "VALUES (:id, :product, :url, :alt, 0, true)"
                ),
                {
                    "id": uuid.uuid4(), "product": product_id, "url": f"/catalog/products/{product_slug}.jpg",
                    "alt": f"{product_name} by {bakery}",
                },
            )
            if large_rupees is not None:
                # The markup is in the base price, so Large costs only the bakery's difference more.
                for variant, delta in (("Medium", 0), ("Large", large_rupees - rupees)):
                    db.execute(
                        sa.text(
                            "INSERT INTO product_variants (id, product_id, name, price_delta_pkr, is_active, "
                            "created_at, updated_at) VALUES (:id, :product, :name, :delta, true, now(), now())"
                        ),
                        {"id": uuid.uuid4(), "product": product_id, "name": variant, "delta": delta * PAISA},
                    )
            for city_id in city_ids:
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
            for occasion in OCCASIONS:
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
