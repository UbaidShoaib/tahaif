# ADR 0016 — Slot Layouts, Deals and Cutouts for Build-Your-Own Buckets

**Date:** 2026-11-30
**Status:** Accepted (extends ADR 0014)

## Context

The first builder (ADR 0014) showed every item as the same square photo tile
floating on a blank canvas. Nothing was drawn around them, a rose took as much
room as a teddy bear, "full" was only an item count, and a builder could not
come with anything in it. The arrangement was also dropped when the bucket went
into the cart, so the shop only saw "2 × Red Rose".

We want items to look like real things sitting in real places in a real
container, and we want deals: a hamper that already has some items in it.

## Decision

1. **Slots.** A builder may define slots (`builder_slots`): a named point in the
   container (`x`, `y` as 0–1 fractions, where the item stands), a size
   (`s`/`m`/`l`), a layer (`z`), a tilt, and optionally the roles it takes.
   One slot holds one item. An item fits a slot of its own size or larger.
   A builder with at least one active slot is *slotted*; with none it keeps the
   free placement of ADR 0014, so nothing changes until an admin adds places.
2. **Capacity is the slots.** In a slotted builder quantity is always 1 per
   piece; the bucket is full when no free slot fits. `builder_max_items` and
   the per-item `max_qty` still apply on top.
3. **The server places.** `add` and `move` carry an optional `slot_id`. Without
   one, `add` uses the smallest free slot that fits (so tap-to-add still works
   and a small item doesn't use up a large place). Moving onto an occupied slot
   is refused (no swap in v1). A piece's position is always read from its slot,
   so an admin's layout fix shows in open buckets at once.
4. **Deals are presets on slots.** A slot may name a preset item
   (`preset_component_id`). A new bucket starts with the presets in place.
   - `preset_locked = true`: *included*. It can't be moved or removed, costs
     the buyer nothing (the base price covers it), and doesn't count towards
     `builder_min_items`.
   - `preset_locked = false`: *suggested*. A normal, priced item the buyer may
     remove or replace.
   `clear` puts the bucket back to its presets. A "deal" is therefore just a
   builder product with presets; there is no separate deal entity.
5. **Sizes and cutouts live on the builder item** (`builder_components.size`,
   `cutout_url`, `cutout_source`, `cutout_status`), not the product: size is
   relative to the container it goes in.
6. **Two-layer container art.** `products.builder_art_back_url` is drawn behind
   the items and `builder_art_front_url` (the rim, transparent above it) over
   them; that overlap is what makes items look like they are inside. With no
   upload, a built-in SVG basket or wrap in the brand colours is used.
7. **Cutouts: by hand or automatic.**
   - Admins upload a transparent PNG/WebP. A hand-made cutout is never replaced
     automatically.
   - With `CUTOUT_AUTO_ENABLED=true`, new builder items (and "Make
     automatically") are marked `pending`; the worker's `make_cutouts` cron
     removes the photo's background with `rembg` (model `u2netp`) and stores a
     PNG. The worker only reads photos from our own storage (`products/` under
     `S3_PUBLIC_URL`); it never fetches a URL someone typed in. Anything else,
     or a worker without `rembg`, ends as `failed` and the admin uploads one.
   - `rembg` is the optional `cutout` extra (`uv sync --extra cutout`); it pulls
     in onnxruntime, so it is not in the default image. See the runbook note
     below before turning the flag on.
   - No cutout at all: the item is drawn as a photo tile, scaled by its size.
   All artwork is stored under `products/`, the one public prefix (ADR 0011).
8. **The layout is kept on the order.** `add_to_cart` copies a `layout`
   (container art + each piece's slot label, position, size, image, cutout and
   `included`) into the cart line's `customization`, next to `components`.
   `components` is now one line per product and per included/chosen. Orders
   expose it as `bucket_layout`; the vendor and admin order views draw it as a
   numbered assembly guide.
9. **Pieces from before a builder had slots** (or whose slot was deleted) are
   settled on read: split to one item each and given a free slot that fits.
   Any left over stay loose (`slot_id` null), are flagged in the builder, and
   block checkout until removed.

## Consequences

- No 3D and no physics: positions come from the admin's layout, which keeps the
  result tidy, cheap on phones, and the same on every screen.
- Slot layouts are per builder and set by admins only (as builders already are).
- Bouquets with 30 stems don't suit one-slot-per-item; the seeded bouquet stays
  on free placement. A slotted bouquet works for small counts (the admin's
  ready-made layout has 7 places).
- Included items are free to the buyer, so the deal's base price must cover
  them; nothing checks that.
- **Enabling automatic cutouts in production:** the worker runs inside the API
  container (`RUN_WORKER_IN_API=1`), so the `cutout` extra has to be installed
  in `infra/Dockerfile.api` (roughly +300 MB) before setting
  `CUTOUT_AUTO_ENABLED=true`. Until then the flag stays off and cutouts are
  uploaded by hand.

## Not done

- Swapping two items by dropping one on the other.
- Vendors setting up their own layouts.
- Builder strings are still hard-coded English (no `messages/*.json` keys).

## Addendum (2026-12-02): the "deal" kind

A third builder kind, `deal`, models what the shop actually sells: several gifts arranged on its counter
(a flower piece, a cake, balloons, a soft toy, treats) rather than items packed into one container.

- **Scene, not container.** The built-in art is a shop counter with shelves behind it; nothing is drawn in
  front, because items stand on the counter instead of sitting inside a rim.
- **The shop's name is on the sign.** `BuilderRead.shop_name` carries the vendor's name and the scene draws it
  on a lit sign, so the brand comes from data and stays white-label (ADR 0006). No name, no sign.
- **One place per kind of gift.** Five new item roles (`flowers`, `cake`, `balloons`, `toy`, `treat`) pair
  with `accepts_roles` on the places, so a cake can only go where the cake goes.
- **Real items.** Cut-outs are made from the shop's own photos with background removal done offline and
  checked by eye; an item hidden behind another in every photo cannot be cut out and needs its own photo.

Uploaded container artwork still overrides the built-in scene, as for the other kinds.

## Addendum (2026-12-16): picking, swapping and a builder that works on a poor connection

With 77 items in the deal, the builder was rebuilt around choosing rather than around a list.

- **Swap, don't refuse.** `add` takes `replace: true`: when the place is taken (or none that fits is free) the
  item sitting there gives way, in `slot_id` if given, else in the snuggest place that fits. An item that comes
  with the deal is never pushed out. Picking a second cake therefore changes the cake. This partly lifts
  "no swap in v1" (decision 3); dropping one item onto another is still not a swap.
- **The picker.** One tab per role, in the order a gift is put together (`rolesOf`), each a grid of photo
  cards that add, swap in or remove; a search across every tab and a price sort once there are nine items or
  more. Tapping an empty place opens the tab for what goes there; tapping an item in the picture selects it,
  and the next pick takes its place. Dragging from the list is offered to mice only: on a touch screen it
  would fight scrolling.
- **REST first, socket second.** The bucket is loaded over REST as soon as the page opens, and while the
  WebSocket is down edits go through `POST /buckets/{id}/edits`, which now also publishes to the bucket's
  channel so people on the socket see them. A network that blocks WebSockets can still build and check out;
  it only loses seeing other people's changes as they happen. A wrong or expired link says so.
- **A draft is resumed.** The browser remembers its unfinished bucket per builder (`localStorage`,
  `builder-draft:<slug>`); opening the builder again carries on with it while it is still a draft, including
  after the line is taken back out of the cart.
- **Catalogue products as items.** The shop's own bouquets go in at their catalogue price with a cut-out
  made from the product photo (`apps/web/public/builder/items/<product slug>.webp`, migration 0032).
  18 Layers cakes followed the same way (migration 0033), once another shop's items were allowed
  (ADR 0014 addendum of the same date).
- **The cart line lists what is inside** (`CartItemRead.bucket_contents`).

