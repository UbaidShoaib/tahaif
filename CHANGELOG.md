# Changelog

All notable changes to Tahaif are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Dates reflect commit
history; the project has not yet cut a versioned release (still pre-1.0,
pre-production-cutover).

## [Unreleased]

### Removed
- **Cash on delivery.** Bank transfer is the only way to pay: checkout explains it instead of offering a choice,
  the staff order form and the WhatsApp bot no longer offer cash, and the home page, footer, product pages and
  city pages no longer advertise it. The API refuses it for new orders unless `COD_ENABLED=true`; orders already
  placed with it are unaffected.

### Added
- **Build Your Own Deal, rebuilt** (ADR 0016 addendum, migration 0032). The shop's 31 catalogue bouquets and rose
  boxes can now be picked as the deal's flowers at their real prices, each cut out from its own photo. The screen
  is new: the picture stays in view while you choose from tabs of photo cards with search and a price sort; picking
  another item swaps it in instead of saying "No space"; tapping an empty place shows what goes there; phones get
  a bar along the bottom with the total and the checkout button. The cart line lists what is inside the deal.
- **18 Layers cakes in Build Your Own Deal** (ADR 0014 addendum, migration 0033). A builder may now hold another
  shop's item when it is delivered in the builder's city; the builder's shop collects it, so the deal is still one
  delivery. The picker shows "by Layers", and the cart, order and packing lines name the bakery.
- The builder works on a poor connection: it loads without waiting for the live link, keeps working over plain
  requests when that link is blocked, carries on with an unfinished deal when you come back, and says so when a
  link has expired.
- **33 more Bouquet Bar bouquets** (migration 0031). Bouquets, rose boxes and teddy bouquets from the shop's second
  set of photos, with generic names and descriptions and prices from Rs 2,000 to Rs 13,000.
- **Cakes from Layers, Pie in the Sky and Delizia** (migration 0030). 95 cakes listed under each bakery's own name
  at the bakery's price + Rs 200, with a photo each, in the cities the bakery serves. Every description says we
  deliver independently of the bakery.
- **34 more deal items** (migration 0029). Everything that could be cut cleanly from the shop's photos; nine reuse
  catalogue products at their real prices, the rest carry placeholder prices.
- **Build your own deal** (migration 0028, ADR 0016 addendum). A new builder kind arranges gifts on a shop counter
  with the shop's name on the sign, using items cut out of the shop's own photos. Prices are placeholders for now.
- **Bouquet Bar's first real catalogue** (migration 0027). 32 priced products with their own photos, a new
  Cash Bouquets category and two new occasions (Sorry, Get Well Soon). Every SAMPLE product, including the two
  sample builders, is hidden (not deleted). The API now refreshes the search index on every start.
- **No more pizza stand-in.** A product with no photo of its own now shows one of 28 of the shop's own arrangement
  photos (`apps/web/public/catalog`), the same one each time for a given product, instead of a stock pizza picture.
- **The sample bouquet has a designed wrap** (migration 0026). Twelve stem places, greenery, a ribbon place and the
  kraft wrap included; a place's layer can now be set above the container's front (1101–1199).
- **The sample hamper has a designed basket** (migration 0025). Eight places and drawn artwork for its six items,
  so the live builder shows the new look without any admin setup.
- **Build-your-own looks real, and can be a deal** (ADR 0016, migration 0024). A builder can define
  places inside its container; items have a size, snap into a place that fits, and are drawn as
  background-free cutouts sitting inside a basket or wrap (uploaded art, or a built-in drawing), with
  a drop-in animation. A place can start with an item: *included* (part of the deal, free, can't be
  removed) or *suggested* (removable). The bucket is full when the places run out.
  Admin: layout editor on the product's Build-your-own section (click to add a place, drag to move,
  ready-made layouts), item sizes, cutout upload, and optional automatic background removal
  (`CUTOUT_AUTO_ENABLED`, worker `cutout` extra). New endpoints under
  `/admin/products/{id}/builder/slots`, `/art/{back|front}` and `/components/{id}/cutout`.
  Vendor and admin order views show how the buyer arranged the bucket (`bucket_layout`).
  Builders without places work as before.
- **Team page in the back office** (admins only). Add a verified account by email, switch roles,
  deactivate (signs them out everywhere) or take someone off the team. `GET/POST /admin/team`,
  `PATCH /admin/team/{id}`, audited. `scripts/create_admin.py` makes the first super admin without SQL.
- **Super admin role** above admin (migration 0023 promotes the oldest active admin). Admins manage
  staff; only a super admin adds, changes or deactivates admins. Nobody can change their own access or
  remove the last super admin.

### Fixed
- **Closing a shop now takes its products off sale.** They used to stay in listings, on their pages
  and in carts; now they are hidden and checkout refuses them until the shop reopens.
- `GET /categories` no longer fails (500) once any subcategory exists, and leaves switched-off
  subcategories out of the menu.
- `PATCH /categories/{slug}` with `"parent_id": null` now moves a category to the top level (it was
  ignored); a category can't be filed under itself, a subcategory, or while it has its own children.
- A city's time zone must be a real one (e.g. `Asia/Karachi`, now the default); a typo used to be
  saved and break same-day cut-offs.
- The product editor keeps a product's hidden category instead of dropping it on save.

### Changed
- **Staff can no longer refund orders, change coupons or exchange rates, or see users and roles**;
  those are admins only now (the Coupons, Exchange rates and Users & roles screens are hidden from
  staff). Staff don't see *Refunded* among an order's next statuses. Role changes on Users & roles
  follow the Team rules: admins manage staff, only a super admin touches admins.
- **New page layouts across the site** (ADR 0015). Home asks where, when and what for in the hero.
  Shop, category, occasion and search pages filter from one chip row with *Arrives tomorrow* first.
  The product buy box is three steps: size, when, your card; the chosen day goes on the cart line.
  The cart is grouped by recipient and day. Checkout is three steps (Recipient → You → Pay) with a
  review before paying. The confirmation leads with the one next step. Tracking is a split view on
  wide screens. The account page leads with your people and their next occasion. Sign-in is a small
  centred card. The vendor portal opens on today's queue by slot. The back office opens on *Needs
  attention*: receipts to verify, WhatsApp messages due and late orders.

### Added
- **Coupons, occasions, shops, users and exchange rates in the admin.** Every back-office API now has
  a screen:
  - *Pricing → Coupons*: create percent, rupees-off or free-delivery codes with the smallest order,
    total uses, uses per customer and first/last day (Pakistan time); edit amounts, limits and dates;
    switch off. See uses and whether a code is live, used up or ended. New `PATCH /admin/coupons/{id}`;
    duplicate codes are refused (409) instead of failing, and a percent coupon can't exceed 100%.
  - *Pricing → Exchange rates*: each currency buyers can pay in, with the daily rate, any manual
    rate and the one charged, in rupees per unit. Set a manual rate or go back to the daily one
    (new `DELETE /admin/fx-rates/override/{currency}`). Only chargeable currencies can be set.
  - *Catalog → Occasions*: add, edit (Urdu name, banner, dates, menu position), hide or show, with
    product counts. New `GET/POST /admin/occasions`, `PATCH /admin/occasions/{id}`; null now clears
    the Urdu name, banner or a date.
  - *Shops & content → Shops*: approved shops with city, owner, contact, payout details and live
    product counts; edit, close (after a confirm) or reopen; open a house shop. New
    `GET /admin/vendors`, `PATCH /admin/vendors/{id}`.
  - *Admin → Users & roles* (admins): find people by email, name or phone, filter by role, change a
    role. `GET /admin/users` takes `q` and `role`. You can't change your own role.
  - All of these changes are in the activity log.
- **Sizes and occasions in Add product.** Sizes (name, extra price, stock) and occasion pages can
  be set while adding a product instead of afterwards in the editor.
- **Manage categories and cities in the admin.** New *Catalog → Categories* and *Catalog → Cities*
  pages list every one, switched-off ones too, with what uses them (products and subcategories; shops,
  products and deliveries). Add, rename, re-file a category under another (two levels, as the store
  menu shows), set its menu position, hide or show it; add a city with its time zone, rename it,
  switch it off or on. Only an unused category or city can be deleted — the API refuses (409) the
  rest, so past orders keep their address. New `GET /admin/cities`, `DELETE /admin/cities/{id}`,
  `GET /admin/categories`, `DELETE /admin/categories/{id}`; changes are in the activity log.
- **Build-your-own from Add product.** The form now asks for the product type: ready-made, or a
  build-your-own hamper or bouquet with its fewest and most items. A builder links straight to
  adding its items. Subcategories can be picked in Add product and the product editor.
- SEO (Phase 10 P2.1): **city landing pages** for searches like "flowers gujranwala" or "cake
  delivery lahore". `/city/{city}` lists every gift delivered there, with links to its categories
  ("Cakes in Lahore 7") and the shops that deliver there; `/c/{category}/{city}` is that category
  filtered to the city on the server. Both have keyword titles ("Flowers Delivery in Gujranwala —
  Order Flowers Online"), descriptions with the real gift count, and canonicals, and stay `noindex`
  until they have enough gifts (1 for a city, 3 for a category in a city). The sitemap lists the
  ones that qualify. Shop pages are titled with their city ("Bouquet Bar, Gujranwala — Order Online
  for Home Delivery"); category pages target national searches and link to each city; the footer
  links every city. Listings take a fixed `city` (no city chip, not in the URL).
- **Filter gifts by arrival day.** `GET /products?deliver_on=YYYY-MM-DD` (with `city_id`) keeps only
  gifts that can arrive that day, counting same-day cutoffs and lead times.
- **Set up build-your-own hampers and bouquets in the admin** (ADR 0014). New *Catalog →
  Build-your-own* page lists every builder with its items and how many buckets were started, plus
  set-up steps. On any product, the new *Build-your-own* section makes it a hamper or bouquet
  builder (least/most items) and manages its items: add from the same shop, role, most per bucket,
  reorder, switch off, remove. Changes are in the activity log. Items can be hidden products (single
  stems), offered only inside builders. The home page shows a *Build your own* strip once a builder
  is live with items, and a builder's product page shows *Start building* instead of Add to cart.
  A builder base can no longer be added to the cart on its own or appear in the WhatsApp catalog.
  API: `GET /builders`, `GET /admin/builders`, `GET|PUT /admin/products/{id}/builder`,
  `POST /admin/products/{id}/builder/components`, `PATCH|DELETE …/components/{component_id}`.
- **Build your own hamper or bouquet, together** (ADR 0014). Drag items into a basket, or stems,
  filler, wrap and ribbon onto a bouquet (or tap + on phones). The price updates as you go. Share
  the link (copy or WhatsApp) and family can edit the same bucket live, with each person's name
  and cursor shown. Limits per item and per bucket are checked on the server. **Add to cart** puts
  it in as one line priced base + components; buyer tracking, the vendor portal and the admin order
  page list what's inside. Pages `/build/[slug]` and `/build/b/[id]`. API `GET /builders/{slug}`,
  `POST /buckets`, `GET /buckets/{id}`, `POST /buckets/{id}/edits`, `POST /buckets/{id}/cart`, and
  WebSocket `/buckets/{id}/ws`. Migration `0021` adds `builder_components`, `custom_buckets` and
  builder columns on `products`. Seed adds two builders.
- **Shop inside WhatsApp** (ADR 0013). A bot on Meta's WhatsApp Cloud API takes customers through
  the website's checkout in the chat: city, gifts from our **WhatsApp catalog** (photos, quantities,
  the WhatsApp cart) or a plain list, option, delivery date, card message, recipient, address or
  location pin, surprise, "from" name and payment, then a summary with the total and **Place order**.
  Orders go through the normal checkout with `source=whatsapp` and are already confirmed.
  **Payment in the chat:** bank-transfer customers get the amount and our IBAN and send the receipt
  as a photo or PDF, which is attached to the order; staff approve or reject it in the admin as
  before and the customer is told in WhatsApp. Catalog feed for Meta Commerce Manager:
  `GET /api/v1/whatsapp/catalog.csv`. New settings `WHATSAPP_CATALOG_ID`, `BANK_ACCOUNT_NAME`,
  `BANK_IBAN`. *menu* restarts, *cancel* clears, *help* hands over to the team. The website's "Order on
  WhatsApp" message starts the bot with that gift. Webhook `GET/POST /api/v1/whatsapp/webhook`
  (signed by Meta). Off until `WHATSAPP_BOT_ENABLED=true`; setup in `docs/runbook.md`. Migration
  `0020` adds `whatsapp_conversations` and `whatsapp_inbound_messages`.
- Back office (Phase 9 P0): **photo order**. Move a product's photos earlier or later from its admin page.
  API: `PUT /products/{slug}/images/order`.
- Back office (Phase 9 P0): **occasions on a product**. Tick which occasion pages (Eid, Mother's Day…) list a
  product, from its page in the admin. API: `PUT /products/{slug}/occasions`; `GET /admin/products/{id}` now
  includes `occasions`.
- Back office (Phase 9 P0): **sizes & stock** on the product page. Add, rename, reprice, restock or switch off
  a size; leave stock blank for made-to-order items (never runs out) or enter a count for boxed goods.
  Cancelling an order puts counted stock back. API: `POST /products/{slug}/variants`,
  `PATCH /products/{slug}/variants/{id}`. Migration `0019` makes `product_variants.stock_qty` nullable.
- Back office (Phase 9 P0): **sidebar**. Admin sections are grouped (Orders, Catalog, Shops & content,
  Reports, Admin) in a left sidebar, a scrolling row on phones, and it stays on the order and product
  pages. The open section is in the URL (`/admin?section=…`), so refresh and the back button work.
- Back office (Phase 9 P0): **order status rules**. Staff can only move an order forward (steps may be
  skipped), back only via on hold; cancel up to "preparing"; refund once paid; cancelled and refunded are
  final. Disallowed changes get a 409 with the reason; the status dropdowns offer only allowed statuses
  (`next_statuses` on `GET /admin/orders` and `GET /admin/orders/{id}`).
- Back office (Phase 9 P0): **audit log** (ADR 0012). Order status changes, payment approve/reject,
  staff notes and DM orders; product create/edit/publish/hide/photos/cities; vendor delivery updates;
  shop approvals; card-note take-downs; coupons; exchange-rate overrides; and role changes record who,
  what changed (before → after) and the IP. Admin-only **Activity** tab (`GET /admin/audit-log`); the
  order page timeline now shows status changes and who made them.
- SEO (Phase 10 P0): the **sitemap lists the whole catalog** — every live product (paged within the
  API's 100-per-page limit, with `lastmod`), categories and subcategories, occasions and shop pages;
  missing (`/about`), private (`/login`, `/register`, `/search`) and placeholder pages are gone. An API
  failure now fails the sitemap request instead of publishing one without products.
  **Canonical URLs** on the home, product, category, occasion, shop, contact, sell and terms pages
  (filtered listings point at the unfiltered page) via `metadataBase`. Private and token pages
  (`/track`, `/send`, `/note`, `/thanks`, `/checkout`, `/cart`, `/search`, sign-in, account, admin,
  shop portal) send `X-Robots-Tag: noindex`; "Coming soon" pages (FAQ, blog, privacy, refund) are
  `noindex` until written. `robots.txt` no longer blocks `/_next/`. `/c/{slug}/{anything}` is a 404.
  Search Console / Bing verification via `NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION` /
  `NEXT_PUBLIC_BING_SITE_VERIFICATION`. **Production builds fail without `NEXT_PUBLIC_SITE_URL`.**
  API: products include `updated_at`.
- Back office (Phase 9 P0): **order page** at `/admin/orders/{id}` — every recipient's full address,
  landmark, delivery day/slot, shop and shop phone (tap to call); items with card message and
  customisation; totals and charged currency; buyer contact, source and who took the order; payment
  with receipt and approve/reject; status change; WhatsApp messages; a timeline; and **internal staff
  notes** (append-only, never shown to buyers). Orders in the list link to it.
  API: `GET /admin/orders/{id}`, `POST /admin/orders/{id}/notes`. Migration `0018` adds `order_staff_notes`.
- Back office (Phase 9 P0): **order search** in the admin Orders tab — by order code, any buyer
  or recipient phone in any format (0300…, +92 300…), buyer name/email or recipient name; placed-date
  range (Pakistan days) and paging. Rows now show recipients, delivery date and buyer.
  API: `GET /admin/orders` takes `q`, `placed_from`, `placed_to`, `offset` and returns
  `{items, total, offset, limit}` (was a bare list) with `buyer_name`, `recipients`, `delivery_date`.
- Back office (Phase 9 P0): admin **Products** tab replaces "Hidden products" — the whole
  catalog with name search, shop filter and All/Live/Hidden, publish/hide, and an **editor** at
  `/admin/products/{id}` (details & price, photos with main-photo choice and remove, per-city
  price/fee/lead time/same-day cutoff). API: `GET /admin/products` gains `q`, `vendor_id`,
  `image_url`, `updated_at`; new `GET /admin/products/{id}` (hidden included) and
  `POST /products/{slug}/images/{image_id}/primary`.

- Admin "Add product" tab: create a live product (house vendor preselected) with a photo upload
  and delivery cities. API: `POST /products/{slug}/images/upload` (JPEG/PNG/WebP, 10 MB);
  photos live under the public `products/` prefix of the media bucket (ADR 0011).
- Urdu versions of all hand-sent WhatsApp messages (buyer and recipient), with an
  English/اردو toggle in "Messages to send" and on each order; API adds `text_ur`/`url_ur`.
- Order tracking items include `product_image_url` (the product's primary photo); the tracking
  page shows a thumbnail per line. API contract snapshot at `docs/api/openapi.json`.
- Card voice notes can be recorded in the browser ("Record a voice note", up to 2 minutes);
  uploading a file still works.
- Card-note safety (ADR 0010): buyers tick the content rules (`/terms#card-notes`) before adding
  a note, and the API stores when and from which IP they agreed. A "Report this message" link on
  the note page writes to `card_note_reports`. Playing a note is rate-limited (60/hour/IP) and
  notes stop playing 90 days after delivery (`NOTE_EXPIRY_DAYS`). Migration `0017`.
- Admin "Reported notes" tab: listen to a reported note, see the reports and the buyer's consent
  record, then take the note down (QR stops playing, recording kept), dismiss, or restore.
- Recipient WhatsApp messages in the manual "Messages to send" queue while
  `WHATSAPP_API_ENABLED=false`: "on its way" (skipped for surprises) and "delivered" /
  surprise reveal with the thank-you link. Messages now say who they go to (`to`, `phone`).
- Admin "Sales by campaign" report (`GET /admin/reports/campaigns?days=7|30|90`): orders,
  paid orders, revenue and average order per channel and reel/campaign. Website checkout now
  records the visit's `utm_campaign` on the order; campaign names are normalised.
- "Order on WhatsApp" on product pages: opens the business chat with the product, option,
  price, city, card message and link filled in, plus `(ref: <utm_campaign>)` when the visitor
  came from a tagged Instagram link. Needs `NEXT_PUBLIC_SUPPORT_WHATSAPP`.
- Instagram/WhatsApp orders (ADR 0009). Admin panel **New DM order** places an order for a
  chat customer through normal checkout (`POST /admin/orders/assisted`): email optional,
  phones normalised to E.164, duplicate guard (409 / `allow_duplicate`), no COD for
  surprises, `Idempotency-Key`. Orders record `source`, `source_ref`, `campaign`,
  `created_by_staff_id`. The buyer confirms on `/track/{token}`
  (`POST /orders/by-token/{token}/confirm`): accepts terms, can fix recipient details,
  optional marketing opt-in. Bank-transfer orders show bank details and receipt upload there.
  **Messages to send** queue (`GET /admin/whatsapp/queue`) and per-order WhatsApp buttons
  open prefilled `wa.me` chats and record the send (`order_messages`). Migration `0016`.
  SOP, compliance note and integration options in `docs/`.

### Changed
- A size that sells out stays switched on (shown as sold out) instead of being turned off, so restocking
  brings it straight back.
- Order status change and payment verification moved from the admin router into `admin_order_service`.
- Removed the request-level audit middleware (it logged only the HTTP method and URL, no actor).
- Cart and checkout redesigned to match: cart items as hairline rows (bigger photo, serif name, price
  in ink) with a soft tinted summary panel and a proper empty state (no emoji); checkout sections
  (your details, recipient & delivery, payment) as open sections divided by hairlines, the order
  summary as a tinted panel with a serif total. Borders remain only on things you select.
- Product page redesigned to match: the gallery stays in view while scrolling on desktop (taller
  4:5 on large screens), shop name in small caps above a serif title, serif price in ink, delivery
  panel on a soft tint instead of a bordered box, trust icons in gold, and "About this gift", the
  shop story and reviews as open sections with hairlines. New "You might also like" row (same category).
- Homepage and product cards redesigned. Cards are image-led and borderless (4:5 photo, serif
  name, price in ink). Homepage: hero with a photo collage instead of the gradient and crosshair
  graphic, photo category tiles taken from each category's products (tinted tile when none), text
  occasion pills without emoji, open "How it works" with gold numerals, trust row in brand colours
  (no green), and a thin gold "zari" rule under section headings.
- "My orders" redesigned to match the tracking page: each order is a row with the gift photo,
  "<gift> for <recipient>", and its status in words ("Arriving Mon 19 Oct", "Delivered Sat 17 Oct",
  on the delivery city's calendar); hairline rows instead of bordered boxes, whole row clickable.
- Order tracking page redesigned: one status hero that answers "where is my gift?" in a sentence
  ("Layers Bakeshop is preparing your gift for Ammi", "Delivered to Ammi") with the delivery photo
  on top once delivered; the greeting card styled like the printed card; progress, delivery and
  summary as open sections instead of a stack of bordered boxes. The summary now lists the
  delivery fee and discount so lines add up to the total; the no-op "Refresh Status" button is gone.
- Backend tests refuse to run against a database whose name doesn't end in `_test` (they drop all tables).
- Order progress shows "Delivered" as done (ticked) rather than as the current step.
- Automatic WhatsApp is off unless `WHATSAPP_API_ENABLED=true` (the Twilio sandbox
  sender can't reach real customers); email and the tracking page are unaffected.
- Shops join by application (ADR 0008): a signed-in user applies at `/sell`
  (`POST /vendor/application`, status at `GET /vendor/application`); the shop stays hidden
  until staff approve it in the admin panel's new "Shop applications" section
  (`GET /admin/vendor-applications`, `POST …/{id}/approve`, `POST …/{id}/reject` with an
  optional reason shown to the applicant, who can resend). Approval opens the shop and makes
  its owner a vendor. Migration `0014` adds `vendors.approval_status`, `contact_phone`,
  `review_note` and `reviewed_at`. Footer link "Sell with us".
- Admin panel "Hidden products" section (`GET /admin/products?is_active=false`) with a
  Publish button.
- Catalog loader: `apps/api/scripts/load_catalog.py` fills the shop from a `catalog.json`
  (vendors, categories, products with options, photos, occasions, personalisation and
  per-city delivery; format in `docs/catalog-template.md`). It validates the whole file
  and lists every problem before writing anything, takes prices in whole rupees, and is
  safe to re-run: rows are matched by slug and options are never deleted. The admin
  account is created only when `ADMIN_PASSWORD` is set.
- Single-VPS deployment (ADR 0007): `infra/docker-compose.prod.yml` runs web, API +
  worker, Postgres, Redis, Meilisearch and MinIO behind Caddy with automatic HTTPS, all
  on one origin (`/api/*` to the API, `/<bucket>/*` to private media). `infra/vps-setup.sh`
  prepares a fresh server, `infra/deploy.sh user@host` ships a git ref and rebuilds;
  settings live in the server's `.env.prod` (`infra/env.prod.example`). Adds a
  `.dockerignore` so local `.env` files and `node_modules` stay out of image builds.
- Delivery-status notifications for buyers (diaspora Release A, `docs/diaspora-experience.md`):
  when a vendor moves a fulfillment to preparing, dispatched, out for delivery, delivered
  or failed, the buyer gets a warm, recipient-named email plus a WhatsApp message (when a
  phone is known) with a live tracking link. The internal `ready` step and same-status
  tracking edits send nothing. Enqueueing is best-effort in a SAVEPOINT, so an outbox error
  never blocks the vendor's update.
- Proof of delivery (diaspora Release A): vendors can "Deliver with photo" from the
  vendor portal, attaching a doorstep photo and who received the gift
  (`POST /vendor/fulfillments/{id}/delivery-photo`, migration `0008`). It marks the
  fulfillment delivered, so the buyer's "delivered" message points to the photo, and
  the tracking page shows it through a 1-hour signed link (the bucket stays private).
  JPEG/PNG/WebP up to 10 MB; on a delivered fulfillment it replaces the photo.
- Dual-timezone times (diaspora Release A): the same-day cutoff on product pages
  now shows the clock time in the city and, for buyers abroad, their own time
  ("Order by 2:00 pm Lahore time (10:00 am your time)"). Tracking shows dispatch
  and delivery times as "28 Sep, 2:30 pm PKT (10:30 am your time)". API:
  fulfillments carry `city_timezone`.
- Measured on-time rate (diaspora Release A): `GET /stats/on-time[?vendor_id=]`
  returns the share of deliveries in the last 90 days that arrived on or before the
  chosen day (judged by the city's calendar day). The product page leads its trust
  list with the shop's rate and the home trust strip shows the overall rate. It's a
  measured fact, not a guarantee (Q17), and stays hidden below 20 deliveries.
- Vendor story on the product page: "Made by …", the shop's city and its own
  description, linking to its other gifts, so buyers abroad know which local maker
  prepares the gift. Hidden when the vendor has no description.
- WhatsApp support: a "Chat with us on WhatsApp" button in the footer, on the
  contact page and on tracking (pre-filled with the order number), with opening
  hours in PKT and, for buyers abroad, in their own time. Configured with
  `NEXT_PUBLIC_SUPPORT_WHATSAPP` and `NEXT_PUBLIC_SUPPORT_HOURS`; hidden when no
  number is set.
- Rich greeting card (diaspora Release B): message ideas in English, Urdu and
  Roman Urdu, and a live preview of the printed card (Urdu laid out right-to-left)
  on the product page and in the cart.
- Voice/video note on the greeting card (diaspora Release B): from the tracking page
  the buyer attaches a recording (audio or video, up to 25 MB) to any gift's card until
  it's dispatched. The vendor's print view adds a QR code; scanning it opens
  `/note/{token}`, which plays the note with the card message. The note token is
  separate from the order's, so the recipient can't see the order. API:
  `POST`/`DELETE /orders/by-token/{token}/items/{item_id}/note`, `GET /notes/{token}`;
  migration `0009`.
- Recipient messages and surprise mode (diaspora Release B): at checkout the buyer
  can set the name the recipient sees ("A gift from Ali (London)", defaulting to the
  account name) and choose "Keep it a surprise". Normal orders send the recipient a
  WhatsApp heads-up when the rider sets out; surprise orders send nothing beforehand
  and a reveal after delivery (mentioning the card's QR note if there is one). The
  vendor portal flags surprise gifts: don't call ahead, no receipt or price. Messages
  to the recipient carry no prices or links. Migration `0010`.
- Thank-you loop (diaspora Release B): the recipient can thank the sender from
  `/thanks/{token}`, reached by a "Scan to say thank you" QR on the printed card or
  a link in their WhatsApp message (normal orders now also get a "hope you love it"
  message after delivery). They send words and/or one photo, voice note or video;
  the buyer gets an email/WhatsApp and sees it on the tracking page. The link shows
  only who the gift is from. API: `GET`/`POST /thanks/{token}`; migration `0011`.
- Family address book (diaspora Release C): saved addresses become "Family &
  friends". Each can say who they are to the buyer ("Ammi", with suggestion chips)
  and hold a birthday and anniversary (month and day, no year; 29 Feb allowed). Cards
  flag an occasion coming up in the next 30 days ("Birthday in 5 days"), and checkout's
  saved-address cards lead with the relationship. API: `relationship`, `birthday` and
  `anniversary` on `/me/addresses` (an explicit null clears an occasion); migration `0012`.

- Occasion reminders (diaspora Release C): a daily job emails/WhatsApps buyers 7 and
  2 days before family birthdays and anniversaries, and 7 days before Eid ul-Fitr,
  Eid ul-Adha and Mother's Day (on their country's date: Mothering Sunday in the UK,
  second Sunday of May in the US/Canada/Australia/Pakistan, 21 March in the Gulf).
  Personal reminders link to `/send/{person}`, which sets the delivery city, opens
  the occasion's gifts and preselects that person at checkout. Buyers set their
  country and can turn reminders off on the account page. Each reminder is sent
  once. Migration `0013`.

### Fixed
Found by testing the shop as real buyers would (concurrent checkouts, a real browser):
- **Overselling:** simultaneous checkouts could all buy the last units (50 sold against 15 in
  stock). Checkout now locks the cart, the variants (in id order), the coupon and the loyalty
  wallet until the order commits.
- **Coupon limits:** a `usage_limit=1` coupon was used 8 times by concurrent orders. Fixed by the
  lock above; cancelling an order now gives its coupon use back. New optional
  `per_customer_limit` on coupons (`POST /admin/coupons`), e.g. 1 for a first-order code
  (migration `0022`).
- **Selling where the shop doesn't deliver:** a product not offered in the chosen city was
  accepted with free delivery and no lead-time check (any date, even past). Checkout and quote now
  return 409 when a product or size was switched off, or isn't delivered to that city
  (`is_available` too), and refuse inactive cities. Build-your-own buckets follow their base's
  cities. Delivery dates more than a year out are refused.
- **Products delivered nowhere were listed:** build-your-own parts (single stems, wrap, ribbon)
  appeared in the shop and search and could be bought alone. Listings, search and the catalog
  feed now show only products delivered in at least one city.
- **City prices:** the price set for a city was shown on product pages but checkout charged the
  base price. Quote and order now use the city's price; the checkout summary shows it per line
  (`cart_item_id` on quote lines).
- **Delivery fee:** charged once per cart line; now once per shop (its highest fee), matching
  the one delivery each shop makes.
- **Loyalty on cancelled orders:** points earned stayed after cancellation, and points spent were
  never returned. Cancelling or refunding now reverses both (ledger entries "Order cancelled: …").
- **Idempotency keys** are scoped to the buyer (account or guest cart); another buyer's key could
  return their order with the recipient's address. Retries with one key no longer 500 when sent
  together, and a double-tapped *Place order* without a key now places one order, not one per tap.
- **Build-your-own:** a bucket taken out of the cart (or the cart emptied) can be edited and added
  again instead of staying locked; ordered buckets are marked `ordered`.
- **Reviews:** an unknown product or order item returned 500; an order item must now be one of
  the reviewer's own purchases of that product. Double submits no longer make duplicate reviews.
- Bank receipts can't be uploaded to a paid, refunded or cancelled order (which reset its payment
  to "awaiting verification").
- Phone numbers must look like phone numbers (digits, +, spaces, dashes, brackets; 7–15 digits);
  address lines, landmarks and review bodies have length limits.
- Checkout explains why a city can't be priced, and no longer flashes "Your cart is empty"
  between placing an order and the confirmation page.
- `./start.sh` failed on a fresh clone: values with spaces in `.env.example` are now quoted.
- Playwright specs updated for email verification after sign-up and for city availability.

- `PATCH /products/{slug}` can now clear `category_id` and `description` with an explicit null.
- Removing a product's main photo promotes the next one instead of leaving it with none.
- Security: `POST /vendors` was open to any signed-in user, who became the owner of the new
  shop and could then list products with no review. It is now staff/admin only, and a
  staff-created shop has no owner until one is assigned.
- The GDPR data export listed addresses with only id and street lines (and a
  non-existent `label`); it now includes every saved field, including recipient
  name, phone, city, relationship and occasions.

### Fixed
- Vendors couldn't see the buyer's card message, so nothing told them what to
  print. Fulfillments now list their items with each card message
  (`items[]` on `/vendor/fulfillments`, plus `GET /vendor/fulfillments/{id}`), the
  vendor portal shows them, and a print view lays out one card per message.

### Fixed
- Delivery dates showed the previous day for buyers west of UTC (e.g. Toronto,
  New York): date-only values were parsed as UTC midnight and formatted in the
  viewer's zone. Tracking times were rendered in the server's zone (UTC) instead
  of Pakistan time.

### Changed
- After signing in with no page to return to, admins and staff land on `/admin` and vendors on
  `/vendor/dashboard` instead of the home page; signed-in admins, staff and vendors also get
  an "Admin" / "Vendor portal" link in the header and mobile menu. `callbackUrl` is now only
  followed when it is a path on this site.
- A product created by a vendor now starts hidden until staff publish it, and a shop owner
  can no longer change their shop's `is_active` or re-publish a hidden product (ADR 0008,
  `docs/questions.md` Q26). A pending or rejected shop has no public page.
- Rebrand to the Anaar berry (`#9f1f50`) + Zari gold palette (ADR 0003), replacing
  emerald `#16a34a`, which failed WCAG AA contrast (3.30:1) on every primary
  button, price and link. All hard-coded brand hex values now use tokens.
- Storefront accessibility quick wins (`docs/ui-ux-redesign-plan.md`, Phase 0):
  the cart drawer is inert when closed and supports Escape, focus trapping and
  focus return; a mobile menu and header search were added; add-to-cart failures
  are shown to the user; variant, city and payment choices expose `aria-pressed`;
  checkout uses native validation instead of a silently disabled Place Order,
  and adds `autocomplete`/`tel` inputs and an announced error; 44px tap targets
  in the header and cart rows; readable error, input-border and rating-star
  colors; a single `<main>` landmark on category pages; breadcrumb labels;
  global `prefers-reduced-motion` support; `/cart` sign-in now returns to the
  cart (`callbackUrl`).
- Redesign phase 1 (foundations): light/dark design tokens for neutrals, brand,
  gold and semantic colors; Inter + Fraunces fonts; fluid heading sizes; radius
  and shadow scales; stronger default field borders. Ad-hoc Tailwind palette
  colors were replaced with semantic tokens, and password strength now has a
  text label. In dark mode the primary CTA is pink with a dark label.
- Redesign phase 2 (base components): FormField, Input/Textarea/Select,
  RadioGroup (RadioCard/RadioChip), Badge, OrderStatusBadge, Sheet, Toast,
  Breadcrumb, Rating/RatingInput, QuantityStepper, Skeleton and EmptyState.
  Order status badges now show an icon and text. Removing a cart item offers
  Undo. Adding to cart shows a toast with a "View cart" action.
- Redesign phase 3: the cart drawer and a new slide-in mobile menu (search,
  Deliver to, shop, occasions, account, currency) are proper modal dialogs.
  The header has a search box and a "Deliver to" city picker. The chosen city
  is remembered and pre-fills search and checkout. The header no longer
  overflows at any width from 320px up.
- Redesign phase 4: checkout rebuilt. Fields are validated with messages that
  explain the fix, and a focused error summary links to each problem.
  Saved addresses and payment method are radio cards, with the default address
  preselected. Each gift's card message appears in the summary. On phones the
  total and Place Order stay pinned to the bottom. Retrying a failed order
  reuses its Idempotency-Key so it can't be placed twice. Delivery time slots
  are deferred (docs/questions.md Q15).
- Redesign phase 6: the product page has a swipeable image gallery. Sizes are
  radio chips. The price, delivery fee and earliest delivery day follow the
  chosen city, with a same-day countdown only when it's genuinely possible.
  Add to Cart is pinned with the price on phones. The average rating links to
  reviews and ratings show half stars. A trust list is limited to promises the
  service actually makes.
- Redesign phase 7: search, category, occasion and vendor pages share one
  listing. City and price filters and sort live in the URL. The first page is
  server-rendered, "Load more" adds 24 at a time, and a filter sheet is used on
  phones. Cards show "From" correctly and the earliest delivery day. API:
  `GET /products` accepts `sort` (recommended, price_asc, price_desc, newest)
  and `min_price_pkr` / `max_price_pkr`, using the city's price when `city_id`
  is given. With no city chosen, all prices show the base price.
- Redesign phase 5, guest checkout (ADR 0004): buyers can add to the cart and
  place an order without an account. Guest carts use an `X-Cart-Token` header
  and merge into the account cart on sign-in. Guests give an email and phone at
  checkout (stored on the order; migration `0007`) and can upload bank-transfer
  receipts with the order's tracking link. Coupons work for guests; loyalty
  points need an account. Placing orders is rate limited. Also fixed: the
  checkout city select could show "Select city…" while a city was already chosen.
- Redesign phase 8: new home page with a "Deliver to" city finder, a same-day
  rail for the chosen city (honest cutoff countdown), icon category tiles,
  "How it works" and a trust strip. Footer and home copy no longer promise a
  money-back guarantee or on-time delivery, since no refund policy is
  published yet (docs/questions.md Q17).
- Redesign phase 9: the confirmation page leads with bank-transfer details
  (with copy buttons) and receipt upload, explains what happens next, and lets
  buyers share the tracking link. Order timeline fixed: completed orders showed
  no progress and cancelled ones an empty bar. Short order numbers everywhere.
  Branded 404, error and loading screens.
- Redesign phase 10: product images on known hosts are optimised (AVIF/WebP,
  resized). Other hosts still render. New `NEXT_PUBLIC_IMAGE_HOSTS`.
- Redesign phase 11 (ADR 0005): Urdu/RTL readiness. next-intl with a cookie
  locale, `<html lang dir>`, logical CSS throughout, Urdu font fallback, and the
  site chrome translated. Urdu stays behind `NEXT_PUBLIC_ENABLE_URDU` (off).
- E2E suite run against the real stack (8 passed, 1 skipped, stable over 8 runs).
  It exposed and fixed three bugs:
  - A 422 validation error crashed the login, register and checkout pages.
  - Input typed, or a tap on Add to Cart, before the page hydrated was lost.
  - Every add to cart opened the modal cart drawer on top of the confirmation toast.

### Added
- Production dependency audit: bumped `next` 15.5.19 → 15.5.26 (fixes two
  critical unauthenticated RCE advisories), and backend `anyio`,
  `cryptography`, `h2`, `pyasn1`, `pydantic-settings`, `starlette` to their
  latest patched versions (28 known CVEs closed; see `docs/production-gaps.md`
  for the pre-fix audit and `docs/runbook.md` for outstanding infra items).
- Fixed `pnpm-workspace.yaml`'s `allowBuilds` block, which had been left with
  literal placeholder strings (`"set this to true or false"`) instead of
  booleans — this silently made every `pnpm install` block native builds for
  `sharp`/`esbuild`/`core-js`/`unrs-resolver` and would fail CI-adjacent
  installs going forward.
- This `CHANGELOG.md`, reconstructed from git history (Definition of Done
  requires one; none existed previously).

### Fixed
- Web CSP `connect-src` now lists the API origin instead of the full
  `/api/v1` URL. A path without a trailing slash matches only that exact URL,
  so browsers were blocking every API call (sign-in, cart, checkout).
- Vendors can no longer fulfil unpaid orders: non-COD legs are rejected with
  409 until payment is verified, and the vendor queue shows "Awaiting payment".
- Fulfilment status is forward-only (stages may be skipped, never reversed);
  delivered and failed are final; cancelled, refunded and on-hold orders are
  frozen; completed orders are no longer overwritten by the fulfilment sync.
  The vendor queue now shows the API's reason when an update is rejected.
- Order confirmations are queued again: the outbox insert used
  `:payload::jsonb`, which broke bind parsing, and the error was swallowed.
  It now uses `CAST(... AS jsonb)` and failures are logged.
- Bank-transfer receipt upload sends the in-memory access token instead of
  reading a cookie that never existed. Storage failures return 503 instead of
  500, and `start.sh` creates the private MinIO bucket.
- Search works: `/search` queries Meilisearch through the service layer, loads
  results from the database (so inactive products never appear), and falls back
  to a database match when Meilisearch is down. The search page uses it instead
  of filtering the first 48 products in the browser. `start.sh` now passes
  `--env-file .env` to Compose (the Meilisearch key never matched) and rebuilds
  the index with the new `scripts/reindex_search.py`.
- The public vendor storefront (`/vendor/[slug]`) no longer requires a vendor
  login; only the portal routes are protected.
- Reloading `/admin` no longer bounces admins to the login page.
- Deactivated products return 404 on their public page, and the admin toggle
  keeps the search index in step.
- Missing FX rates no longer default to 1: that recorded rupee totals as
  pounds (a Rs 5,850 order as £5,850). Without a rate the charge is in PKR, and
  COD and bank transfers are always charged in PKR.
- Loyalty points are worth PKR 1 each at checkout, as decided in
  docs/questions.md Q9. They were worth PKR 100 (100% cashback).
- A blank greeting message now clears the card instead of storing "".
- The "Shop cakes" hero button was white text on a white fill; it is now
  transparent over the green hero.
- The role cookie that page routing relies on is cleared on logout and when a
  refresh fails, and re-synced on every successful refresh.
- Guest page loads no longer call /auth/refresh (which logged a 401 in the
  console on every page); the session check only runs when a session cookie
  exists. Added a site icon, which removes the remaining favicon 404.
- Rate-limit counters live in Redis under a `tahaif-rl` prefix, so limits are
  shared by all API workers and survive restarts; if Redis is down the limiter
  falls back to per-process counting instead of failing requests.
- Deleting an account also deletes the buyer's saved addresses.
- The database session now commits before the response is sent. FastAPI's
  default dependency scope committed after the response was on the wire, so a
  refresh sent right after login could miss the new token, and a failed commit
  would still have reached the client as a success.
- Login keeps working when Redis is down: the brute-force IP ban fails open and
  logs a warning instead of returning 500.
- Admins open bank-transfer receipts through 15-minute signed links; the stored
  object URL was refused by the private bucket (403). S3 requests now use SigV4
  with a configurable `S3_REGION`.
- Behind a proxy every request looked like it came from the proxy, so login
  rate limits and the IP ban applied to all buyers at once; the ban also
  trusted a client-supplied X-Forwarded-For. Client IPs now come from the
  entry appended by `TRUSTED_PROXY_HOPS` trusted proxies.
- Nothing ran the background jobs, so queued confirmations were never sent and
  FX rates never refreshed. New arq worker (`app.workers.main`) runs from the
  container start script and `start.sh`; the Docker image now includes
  `scripts/` (also needed for the search reindex).
- The outbox sends and commits one message at a time, so a restart never
  re-sends mail, and failures retry on later runs instead of burning all
  attempts at once. Unconfigured Twilio now fails instead of marking SMS sent.

### Added
- North-Star checkout: greeting-card message on the product page and editable
  in the cart; coupon box and loyalty-points toggle at checkout, previewed by
  `POST /checkout/quote` (new `coupon_code`, `use_loyalty_points`,
  `payment_method` parameters and discount fields); send to a saved address.
- Currency choice in the header with approximate prices, saved to the profile;
  public `GET /fx-rates`; orders expose `total_charged`.
- My Account page (profile, currency, data export, account deletion) and
  Addresses page (add, edit, delete, default), replacing "Coming soon".

## 2026-07-22 — Deploy hardening & infra fixes
- CI: added Playwright e2e job for the 5 critical flows.
- Fixed pnpm workspace build context and API health-check path.
- Fixed API Dockerfile `WORKDIR` bug; added Render Blueprint and Railway config
  as alternate deploy targets.
- Tightened mypy/ruff compliance across endpoints and workers.
- Added checkout test coverage: coupons, loyalty burn, variant stock,
  idempotency.
- Fixed a checkout bug: notification-outbox enqueue now guarded with a
  SAVEPOINT so a failed notification write can't roll back the order.
- Fixed admin dashboard reading the wrong auth-store field for the access
  token.
- Documented the Railway backend deploy decision; updated `docs/runbook.md`.
- `.env`/`.vercel/` local files properly gitignored at both repo root and
  `apps/web`.

## 2026-06-14/15 — Phases 1–6 (full build-out)
This was the primary build phase; all six planned phases landed in rapid
succession:
- **Phase 1** — auth & users backend (JWT, OAuth, register/login).
- **Phase 2** — catalog, cart & order backend + Next.js 15 frontend scaffold;
  occasions API, city filter, 81% backend test coverage.
- **Phase 3** — cart, checkout, order tracking; 85% test coverage.
- **Phase 4** — vendor portal (fulfillments, profile, products).
- **Phase 5** — loyalty points, reviews, coupons, banners, testimonials.
- **Phase 6** — hardening pass: perf, a11y, security headers, load-test
  config, deploy config.

Follow-up fixes closing gaps found in the 2026-06-14 production-readiness
audit (`docs/production-gaps.md`):
- Idempotency key enforcement on order placement (migration 0006).
- Stock validation and decrement at checkout; delivery lead-time validation;
  FX conversion and coupon/loyalty-burn wired into checkout.
- S3 proof-of-payment upload endpoint + idempotency key wiring.
- Admin backend API: orders, payment verification, products, FX overrides,
  coupons, users — and the admin frontend replaced its "Coming soon" stub
  with a live order-management dashboard.
- Twilio client, notification outbox worker, and daily FX-rate worker.
- Security: CSP header, HSTS `preload` directive, audit log, brute-force IP
  ban, GDPR export/delete endpoints.
- Newsletter subscribe/confirm with double opt-in.
- Bank IBAN moved out of source into env vars; proof upload added to the
  checkout success page.
- PostHog analytics (pageview, cart, checkout events); JSON-LD, dynamic
  sitemap, and robots.txt for SEO.
- Playwright e2e specs for the 5 critical user flows.
- `docs/runbook.md` (production operations runbook).

## 2026-06-09 — Phase 0
- Monorepo scaffold: Docker Compose, CI skeleton, FastAPI + Next.js
  hello-world.
