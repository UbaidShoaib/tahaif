"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  closestCenter,
  pointerWithin,
  rectIntersection,
  useSensor,
  useSensors,
  type CollisionDetection,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { MessageCircle, ShoppingBag, Wifi, WifiOff } from "lucide-react";
import { useBucketSocket } from "@/hooks/useBucketSocket";
import { bucketsApi, bucketShareUrl, clamp01, groupPieces, visiblePieces, type BucketEdit } from "@/lib/buckets";
import { ApiError } from "@/lib/api";
import { syncGuestCartToken } from "@/lib/guest-cart";
import { useAuthStore } from "@/stores/auth.store";
import { useBucketStore } from "@/stores/bucket.store";
import { useCartStore } from "@/stores/cart.store";
import { Price } from "@/components/money/Price";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { toast } from "@/components/ui/toast";
import { BucketCanvas, CANVAS_ID } from "./BucketCanvas";
import { ComponentPalette } from "./ComponentPalette";
import { PieceImage, PieceVisual } from "./PieceImage";

/**
 * Where a drag lands. Inside the canvas, the nearest place that takes the item
 * wins (places that don't fit are switched off, so they're never chosen), which
 * makes items snap; with no such place, or with free placement, it's the canvas.
 */
const snapToSlot: CollisionDetection = (args) => {
  const within = args.pointerCoordinates ? pointerWithin(args) : rectIntersection(args);
  const canvas = within.filter((c) => c.id === CANVAS_ID);
  if (canvas.length === 0) return [];
  const slots = args.droppableContainers.filter((c) => String(c.id).startsWith("slot:") && !c.disabled);
  const nearest = slots.length ? closestCenter({ ...args, droppableContainers: slots }) : [];
  return nearest.length ? nearest.slice(0, 1) : canvas;
};

export function BucketBuilder({ bucketId, shareToken }: { bucketId: string; shareToken: string }) {
  const router = useRouter();
  const { user, accessToken } = useAuthStore();
  const name = user?.full_name?.split(" ")[0] || "Guest";
  const { send, sendCursor } = useBucketSocket(bucketId, shareToken, name);
  const { bucket, pending, editors, cursors, you, connection, lastReject } = useBucketStore();
  const [dragging, setDragging] = useState<{ image: string | null; cutout: string | null } | null>(null);
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    if (lastReject) toast({ title: "Couldn't make that change", description: lastReject.detail, variant: "error" });
  }, [lastReject]);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 150, tolerance: 6 } }),
    useSensor(KeyboardSensor),
  );

  const pieces = useMemo(
    () => (bucket ? visiblePieces(bucket.pieces, pending, bucket.builder.slots) : []),
    [bucket, pending],
  );

  if (!bucket) {
    return <p className="py-16 text-center text-muted-foreground" aria-live="polite">Opening your bucket…</p>;
  }

  const locked = bucket.status !== "draft";
  const offline = connection !== "live";
  const kind = bucket.builder.kind;
  const slotted = bucket.builder.slots.length > 0;

  const edit = (e: BucketEdit) => {
    if (!send(e)) toast({ title: "You're offline", description: "Reconnecting — try again in a moment.", variant: "error" });
  };

  const onDragStart = ({ active }: DragStartEvent) => {
    const data = active.data.current as { componentId?: string } | undefined;
    const component = bucket.builder.components.find((c) => c.product_id === data?.componentId);
    setDragging(component ? { image: component.image, cutout: component.cutout } : null);
  };

  const onDragEnd = ({ active, over }: DragEndEvent) => {
    setDragging(null);
    const data = active.data.current as { componentId?: string; pieceKey?: string } | undefined;
    if (slotted) {
      if (!over) return;
      const slotId = String(over.id).startsWith("slot:") ? String(over.id).slice(5) : undefined;
      // Dropped in the container but on no particular place: the server picks one that fits.
      if (data?.componentId) edit({ op: "add", component_id: data.componentId, slot_id: slotId });
      else if (data?.pieceKey && slotId) edit({ op: "move", key: data.pieceKey, slot_id: slotId });
      return;
    }
    const rect = active.rect.current.translated;
    if (!over || over.id !== CANVAS_ID || !rect) return;
    const x = clamp01((rect.left + rect.width / 2 - over.rect.left) / over.rect.width);
    const y = clamp01((rect.top + rect.height / 2 - over.rect.top) / over.rect.height);
    if (data?.componentId) edit({ op: "add", component_id: data.componentId, x, y });
    else if (data?.pieceKey) {
      const top = Math.max(0, ...pieces.map((p) => p.z));
      edit({ op: "move", key: data.pieceKey, x, y, z: top + 1 });
    }
  };

  const addAtRandom = (componentId: string) => {
    // With slots the server puts it in the snuggest free place that fits.
    if (slotted) return edit({ op: "add", component_id: componentId });
    // Tap-to-add: scatter around the middle so pieces don't stack exactly.
    const jitter = () => clamp01(0.5 + (Math.random() - 0.5) * 0.5);
    edit({ op: "add", component_id: componentId, x: jitter(), y: jitter() });
  };

  const addToCart = async () => {
    setAdding(true);
    try {
      const cart = await bucketsApi.addToCart(bucketId, shareToken, accessToken);
      syncGuestCartToken(cart, !!accessToken);
      useCartStore.setState({ cart });
      // The server has locked the bucket; show that here without waiting for a reload.
      useBucketStore.setState((st) => (st.bucket ? { bucket: { ...st.bucket, status: "in_cart" } } : st));
      toast({ title: "Added to your cart", action: { label: "View cart", onClick: () => router.push("/cart") } });
    } catch (err) {
      toast({
        title: "Couldn't add to cart",
        description: err instanceof ApiError ? err.detail : "Please try again.",
        variant: "error",
      });
    } finally {
      setAdding(false);
    }
  };

  const shareUrl = typeof window === "undefined" ? "" : bucketShareUrl(window.location.origin, bucketId, shareToken);
  // Items that come with the deal don't count towards the minimum.
  const chosen = pieces.filter((p) => !p.locked).reduce((n, p) => n + p.qty, 0);
  const short = chosen < bucket.builder.min_items;
  const filled = bucket.slots_total - bucket.slots_free;
  const loose = slotted && pieces.some((p) => p.slot_id === null);

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={snapToSlot}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onDragCancel={() => setDragging(null)}
    >
      <div className="container mx-auto max-w-6xl px-4 py-6">
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-h1">{bucket.builder.name}</h1>
            <p className="text-sm text-muted-foreground">
              Build it together: everyone with the link sees changes live.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <ul aria-label="People editing" className="flex -space-x-2">
              {editors.map((e) => (
                <li
                  key={e.id}
                  title={e.id === you ? `${e.name} (you)` : e.name}
                  className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold text-white ring-2 ring-background"
                  style={{ background: e.color }}
                >
                  {e.name.slice(0, 1).toUpperCase()}
                  <span className="sr-only">{e.id === you ? `${e.name} (you)` : e.name}</span>
                </li>
              ))}
            </ul>
            <span role="status" className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              {offline ? <WifiOff aria-hidden className="h-4 w-4" /> : <Wifi aria-hidden className="h-4 w-4" />}
              {connection === "live" ? "Live" : connection === "connecting" ? "Connecting…" : "Offline"}
            </span>
          </div>
        </header>

        {locked && (
          <p role="status" className="mb-4 rounded-lg border bg-muted p-3 text-sm">
            This bucket is in a cart, so it can&apos;t be changed any more.
          </p>
        )}

        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
          {/* On phones both columns dissolve (contents) and are re-ordered: basket, items to add,
              what's inside, then the total. Adding an item is then visible without scrolling back. */}
          <div className="min-w-0 space-y-4 max-lg:contents">
            <div className="min-w-0 space-y-4 max-lg:order-1">
            <BucketCanvas
              builder={bucket.builder}
              pieces={pieces}
              editors={editors}
              cursors={cursors}
              you={you}
              disabled={locked || offline}
              onRemove={(key) => edit({ op: "remove", key })}
              onMoveToSlot={(key, slotId) => edit({ op: "move", key, slot_id: slotId })}
              onPointer={sendCursor}
            />

            {slotted && (
              <div>
                <div className="mb-1 flex justify-between text-xs text-muted-foreground">
                  <span aria-live="polite">
                    {bucket.slots_free === 0 ? "Your " + kind + " is full" : `${filled} of ${bucket.slots_total} places filled`}
                  </span>
                  {!locked && pieces.some((p) => !p.locked) && (
                    <button type="button" className="underline" disabled={offline} onClick={() => edit({ op: "clear" })}>
                      Start over
                    </button>
                  )}
                </div>
                <div
                  role="progressbar"
                  aria-label="Places filled"
                  aria-valuemin={0}
                  aria-valuemax={bucket.slots_total}
                  aria-valuenow={filled}
                  className="h-1.5 overflow-hidden rounded-full bg-muted"
                >
                  <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${(filled / bucket.slots_total) * 100}%` }} />
                </div>
              </div>
            )}
            {loose && !locked && (
              <p role="alert" className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm">
                Some items no longer fit in this {kind}. Remove them to continue.
              </p>
            )}

            </div>
            {slotted && pieces.length > 0 && (
              <section aria-labelledby="contents-heading" className="max-lg:order-3">
                <h2 id="contents-heading" className="mb-2 text-sm font-semibold">In your {kind}</h2>
                <ul className="divide-y rounded-lg border">
                  {groupPieces(pieces).map((g) => (
                    <li key={g.id} className="flex items-center gap-3 p-2">
                      <span className="relative h-10 w-10 shrink-0 overflow-hidden rounded bg-muted">
                        <PieceImage src={g.image} sizes="40px" />
                      </span>
                      <span className="min-w-0 flex-1 truncate text-sm">
                        {g.name}
                        {g.locked && g.pieces.length > 1 && ` × ${g.pieces.length}`}
                      </span>
                      {g.locked ? (
                        <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">Included</span>
                      ) : (
                        <>
                          <Price pkr={g.unitPricePkr * g.pieces.length} className="text-sm" />
                          {!locked && (
                            <QuantityStepper
                              value={g.pieces.length}
                              itemName={g.name}
                              pending={offline}
                              onChange={(qty) =>
                                qty > g.pieces.length
                                  ? edit({ op: "add", component_id: g.pieces[0].component_id })
                                  : edit({ op: "remove", key: g.pieces[g.pieces.length - 1].key })
                              }
                            />
                          )}
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {!slotted && pieces.length > 0 && (
              <section aria-labelledby="contents-heading" className="max-lg:order-3">
                <h2 id="contents-heading" className="mb-2 text-sm font-semibold">In your {kind}</h2>
                <ul className="divide-y rounded-lg border">
                  {pieces.map((p) => (
                    <li key={p.key} className="flex items-center gap-3 p-2">
                      <span className="relative h-10 w-10 shrink-0 overflow-hidden rounded bg-muted">
                        <PieceImage src={p.image} sizes="40px" />
                      </span>
                      <span className="min-w-0 flex-1 truncate text-sm">{p.name}</span>
                      <Price pkr={p.unit_price_pkr * p.qty} className="text-sm" />
                      {!locked && (
                        <QuantityStepper
                          value={p.qty}
                          itemName={p.name}
                          pending={offline}
                          onChange={(qty) => edit(qty === 0 ? { op: "remove", key: p.key } : { op: "set_qty", key: p.key, qty })}
                        />
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>

          <aside className="space-y-4 max-lg:contents">
            <div className="rounded-xl border bg-card p-4 max-lg:order-4 lg:sticky lg:top-4">
              <dl className="space-y-1 text-sm">
                <div className="flex justify-between"><dt>{kind === "bouquet" ? "Wrap & base" : kind === "deal" ? "Packing & setup" : "Basket"}</dt><dd><Price pkr={bucket.builder.base_price_pkr} /></dd></div>
                <div className="flex justify-between"><dt>{bucket.item_count} items</dt><dd><Price pkr={bucket.components_total_pkr} /></dd></div>
                <div className="flex justify-between border-t pt-2 text-base font-semibold"><dt>Total</dt><dd aria-live="polite"><Price pkr={bucket.total_pkr} /></dd></div>
              </dl>
              {short && !locked && (
                <p className="mt-2 text-xs text-muted-foreground">Add at least {bucket.builder.min_items} items.</p>
              )}
              {!locked && (
                <Button className="mt-3 w-full" onClick={() => void addToCart()} loading={adding} disabled={short || offline || loose}>
                  <ShoppingBag aria-hidden className="mr-2 h-4 w-4" /> Add to cart
                </Button>
              )}
              <div className="mt-3 flex gap-2">
                <CopyButton value={shareUrl} label="Copy link" className="flex-1" />
                <Button variant="outline" asChild className="flex-1">
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(`Help me build this gift: ${shareUrl}`)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <MessageCircle aria-hidden className="mr-2 h-4 w-4" /> WhatsApp
                  </a>
                </Button>
              </div>
              <p className="mt-2 text-xs text-muted-foreground">Anyone with the link can edit this bucket.</p>
            </div>

            {!locked && (
              <div className="max-lg:order-2">
                <ComponentPalette bucket={bucket} disabled={offline} onAdd={addAtRandom} />
              </div>
            )}
          </aside>
        </div>
      </div>
      <DragOverlay dropAnimation={null}>
        {dragging && (
          <span className="relative block h-20 w-20">
            <PieceVisual cutout={dragging.cutout} image={dragging.image} sizes="80px" />
          </span>
        )}
      </DragOverlay>
    </DndContext>
  );
}
