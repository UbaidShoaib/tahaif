import type { Bucket, BuilderComponent, Piece, Slot } from "@/lib/buckets";

export const rose: BuilderComponent = {
  product_id: "rose", name: "Red Rose", image: null, role: "stem", price_pkr: 25000, max_qty: 3, size: "m", cutout: null, shop: null,
};
export const wrap: BuilderComponent = {
  product_id: "wrap", name: "Kraft Wrap", image: null, role: "wrap", price_pkr: 0, max_qty: 1, size: "m", cutout: null, shop: null,
};
export const teddy: BuilderComponent = {
  product_id: "teddy", name: "Teddy", image: null, role: "item", price_pkr: 90000, max_qty: 2, size: "l", cutout: "/teddy.png", shop: null,
};
export const choc: BuilderComponent = {
  product_id: "choc", name: "Chocolate", image: null, role: "item", price_pkr: 20000, max_qty: 5, size: "s", cutout: null, shop: null,
};

export function slot(over: Partial<Slot> = {}): Slot {
  return { id: "s1", label: "Back", x: 0.5, y: 0.4, size: "l", z: 1, rotation: 0, accepts_roles: null, ...over };
}

/** A deal hamper: a large place at the back and two small ones in front. */
export const dealSlots: Slot[] = [
  slot(),
  slot({ id: "s2", label: "Front left", x: 0.3, y: 0.8, size: "s", z: 3 }),
  slot({ id: "s3", label: "Front right", x: 0.7, y: 0.8, size: "s", z: 3 }),
];

export function piece(over: Partial<Piece> = {}): Piece {
  return {
    key: "k1", component_id: "rose", qty: 1, x: 0.5, y: 0.5, rotation: 0, z: 1,
    name: "Red Rose", image: null, unit_price_pkr: 25000, slot_id: null, locked: false, size: "m", cutout: null,
    ...over,
  };
}

export function bucket(over: Partial<Bucket> = {}): Bucket {
  const pieces = over.pieces ?? [];
  return {
    id: "b1",
    builder: {
      product_id: "base", slug: "byo", name: "Build Your Own Bouquet", kind: "bouquet", image: null,
      base_price_pkr: 50000, min_items: 2, max_items: 5, components: [rose, wrap],
      slots: [], art_back: null, art_front: null,
    shop_name: null,
    },
    status: "draft",
    version: 0,
    pieces,
    item_count: pieces.reduce((n, p) => n + p.qty, 0),
    components_total_pkr: 0,
    total_pkr: 50000,
    slots_total: 0,
    slots_free: 0,
    share_token: null,
    ...over,
  };
}

/** A slotted hamper with the teddy included in the back place. */
export function dealBucket(pieces: Piece[] = []): Bucket {
  const all = [
    piece({ key: "t1", component_id: "teddy", name: "Teddy", slot_id: "s1", locked: true, size: "l", cutout: "/teddy.png", unit_price_pkr: 0, x: 0.5, y: 0.4 }),
    ...pieces,
  ];
  const base = bucket({ pieces: all });
  return {
    ...base,
    builder: { ...base.builder, kind: "hamper", name: "Deal Hamper", min_items: 1, max_items: null, components: [teddy, choc], slots: dealSlots },
    slots_total: 3,
    slots_free: 3 - all.length,
  };
}
