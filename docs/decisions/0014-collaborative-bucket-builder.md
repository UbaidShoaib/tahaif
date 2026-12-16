# ADR 0014 — Build-Your-Own Buckets, Edited Together Live

**Date:** 2026-10-20
**Status:** Accepted

## Context

Buyers want to make their own gift: a hamper of chosen items, or a bouquet built
stem by stem with wrapping and ribbon. Diaspora families often send one gift
together (siblings in the UK and Canada for their mother), so several people
should be able to build the same bucket at once and see each other's changes.

Prior art (researched 2026-10-20): gift-box builders (Giftship, BoxBuilder for
WooCommerce) are step lists with min/max rules, not drag-and-drop; Interflora's
"My Interflora Creation" drags stems into a window with a running total; group
gifting (Shareagift, shared carts) has one payer. Nobody we found combines a gift
builder with live multi-person editing, so the real-time part follows Figma's
server-ordered multiplayer and DoorDash-style shared group orders.

## Decision

1. **A builder is a product.** `products.builder_kind` (`hamper` | `bouquet`)
   marks a base (basket, wrap) whose `base_price_pkr` is the container price, with
   `builder_min_items` / `builder_max_items`. `builder_components` lists the
   products that may go in it, with a `role` (item, stem, filler, wrap, ribbon) and
   a per-component `max_qty`. Components come from the base's vendor, so a bucket is
   one fulfillment leg.
2. **A bucket is a server-owned list.** `custom_buckets.state` is the placed pieces
   (component, qty, position as 0–1 fractions, rotation, z). Every edit (`add`,
   `move`, `set_qty`, `remove`, `clear`) is validated against the current state and
   bumps `version`. Edits are applied in arrival order under a row lock. They name
   pieces by key, so concurrent edits rarely conflict; an edit to a piece someone
   else just removed gets a 409 / `reject` with the fresh bucket. No CRDT: the data
   is a short list and the server is always reachable while editing.
3. **Access by link.** Creating a bucket returns a share token once; only its
   sha256 is stored. Anyone holding id + token can view and edit. Buckets expire
   after 30 days.
4. **Live editing over a WebSocket** at `/api/v1/buckets/{id}/ws?t=&name=`. After
   each accepted edit the full bucket (small) is published on Redis channel
   `bucket:{id}`, so sockets held by every API worker receive it. Presence is a
   Redis hash with a 30s freshness window refreshed by pings; cursors are
   broadcast but never stored. At most 10 editors per bucket and 20 messages a
   second per socket.
5. **Prices come from the server.** Totals are computed from DB prices. When the
   bucket goes into the cart, its components and their prices are copied onto the
   cart line's `customization`, with `components_total_pkr`; `cart_service._unit_price`
   adds that to the base price, and checkout copies `customization` to the order
   item. Bucket lines are never merged with other lines.
6. **One payer.** A bucket started by a signed-in buyer can be checked out only by
   them; a guest-started bucket by whoever holds the link. Once in a cart the bucket
   is locked.
7. **Phones first.** Every palette item has a tap-to-add button (also the keyboard
   path); drag-and-drop (`@dnd-kit/core`, with pointer, touch and keyboard sensors)
   is the extra on bigger screens.

8. **Set up in the admin** (Catalog → Build-your-own, and the Build-your-own
   section of any product): make a product a hamper or bouquet builder, set
   least/most items, and add, edit, reorder, switch off or remove items. Each
   change is audit-logged (`builder.*`). Rules enforced on the server: items come
   from the builder's shop, a builder can't contain itself or another builder,
   least ≤ most.
9. **Items may be hidden products.** A single stem or a ribbon isn't sold on its
   own: it can stay hidden from the shop and search and still be offered in a
   builder, where the item's own switch decides. A builder with no items can't be
   started and isn't listed.
10. **A builder base isn't sold on its own.** Adding it to the cart directly is a
    409 pointing at `/build/{slug}`; its product page shows *Start building*
    instead of sizes and Add to cart; it's left out of the WhatsApp catalog and
    bot. Live builders with items are listed at `GET /builders` and on the home page.

## Consequences

- Component prices are fixed when the bucket enters the cart (a price change
  afterwards doesn't reach that line). Regular products are repriced live.
- Component products are ordinary products; component stock isn't decremented at
  checkout (they are made-to-order florist/hamper stock for now).
- Caddy proxies WebSockets with no extra config; Cloudflare must have WebSockets
  enabled (on by default).

## Addendum (2026-12-16): items from another shop

Decided by the owner: a builder may hold another shop's products. The first case is the Bouquet Bar
deal, which now offers 18 Layers cakes (migration 0033).

- **The rule now.** An item comes from the builder's own shop, or from another shop when the item is
  delivered in a city the builder is delivered in (`BuilderRepository.share_a_city`). Anything else is
  still refused.
- **Still one delivery.** The bucket stays one cart line and one order line of the builder's shop. That
  shop collects the other shop's item and delivers the lot. No second fulfilment leg is made, and the
  other shop is not notified or paid by the platform: the builder's shop buys the item from it.
- **The buyer and the packer are told.** `BuilderComponentRead.shop` carries the other shop's name (null
  for the builder's own items); the picker shows "by Layers" and finds the item by that name. The line's
  frozen `components` carry `shop` too, so `bucket_contents` reads "1 × Lotus Cake (Layers)" in the cart,
  the order and the vendor's packing view.
- **Price.** As for every item: the product's catalogue price when the bucket goes in the cart.
- **Not done.** The admin's builder screen still lists only the builder's own shop's products to add.
  Another shop's item is added through the API (`POST /admin/products/{id}/builder/components`) or a
  data migration. An item whose own shop stops delivering in the city stays in the builder until it is
  switched off there.

