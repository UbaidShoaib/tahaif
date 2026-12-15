"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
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
import { ChevronUp, MessageCircle, RotateCcw, Share2, ShoppingBag, Users, WifiOff, X } from "lucide-react";
import { useBucketSocket } from "@/hooks/useBucketSocket";
import {
  bucketsApi,
  bucketShareUrl,
  clamp01,
  fits,
  forgetDraft,
  groupPieces,
  kindNoun,
  pickAction,
  rememberDraft,
  rolesOf,
  visiblePieces,
  type BucketEdit,
  type BuilderComponent,
  type PickAction,
  type Slot,
} from "@/lib/buckets";
import { ApiError } from "@/lib/api";
import { syncGuestCartToken } from "@/lib/guest-cart";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth.store";
import { useBucketStore } from "@/stores/bucket.store";
import { useCartStore } from "@/stores/cart.store";
import { Price } from "@/components/money/Price";
import { Button } from "@/components/ui/button";
import { CopyButton } from "@/components/ui/copy-button";
import { EmptyState } from "@/components/ui/empty-state";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { toast } from "@/components/ui/toast";
import { BucketCanvas, CANVAS_ID } from "./BucketCanvas";
import { BuilderSkeleton } from "./BuilderSkeleton";
import { ItemPicker, type PickerSort } from "./ItemPicker";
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

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export function BucketBuilder({ bucketId, shareToken }: { bucketId: string; shareToken: string }) {
  const router = useRouter();
  const { user, accessToken } = useAuthStore();
  const name = user?.full_name?.split(" ")[0] || "Guest";
  const { send, sendCursor } = useBucketSocket(bucketId, shareToken, name);
  const { bucket, pending, editors, cursors, you, connection, lastReject, loadError } = useBucketStore();
  const [dragging, setDragging] = useState<{ image: string | null; cutout: string | null } | null>(null);
  const [adding, setAdding] = useState(false);
  const [role, setRole] = useState("");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<PickerSort>("recommended");
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [details, setDetails] = useState(false);
  const [sharing, setSharing] = useState(false);

  useEffect(() => {
    if (lastReject) toast({ title: "Couldn't make that change", description: lastReject.detail, variant: "error" });
  }, [lastReject]);

  // Opened from a shared link: this browser now carries on with the same one.
  const slug = bucket?.builder.slug;
  const status = bucket?.status;
  useEffect(() => {
    if (!slug || !status) return;
    // Kept while it sits in the cart: taking it out of the cart makes it editable again.
    if (status === "ordered") forgetDraft(slug);
    else rememberDraft(slug, { id: bucketId, token: shareToken });
  }, [slug, status, bucketId, shareToken]);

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
    if (loadError === "gone") {
      return (
        <EmptyState
          title="This link has expired"
          description="It may have been ordered already, or the link is incomplete. You can start a fresh one."
          action={
            <Button asChild>
              <Link href="/">Back to the shop</Link>
            </Button>
          }
        />
      );
    }
    if (loadError === "network") {
      return (
        <EmptyState
          icon={WifiOff}
          title="We can't reach the shop"
          description="Check your connection. We'll keep trying, or you can try again now."
          action={<Button onClick={() => window.location.reload()}>Try again</Button>}
        />
      );
    }
    return <BuilderSkeleton label="Opening…" />;
  }

  const { builder } = bucket;
  const kind = builder.kind;
  const noun = kindNoun(kind);
  const locked = bucket.status !== "draft";
  const slotted = builder.slots.length > 0;
  const roles = rolesOf(builder.components);
  const activeRole = roles.includes(role) ? role : (roles[0] ?? "");
  const roleOf = (componentId: string) => builder.components.find((c) => c.product_id === componentId)?.role;

  const edit = (e: BucketEdit) => send(e);

  // The item tapped in the picture: the next pick from the list takes its place.
  const selected = pieces.find((p) => p.key === selectedKey && !p.locked) ?? null;
  const target: Slot | null = selected?.slot_id ? (builder.slots.find((s) => s.id === selected.slot_id) ?? null) : null;
  const swapsSelected = (c: BuilderComponent) =>
    !!selected &&
    !!target &&
    fits(c, target) &&
    c.product_id !== selected.component_id &&
    pieces.filter((p) => p.component_id === c.product_id).length < c.max_qty;
  const actionFor = (c: BuilderComponent): PickAction => (swapsSelected(c) ? "swap" : pickAction({ ...bucket, pieces }, c));

  const select = (key: string | null) => {
    setSelectedKey(key);
    const r = key ? roleOf(pieces.find((p) => p.key === key)?.component_id ?? "") : undefined;
    if (r) {
      setQuery("");
      setRole(r);
    }
  };

  const pick = (c: BuilderComponent) => {
    const action = actionFor(c);
    if (action === "full") return;
    if (!slotted) {
      // Tap-to-add without places: scatter around the middle so pieces don't stack exactly.
      const jitter = () => clamp01(0.5 + (Math.random() - 0.5) * 0.5);
      edit({ op: "add", component_id: c.product_id, x: jitter(), y: jitter() });
      return;
    }
    if (action === "swap") {
      edit({ op: "add", component_id: c.product_id, replace: true, slot_id: swapsSelected(c) ? target?.id : undefined });
    } else {
      // The server puts it in the snuggest free place that fits.
      edit({ op: "add", component_id: c.product_id });
    }
    setSelectedKey(null);
  };

  const choosePlace = (slot: Slot) => {
    const wanted = roles.find((r) => slot.accepts_roles?.includes(r)) ?? roles.find((r) => builder.components.some((c) => c.role === r && fits(c, slot)));
    if (wanted) {
      setQuery("");
      setRole(wanted);
    }
    setSelectedKey(null);
  };

  const onDragStart = ({ active }: DragStartEvent) => {
    const data = active.data.current as { componentId?: string } | undefined;
    const component = builder.components.find((c) => c.product_id === data?.componentId);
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

  const addToCart = async () => {
    setAdding(true);
    try {
      const cart = await bucketsApi.addToCart(bucketId, shareToken, accessToken);
      syncGuestCartToken(cart, !!accessToken);
      useCartStore.setState({ cart });
      // The server has locked the bucket; show that here without waiting for a reload.
      useBucketStore.setState((st) => (st.bucket ? { bucket: { ...st.bucket, status: "in_cart" } } : st));
      setDetails(false);
      toast({ title: "Added to your cart", action: { label: "View cart", onClick: () => router.push("/cart") } });
    } catch (err) {
      toast({
        title: "Couldn't add to cart",
        description: err instanceof ApiError ? err.detail : "Check your connection and try again.",
        variant: "error",
      });
    } finally {
      setAdding(false);
    }
  };

  const shareUrl = typeof window === "undefined" ? "" : bucketShareUrl(window.location.origin, bucketId, shareToken);
  // Items that come with the deal don't count towards the minimum.
  const chosen = pieces.filter((p) => !p.locked).reduce((n, p) => n + p.qty, 0);
  const missing = Math.max(0, builder.min_items - chosen);
  const filled = bucket.slots_total - bucket.slots_free;
  const loose = slotted && pieces.some((p) => p.slot_id === null);
  const others = editors.filter((e) => e.id !== you);
  const baseLabel = kind === "bouquet" ? "Wrap & base" : kind === "deal" ? "Packing & setup" : "Basket";

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={snapToSlot}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onDragCancel={() => setDragging(null)}
    >
      {/* --scene is the picture's side on phones, where it stays in view above the list. */}
      <div className="container mx-auto max-w-6xl px-4 pb-32 pt-4 [--scene:min(calc(100vw-2rem),30svh)] lg:pb-10 lg:pt-8">
        <header className="mb-3 flex flex-wrap items-start justify-between gap-x-4 gap-y-2 lg:mb-6">
          <div className="min-w-0">
            <h1 className="text-h2 lg:text-h1">{builder.name}</h1>
            <p className="text-sm text-muted-foreground">Pick what goes in and watch it come together.</p>
          </div>
          <div className="flex items-center gap-2">
            {connection === "offline" && (
              <span role="status" className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                <WifiOff aria-hidden className="h-4 w-4" /> Reconnecting…
              </span>
            )}
            {others.length > 0 && (
              <ul aria-label="Also here" className="flex -space-x-2">
                {others.map((e) => (
                  <li
                    key={e.id}
                    title={e.name}
                    className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold text-white ring-2 ring-background"
                    style={{ background: e.color }}
                  >
                    {e.name.slice(0, 1).toUpperCase()}
                    <span className="sr-only">{e.name}</span>
                  </li>
                ))}
              </ul>
            )}
            {!locked && (
              <Button variant="outline" size="sm" aria-expanded={sharing} aria-controls="share-panel" onClick={() => setSharing((v) => !v)}>
                <Share2 aria-hidden className="h-4 w-4" /> Build together
              </Button>
            )}
          </div>
          {sharing && !locked && (
            <div id="share-panel" className="w-full rounded-xl border bg-card p-3">
              <p className="flex items-center gap-2 text-sm font-medium">
                <Users aria-hidden className="h-4 w-4 text-primary" /> Send this link to family or friends
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Anyone with the link can add and change items, and you all see it live. Only you check out.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <CopyButton value={shareUrl} label="Copy link" className="flex-1" />
                <Button variant="outline" asChild className="flex-1">
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(`Help me build this gift: ${shareUrl}`)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <MessageCircle aria-hidden className="h-4 w-4" /> WhatsApp
                  </a>
                </Button>
              </div>
            </div>
          )}
        </header>

        {locked && (
          <div role="status" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-primary-soft p-4 text-primary-soft-foreground">
            <p className="text-sm font-medium">
              {bucket.status === "ordered" ? `This ${noun} has been ordered.` : `This ${noun} is in your cart.`}
            </p>
            <div className="flex flex-wrap gap-2">
              {bucket.status === "in_cart" && (
                <Button asChild size="sm">
                  <Link href="/cart">
                    <ShoppingBag aria-hidden className="h-4 w-4" /> View cart
                  </Link>
                </Button>
              )}
              <Button asChild size="sm" variant="outline">
                <Link href={`/build/${builder.slug}`}>Build another</Link>
              </Button>
            </div>
          </div>
        )}

        <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-start lg:gap-8">
          {/* The picture: stays put while the list scrolls, on every screen. */}
          <div className="max-lg:sticky max-lg:top-16 max-lg:z-30 max-lg:-mx-4 max-lg:bg-background max-lg:px-4 max-lg:py-2 lg:sticky lg:top-20">
            <BucketCanvas
              builder={builder}
              pieces={pieces}
              editors={editors}
              cursors={cursors}
              you={you}
              disabled={locked}
              selectedKey={selectedKey}
              onSelect={select}
              onChoosePlace={locked ? undefined : choosePlace}
              onRemove={(key) => edit({ op: "remove", key })}
              onMoveToSlot={(key, slotId) => edit({ op: "move", key, slot_id: slotId })}
              onPointer={sendCursor}
              className="mx-auto max-lg:w-[var(--scene)] lg:max-w-[min(100%,calc(100svh-19rem))]"
            />
            {selected && !locked && (
              <p role="status" className="mt-2 text-center text-xs text-muted-foreground max-lg:hidden">
                {selected.name} is selected: pick another item to swap it, or tap a free place to move it.
              </p>
            )}

            {/* Total and checkout: a bar along the bottom on phones, a card under the picture on desktop. */}
            <div className="fixed inset-x-0 bottom-0 z-40 border-t bg-background/95 px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-lg backdrop-blur lg:static lg:z-auto lg:mx-auto lg:mt-4 lg:max-w-[min(100%,calc(100svh-19rem))] lg:rounded-xl lg:border lg:bg-card lg:p-4 lg:shadow-none lg:backdrop-blur-none">
              {details && (
                <div id="summary-details" className="mb-3 max-h-[45svh] overflow-y-auto border-b pb-3 lg:max-h-56">
                  {pieces.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nothing chosen yet.</p>
                  ) : slotted ? (
                    <ul className="divide-y">
                      {groupPieces(pieces).map((g) => (
                        <li key={g.id} className="flex items-center gap-3 py-1.5">
                          <span className="relative h-10 w-10 shrink-0 overflow-hidden rounded bg-muted">
                            <PieceImage src={g.image} sizes="40px" />
                          </span>
                          <span className="min-w-0 flex-1 truncate text-sm">
                            {g.name}
                            {g.pieces.length > 1 && ` × ${g.pieces.length}`}
                          </span>
                          {g.locked ? (
                            <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">Included</span>
                          ) : (
                            <>
                              <Price pkr={g.unitPricePkr * g.pieces.length} className="text-sm" />
                              {!locked && (
                                <button
                                  type="button"
                                  onClick={() => edit({ op: "remove", key: g.pieces[g.pieces.length - 1].key })}
                                  aria-label={`Remove ${g.name} from the list`}
                                  className="inline-flex h-9 w-9 items-center justify-center rounded-full hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                >
                                  <X aria-hidden className="h-4 w-4" />
                                </button>
                              )}
                            </>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <ul className="divide-y">
                      {pieces.map((p) => (
                        <li key={p.key} className="flex items-center gap-3 py-1.5">
                          <span className="relative h-10 w-10 shrink-0 overflow-hidden rounded bg-muted">
                            <PieceImage src={p.image} sizes="40px" />
                          </span>
                          <span className="min-w-0 flex-1 truncate text-sm">{p.name}</span>
                          <Price pkr={p.unit_price_pkr * p.qty} className="text-sm" />
                          {!locked && (
                            <QuantityStepper
                              value={p.qty}
                              itemName={p.name}
                              onChange={(qty) => edit(qty === 0 ? { op: "remove", key: p.key } : { op: "set_qty", key: p.key, qty })}
                            />
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                  <dl className="mt-2 space-y-1 text-sm">
                    <div className="flex justify-between"><dt>{plural(bucket.item_count, "item")}</dt><dd><Price pkr={bucket.components_total_pkr} /></dd></div>
                    <div className="flex justify-between"><dt>{baseLabel}</dt><dd><Price pkr={builder.base_price_pkr} /></dd></div>
                  </dl>
                  <p className="mt-2 text-xs text-muted-foreground">Delivery is added at checkout.</p>
                  {!locked && pieces.some((p) => !p.locked) && (
                    <button
                      type="button"
                      className="mt-2 inline-flex items-center gap-1 text-xs underline"
                      onClick={() => {
                        edit({ op: "clear" });
                        setSelectedKey(null);
                      }}
                    >
                      <RotateCcw aria-hidden className="h-3 w-3" /> Start over
                    </button>
                  )}
                </div>
              )}
              {loose && !locked && (
                <p role="alert" className="mb-2 rounded-lg border border-destructive/40 bg-destructive/5 p-2 text-xs">
                  Some items no longer fit in this {noun}. Remove them to continue.
                </p>
              )}
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-expanded={details}
                  aria-controls="summary-details"
                  onClick={() => setDetails((v) => !v)}
                  className="min-w-0 flex-1 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="flex items-center gap-1 text-xs text-muted-foreground">
                    {slotted ? `${filled} of ${bucket.slots_total} places filled` : plural(bucket.item_count, "item")}
                    <ChevronUp aria-hidden className={cn("h-3.5 w-3.5 transition-transform", details && "rotate-180")} />
                    <span className="sr-only">{details ? "Hide what's inside" : "Show what's inside"}</span>
                  </span>
                  <span className="block text-lg font-semibold leading-tight" aria-live="polite">
                    <span className="sr-only">Total </span>
                    <Price pkr={bucket.total_pkr} />
                  </span>
                </button>
                {!locked && (
                  <Button className="shrink-0 px-5" onClick={() => void addToCart()} loading={adding} disabled={missing > 0 || loose}>
                    <ShoppingBag aria-hidden className="h-4 w-4" />
                    {missing > 0 ? `Add ${plural(missing, "more item")}` : "Add to cart"}
                  </Button>
                )}
              </div>
              {slotted && (
                <div
                  role="progressbar"
                  aria-label="Places filled"
                  aria-valuemin={0}
                  aria-valuemax={bucket.slots_total}
                  aria-valuenow={filled}
                  className="mt-2 h-1 overflow-hidden rounded-full bg-muted max-lg:hidden"
                >
                  <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${(filled / bucket.slots_total) * 100}%` }} />
                </div>
              )}
            </div>
          </div>

          {!locked && (
            <div className="max-lg:mt-2">
              <ItemPicker
                bucket={bucket}
                pieces={pieces}
                disabled={false}
                role={activeRole}
                onRole={(r) => {
                  setRole(r);
                  setSelectedKey(null);
                }}
                query={query}
                onQuery={setQuery}
                sort={sort}
                onSort={setSort}
                actionFor={actionFor}
                onPick={pick}
                onRemove={(key) => edit({ op: "remove", key })}
                tabsClassName="sticky z-20 max-lg:top-[calc(5rem+var(--scene))] max-lg:-mx-4 max-lg:px-4 lg:top-16 lg:pt-4"
              />
            </div>
          )}
        </div>
      </div>
      <DragOverlay dropAnimation={null}>
        {dragging && (
          <span className="relative block h-24 w-24">
            <PieceVisual cutout={dragging.cutout} image={dragging.image} sizes="96px" />
          </span>
        )}
      </DragOverlay>
    </DndContext>
  );
}
