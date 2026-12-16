/**
 * Build-your-own hampers and bouquets, edited live by everyone with the link (ADR 0014).
 * REST loads and checks out a bucket; edits go over the WebSocket.
 *
 * A builder with slots (ADR 0016) holds one item per place: items have a size and
 * snap into a slot that fits, and a deal starts with some places already filled.
 */
import { z } from "zod";
import { apiFetch } from "@/lib/api";
import type { CartRead } from "@/lib/cart";
import { guestCartHeaders } from "@/lib/guest-cart";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

/** How much room an item takes and a slot offers. */
export const sizeSchema = z.enum(["s", "m", "l"]).catch("m");
export type Size = "s" | "m" | "l";
const SIZE_RANK: Record<Size, number> = { s: 1, m: 2, l: 3 };
export const SIZE_LABELS: Record<Size, string> = { s: "Small", m: "Medium", l: "Large" };
/** An item's drawn width as a fraction of the canvas. */
export const SIZE_WIDTH: Record<Size, number> = { s: 0.2, m: 0.28, l: 0.38 };

export const builderComponentSchema = z.object({
  product_id: z.string(),
  name: z.string(),
  image: z.string().nullable(),
  role: z.string(),
  price_pkr: z.number().int(),
  max_qty: z.number().int(),
  size: sizeSchema.default("m"),
  cutout: z.string().nullable().default(null),
  /** The shop that makes it, when that isn't the builder's own (a bakery's cake in a florist's deal). */
  shop: z.string().nullable().default(null),
});

export const slotSchema = z.object({
  id: z.string(),
  label: z.string(),
  x: z.number(),
  y: z.number(),
  size: sizeSchema,
  z: z.number().int(),
  rotation: z.number(),
  accepts_roles: z.array(z.string()).nullable(),
});

export const builderSchema = z.object({
  product_id: z.string(),
  slug: z.string(),
  name: z.string(),
  kind: z.enum(["hamper", "bouquet", "deal"]),
  image: z.string().nullable(),
  base_price_pkr: z.number().int(),
  min_items: z.number().int(),
  max_items: z.number().int().nullable(),
  components: z.array(builderComponentSchema),
  /** Empty = free placement. */
  slots: z.array(slotSchema).default([]),
  art_back: z.string().nullable().default(null),
  art_front: z.string().nullable().default(null),
  /** The shop making it; a deal shows it on the sign behind the counter. */
  shop_name: z.string().nullable().default(null),
});

export const pieceSchema = z.object({
  key: z.string(),
  component_id: z.string(),
  qty: z.number().int(),
  x: z.number(),
  y: z.number(),
  rotation: z.number(),
  z: z.number().int(),
  name: z.string(),
  image: z.string().nullable(),
  unit_price_pkr: z.number().int(),
  slot_id: z.string().nullable().default(null),
  /** Comes with the deal: can't be moved or removed, and costs nothing. */
  locked: z.boolean().default(false),
  size: sizeSchema.default("m"),
  cutout: z.string().nullable().default(null),
});

export const bucketSchema = z.object({
  id: z.string(),
  builder: builderSchema,
  status: z.enum(["draft", "in_cart", "ordered"]),
  version: z.number().int(),
  pieces: z.array(pieceSchema),
  item_count: z.number().int(),
  components_total_pkr: z.number().int(),
  total_pkr: z.number().int(),
  slots_total: z.number().int().default(0),
  slots_free: z.number().int().default(0),
  share_token: z.string().nullable().optional(),
});

/** How an ordered bucket was arranged: the shop's assembly guide. */
export type BucketLayoutPiece = {
  slot_label: string | null;
  name: string;
  qty: number;
  x: number;
  y: number;
  z: number;
  rotation: number;
  size: string;
  image: string | null;
  cutout: string | null;
  included: boolean;
};
export type BucketLayout = { kind?: string; art_back: string | null; art_front: string | null; pieces: BucketLayoutPiece[] };

export type Slot = z.infer<typeof slotSchema>;
export type BuilderComponent = z.infer<typeof builderComponentSchema>;
export type Builder = z.infer<typeof builderSchema>;
export type Piece = z.infer<typeof pieceSchema>;
export type Bucket = z.infer<typeof bucketSchema>;

export type BucketEdit =
  | { op: "add"; component_id: string; qty?: number; x?: number; y?: number; slot_id?: string; replace?: boolean }
  | { op: "move"; key: string; x?: number; y?: number; rotation?: number; z?: number; slot_id?: string }
  | { op: "set_qty"; key: string; qty: number }
  | { op: "remove"; key: string }
  | { op: "clear" };

const editorSchema = z.object({ id: z.string(), name: z.string(), color: z.string() });
export type Editor = z.infer<typeof editorSchema>;

/** Everything the server can send over the bucket socket. */
export const serverMessageSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("snapshot"), you: z.string(), bucket: bucketSchema }),
  z.object({ type: z.literal("bucket"), by: z.string(), client_op_id: z.string(), bucket: bucketSchema }),
  z.object({ type: z.literal("ack"), client_op_id: z.string(), version: z.number().int() }),
  z.object({
    type: z.literal("reject"),
    client_op_id: z.string(),
    detail: z.string(),
    bucket: bucketSchema.optional(),
  }),
  z.object({ type: z.literal("presence"), editors: z.array(editorSchema) }),
  z.object({ type: z.literal("cursor"), by: z.string(), x: z.number(), y: z.number() }),
  z.object({ type: z.literal("pong") }),
]);
export type ServerMessage = z.infer<typeof serverMessageSchema>;

export type BuilderSummary = { slug: string; name: string; kind: BuilderKind; image: string | null; base_price_pkr: number };

export const bucketsApi = {
  /** Live builders with items, for the home page. */
  list: () => apiFetch<BuilderSummary[]>("/builders"),

  builder: (slug: string) => apiFetch<unknown>(`/builders/${encodeURIComponent(slug)}`).then((b) => builderSchema.parse(b)),

  create: (builderSlug: string, token?: string | null) =>
    apiFetch<unknown>("/buckets", {
      method: "POST",
      body: { builder_slug: builderSlug },
      token: token ?? undefined,
    }).then((b) => bucketSchema.parse(b)),

  get: (id: string, shareToken: string) =>
    apiFetch<unknown>(`/buckets/${id}?t=${encodeURIComponent(shareToken)}`).then((b) => bucketSchema.parse(b)),

  /** One edit over REST: what the builder falls back to while its live connection is down. */
  edit: (id: string, shareToken: string, edit: BucketEdit) =>
    apiFetch<unknown>(`/buckets/${id}/edits?t=${encodeURIComponent(shareToken)}`, {
      method: "POST",
      body: { edit },
    }).then((b) => bucketSchema.parse(b)),

  addToCart: (id: string, shareToken: string, token?: string | null) =>
    apiFetch<CartRead>(`/buckets/${id}/cart?t=${encodeURIComponent(shareToken)}`, {
      method: "POST",
      token: token ?? undefined,
      headers: guestCartHeaders(),
    }),
};

export function bucketSocketUrl(id: string, shareToken: string, name: string): string {
  const base = API_BASE.replace(/^http/, "ws");
  return `${base}/buckets/${id}/ws?t=${encodeURIComponent(shareToken)}&name=${encodeURIComponent(name)}`;
}

/** The link to send family: the page plus the edit secret. */
export function bucketShareUrl(origin: string, id: string, shareToken: string): string {
  return `${origin}/build/b/${id}?t=${encodeURIComponent(shareToken)}`;
}

// ── Local state (pure, so it can be tested without a socket) ─────────────────

/**
 * Pieces as this browser should show them: the server's latest bucket with this
 * browser's not-yet-acknowledged moves laid on top, so a drag doesn't snap back
 * while the round trip is in flight. Adds and removes wait for the server.
 */
export function visiblePieces(server: Piece[], pending: Map<string, BucketEdit>, slots: Slot[] = []): Piece[] {
  const moves = new Map<string, Extract<BucketEdit, { op: "move" }>>();
  for (const edit of pending.values()) if (edit.op === "move") moves.set(edit.key, edit);
  return server.map((p) => {
    const m = moves.get(p.key);
    if (!m) return p;
    const slot = m.slot_id ? slots.find((s) => s.id === m.slot_id) : undefined;
    if (slot) return { ...p, slot_id: slot.id, x: slot.x, y: slot.y, rotation: slot.rotation, z: slot.z };
    return { ...p, x: m.x ?? p.x, y: m.y ?? p.y, rotation: m.rotation ?? p.rotation, z: m.z ?? p.z };
  });
}

/** An item goes in a slot of its size or larger that takes its role. */
export function fits(item: { size: Size; role?: string }, slot: Slot): boolean {
  if (SIZE_RANK[item.size] > SIZE_RANK[slot.size]) return false;
  return !slot.accepts_roles?.length || item.role === undefined || slot.accepts_roles.includes(item.role);
}

/** Places nothing is sitting in. */
export function freeSlots(slots: Slot[], pieces: Piece[]): Slot[] {
  const taken = new Set(pieces.map((p) => p.slot_id));
  return slots.filter((s) => !taken.has(s.id));
}

/** One line per product in a slotted bucket: "Rose × 3" rather than three rows. */
export type PieceGroup = { id: string; name: string; image: string | null; locked: boolean; unitPricePkr: number; pieces: Piece[] };
export function groupPieces(pieces: Piece[]): PieceGroup[] {
  const groups = new Map<string, PieceGroup>();
  for (const p of pieces) {
    const id = `${p.component_id}:${p.locked}`;
    const g = groups.get(id) ?? { id, name: p.name, image: p.image, locked: p.locked, unitPricePkr: p.unit_price_pkr, pieces: [] };
    g.pieces.push(p);
    groups.set(id, g);
  }
  return [...groups.values()];
}

/** How many more of this component can go in, given both its own and the bucket's limit. */
export function remainingFor(bucket: Bucket, component: BuilderComponent): number {
  const ofThis = bucket.pieces.filter((p) => p.component_id === component.product_id).reduce((n, p) => n + p.qty, 0);
  const own = component.max_qty - ofThis;
  const max = bucket.builder.max_items;
  const byCount = max === null ? own : Math.min(own, max - bucket.item_count);
  const { slots } = bucket.builder;
  if (slots.length === 0) return Math.max(0, byCount);
  const room = freeSlots(slots, bucket.pieces).filter((s) => fits(component, s)).length;
  return Math.max(0, Math.min(byCount, room));
}

/**
 * What tapping an item in the picker would do:
 * - `add`: there is room for it;
 * - `swap`: its place is taken, and it takes over from what is there;
 * - `full`: nothing more of it can go in.
 */
export type PickAction = "add" | "swap" | "full";
export function pickAction(bucket: Bucket, component: BuilderComponent): PickAction {
  if (remainingFor(bucket, component) > 0) return "add";
  const { slots } = bucket.builder;
  if (slots.length === 0) return "full";
  const ofThis = bucket.pieces.filter((p) => p.component_id === component.product_id).length;
  if (ofThis >= component.max_qty) return "full";
  // A swap keeps the count the same, so only the places matter: one that fits and
  // holds something the buyer chose (what comes with the deal stays).
  if (freeSlots(slots, bucket.pieces).some((s) => fits(component, s))) return "full";
  const bySlot = new Map(bucket.pieces.map((p) => [p.slot_id, p]));
  return slots.some((s) => fits(component, s) && bySlot.get(s.id)?.locked === false) ? "swap" : "full";
}

/** Tabs in the order a gift is usually put together; anything else follows in the builder's own order. */
const ROLE_ORDER = ["flowers", "stem", "filler", "cake", "balloons", "toy", "treat", "item", "wrap", "ribbon"];
export const ROLE_LABELS: Record<string, string> = {
  stem: "Flowers",
  filler: "Fillers",
  wrap: "Wrapping",
  ribbon: "Ribbon",
  item: "Gifts",
  flowers: "Flowers",
  cake: "Cakes",
  balloons: "Balloons",
  toy: "Soft toys",
  treat: "Treats",
};
export const roleLabel = (role: string): string => ROLE_LABELS[role] ?? role;
export function rolesOf(components: BuilderComponent[]): string[] {
  const rank = (r: string) => (ROLE_ORDER.includes(r) ? ROLE_ORDER.indexOf(r) : ROLE_ORDER.length);
  return [...new Set(components.map((c) => c.role))].sort((a, b) => rank(a) - rank(b));
}

// ── The draft this browser was working on ────────────────────────────────────

type Draft = { id: string; token: string };
const draftKey = (slug: string) => `builder-draft:${slug}`;

/** Remember the unfinished bucket, so coming back to the builder carries on instead of starting again. */
export function rememberDraft(slug: string, draft: Draft): void {
  try {
    window.localStorage.setItem(draftKey(slug), JSON.stringify(draft));
  } catch {
    // Private mode or a full disk: the builder still works, it just won't be resumed.
  }
}

export function recallDraft(slug: string): Draft | null {
  try {
    const raw = window.localStorage.getItem(draftKey(slug));
    const parsed = raw ? (JSON.parse(raw) as Partial<Draft>) : null;
    return parsed && typeof parsed.id === "string" && typeof parsed.token === "string" ? { id: parsed.id, token: parsed.token } : null;
  } catch {
    return null;
  }
}

export function forgetDraft(slug: string): void {
  try {
    window.localStorage.removeItem(draftKey(slug));
  } catch {
    // Nothing to forget.
  }
}

export const clamp01 = (n: number) => Math.min(1, Math.max(0, n));

export type BuilderKind = "hamper" | "bouquet" | "deal";

/** What buyers call each kind of build-your-own. */
export const KIND_NOUN: Record<BuilderKind, string> = { hamper: "hamper", bouquet: "bouquet", deal: "deal" };
export const kindNoun = (kind: string | null | undefined): string => KIND_NOUN[kind as BuilderKind] ?? "hamper";
export const kindLabel = (kind: string | null | undefined): string => {
  const noun = kindNoun(kind);
  return noun[0].toUpperCase() + noun.slice(1);
};
