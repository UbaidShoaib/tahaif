# Phase 10 — Build-Your-Own Buckets

Design and rationale: ADR 0014. Status: **deployed (2026-10-26).**

## What's in it

| Slice | Where |
|---|---|
| Models + migration `0021` + seed (one bouquet and one hamper builder at Premium Florist Karachi) | `app/models/bucket.py`, `scripts/seed.py` |
| Bucket service and REST | `app/services/bucket_service.py`, `app/api/v1/endpoints/buckets.py` |
| WebSocket + Redis fan-out and presence | `app/core/realtime.py`, `buckets.py` (`bucket_socket`) |
| Cart/checkout pricing; contents on buyer, vendor and admin order views | `cart_service.bucket_extra_pkr` / `bucket_contents`, `checkout_service` |
| Admin set-up: Catalog → Build-your-own list; Build-your-own section on the product page | `builder_admin_service.py`, admin endpoints `/admin/builders`, `/admin/products/{id}/builder[/components/{id}]`; `components/admin/BuilderEditor.tsx`, `BuilderList.tsx` |
| Storefront entry: home "Build your own" strip, *Start building* on the base's product page | `GET /builders`, `app/page.tsx`, `app/p/[slug]/page.tsx` |
| Web builder | `/build/[slug]` (start), `/build/b/[id]?t=` (shared editing), `components/builder/`, `stores/bucket.store.ts`, `hooks/useBucketSocket.ts` |

## Slot layouts and deals (ADR 0016, 2026-11-30)

Status: **deployed (2026-11-30).** Migration `0024`. The sample hamper got its layout on 2026-12-02 through the
data migration `0025_sample_hamper_layout.py` (eight places: two large at the back, four medium, two small at the
front; drawn cutouts in `apps/web/public/builder`). The migration never overwrites a layout or cutout set in admin.
The sample bouquet followed the same day (`0026_sample_bouquet_layout.py`): twelve stem places in a fan, three for
greenery, one for a ribbon, and the kraft wrap as an included item shown as a tag. Slot layers now go up to 1199;
1101 and above is drawn in front of the container's front layer (used by the ribbon and the tag).
Both sample builders and their items were hidden with the rest of the sample catalogue on 2026-12-02 (migration
`0027`), so **no builder is live** until one is set up with real items and prices; the layouts are kept.

**Build Your Own Deal** (2026-12-02, migration `0028`, ADR 0016 addendum) is the live builder: kind `deal`, a
counter scene with the shop's name on the sign, seven places and twelve items. Ten items are cut-outs from the
shop's photos (`apps/web/public/builder/deal`); Small Teddy and Chocolate Box use drawings until photos exist.
**All its prices are placeholders** entered for testing; the real ones come from the shop's price sheet.
Migration `0029` added 34 more items (46 in all). Nine of them are existing catalogue products reused at their
real prices; every other price is still a placeholder. The left treat place became a large one for bouquets and hampers.

**Rebuilt for choosing (2026-12-16, ADR 0016 addendum, migration `0032`).** The deal now has 77 items: the shop's
31 catalogue bouquets and rose boxes were added at their real prices, each with a cut-out from its product photo
(`apps/web/public/builder/items`), and are listed first. The other 46 are unchanged, and **37 of those still carry
placeholder prices**. The places were spread out so the cake and flowers are not hidden. The screen is a picture
that stays in view, a tabbed picker with search and sort, swap instead of "No space", a bar with the total and
checkout along the bottom on phones, and a draft that is resumed. It loads and edits over REST when the WebSocket
is unavailable.

**Bakery cakes (2026-12-16, ADR 0014 addendum, migration `0033`).** 18 Layers cakes were added at their catalogue
prices, with cut-outs from their photos, ahead of the five older cake items: 95 items in all. They belong to
another shop, which is now allowed when the item is delivered in the builder's city; the builder's shop collects
them, so the deal is still one delivery. The picker shows "by Layers" and the cart and order lines name the bakery.

| Slice | Where |
|---|---|
| Picker, swap, tap a place or an item | `components/builder/ItemPicker.tsx`, `BucketBuilder.tsx`, `pickAction` / `rolesOf` in `lib/buckets.ts`, `AddOp.replace` and `_Builder.make_room` in `bucket_service.py` |
| REST-first load, REST edits while offline, resumed draft | `hooks/useBucketSocket.ts`, `stores/bucket.store.ts`, `app/build/[slug]/page.tsx`, `rememberDraft` / `recallDraft` |
| Contents on the cart line | `CartItemRead.bucket_contents`, `components/cart/CartItemRow.tsx` |
| Slots, item sizes, cutouts, container art | `app/models/bucket.py` (`BuilderSlot`), `products.builder_art_*_url`, migration `0024_builder_slots.py` |
| Slot rules, presets, included items, layout snapshot | `bucket_service.py` (`_Builder.settle`, `_apply_slotted`, `add_to_cart`) |
| Admin: slots, art and cutout endpoints | `builder_admin_service.py`; `/admin/products/{id}/builder/slots[/{id}]`, `/art/{back\|front}`, `/components/{id}/cutout[/generate]` |
| Automatic cutouts (off by default) | `app/workers/cutout_tasks.py`, `make_cutouts` cron, `CUTOUT_AUTO_ENABLED`, `cutout` extra |
| Layered canvas: container art, slots, sized cutouts, drop-in motion | `components/builder/BucketCanvas.tsx`, `ContainerArt.tsx`, `PieceImage.tsx` (`PieceVisual`) |
| Admin layout editor (click to add, drag to move, presets, ready-made layouts) | `components/admin/SlotLayoutEditor.tsx`, cutout row in `BuilderEditor.tsx` |
| Assembly guide on vendor and admin orders | `components/builder/BucketLayoutView.tsx`, `bucket_layout` on order items |
| Seed | `build-your-own-hamper` gets 5 places; new `teddy-treats-deal-hamper` (teddy included, chocolate box suggested). The bouquet stays on free placement |

Setting up a deal: Catalog → product → Build-your-own → set each item's size →
"Start with a ready-made layout" (or click the picture) → choose a place →
"Starts with" an item → tick "Included in the deal" to lock it.

## API

- `GET /builders/{slug}`: base + components
- `POST /buckets` `{builder_slug}`: returns `share_token` once
- `GET /buckets/{id}?t=` · `POST /buckets/{id}/edits?t=` `{edit}` · `POST /buckets/{id}/cart?t=`
- `WS /buckets/{id}/ws?t=&name=`: message types in the endpoint docstring

## Not yet

- Playwright two-browser flow (needs the web + API stack running in CI)
- Occasion pages don't link to builders yet (the home page does)
- Automatic cutouts in production: the `cutout` extra isn't in `infra/Dockerfile.api` yet (ADR 0016)
- Swapping two items by dropping one on the other; slotted bouquets with many stems
- Real prices for the 37 placeholder-priced deal items
- Adding another shop's item from the admin's builder screen: it only lists the builder's own shop's products,
  so those go in through the API or a migration (ADR 0014 addendum)
- Builder strings are still English only (no `messages/*.json` keys)
