import { describe, expect, it } from "vitest";
import {
  bucketSchema, bucketShareUrl, bucketSocketUrl, fits, forgetDraft, freeSlots, groupPieces, pickAction, recallDraft,
  rememberDraft, remainingFor, rolesOf, serverMessageSchema, visiblePieces, type BucketEdit,
} from "@/lib/buckets";
import { bucket, choc, dealBucket, dealSlots, piece, rose, teddy, wrap } from "@/test/bucket-fixtures";

describe("visiblePieces", () => {
  it("lays this browser's pending moves over the server state", () => {
    const pending = new Map<string, BucketEdit>([["op1", { op: "move", key: "k1", x: 0.1, y: 0.9, z: 7 }]]);
    const [p] = visiblePieces([piece()], pending);
    expect([p.x, p.y, p.z]).toEqual([0.1, 0.9, 7]);
  });

  it("leaves pieces alone when nothing is pending, and ignores pending adds", () => {
    const pending = new Map<string, BucketEdit>([["op1", { op: "add", component_id: "rose" }]]);
    expect(visiblePieces([piece()], pending)).toEqual([piece()]);
  });
});

describe("remainingFor", () => {
  it("is limited by the component's own max", () => {
    expect(remainingFor(bucket({ pieces: [piece({ qty: 2 })] }), rose)).toBe(1);
  });

  it("is limited by how much the bucket holds", () => {
    const full = bucket({ pieces: [piece({ qty: 3 }), piece({ key: "k2", component_id: "wrap", qty: 2 })] });
    expect(remainingFor(full, wrap)).toBe(0);
  });
});

describe("urls", () => {
  it("builds a ws url and a share link with the token encoded", () => {
    expect(bucketSocketUrl("b1", "a/b", "Sana")).toBe("ws://localhost:8000/api/v1/buckets/b1/ws?t=a%2Fb&name=Sana");
    expect(bucketShareUrl("https://tahaif.pk", "b1", "tok")).toBe("https://tahaif.pk/build/b/b1?t=tok");
  });
});

describe("serverMessageSchema", () => {
  it("accepts a bucket update and rejects unknown messages", () => {
    expect(serverMessageSchema.safeParse({ type: "bucket", by: "c1", client_op_id: "o", bucket: bucket() }).success).toBe(true);
    expect(serverMessageSchema.safeParse({ type: "hello" }).success).toBe(false);
  });
});

describe("slots", () => {
  const chocolate = (key: string, slot_id: string) =>
    piece({ key, component_id: "choc", name: "Chocolate", slot_id, size: "s", unit_price_pkr: 20000 });

  it("fits an item in a place of its size or larger that takes its role", () => {
    const [large, small] = dealSlots;
    expect([fits(choc, large), fits(choc, small), fits(teddy, small)]).toEqual([true, true, false]);
    expect(fits(choc, { ...small, accepts_roles: ["stem"] })).toBe(false);
  });

  it("knows which places are free, and that limits how many more can go in", () => {
    const one = dealBucket([chocolate("c1", "s2")]);
    expect(freeSlots(dealSlots, one.pieces).map((s) => s.id)).toEqual(["s3"]);
    expect([remainingFor(one, choc), remainingFor(one, teddy)]).toEqual([1, 0]);
    expect(remainingFor(dealBucket([chocolate("c1", "s2"), chocolate("c2", "s3")]), choc)).toBe(0);
  });

  it("shows a pending move in its new place straight away", () => {
    const pending = new Map<string, BucketEdit>([["op1", { op: "move", key: "c1", slot_id: "s3" }]]);
    const [p] = visiblePieces([chocolate("c1", "s2")], pending, dealSlots);
    expect([p.slot_id, p.x, p.y]).toEqual(["s3", 0.7, 0.8]);
  });

  it("groups pieces per product, keeping included ones apart", () => {
    const groups = groupPieces(dealBucket([chocolate("c1", "s2"), chocolate("c2", "s3")]).pieces);
    expect(groups.map((g) => [g.name, g.locked, g.pieces.length])).toEqual([["Teddy", true, 1], ["Chocolate", false, 2]]);
  });

  it("offers a swap when an item's place is taken, but never against what comes with the deal", () => {
    // Free small places: a chocolate is simply added. The large place holds the included teddy.
    expect(pickAction(dealBucket(), choc)).toBe("add");
    expect(pickAction(dealBucket(), teddy)).toBe("full");
    // Both small places taken by the buyer's own picks: another chocolate swaps one out…
    const full = dealBucket([chocolate("c1", "s2"), chocolate("c2", "s3")]);
    expect(pickAction(full, choc)).toBe("swap");
    // …unless that would go over its own limit.
    expect(pickAction(full, { ...choc, max_qty: 2 })).toBe("full");
    // Without places there is nothing to swap with: full is full.
    expect(pickAction(bucket({ pieces: [piece({ qty: 3 })] }), rose)).toBe("full");
  });

  it("orders the tabs the way a gift is put together", () => {
    const of = (role: string) => ({ ...choc, role });
    expect(rolesOf([of("treat"), of("balloons"), of("mystery"), of("cake"), of("flowers"), of("cake")])).toEqual([
      "flowers", "cake", "balloons", "treat", "mystery",
    ]);
  });

  it("remembers the unfinished bucket per builder, and shrugs off a broken note", () => {
    expect(recallDraft("byo")).toBeNull();
    rememberDraft("byo", { id: "b1", token: "t".repeat(32) });
    expect(recallDraft("byo")).toEqual({ id: "b1", token: "t".repeat(32) });
    expect(recallDraft("other")).toBeNull();
    forgetDraft("byo");
    expect(recallDraft("byo")).toBeNull();
    window.localStorage.setItem("builder-draft:byo", "{not json");
    expect(recallDraft("byo")).toBeNull();
    window.localStorage.setItem("builder-draft:byo", JSON.stringify({ id: 7 }));
    expect(recallDraft("byo")).toBeNull();
    forgetDraft("byo");
  });

  it("still reads a bucket from a server that doesn't send slot fields", () => {
    const without = <T extends object>(o: T, keys: string[]) =>
      Object.fromEntries(Object.entries(o).filter(([k]) => !keys.includes(k)));
    const oldBuilder = without(bucket().builder, ["slots", "art_back", "art_front"]);
    const oldPiece = without(piece(), ["size", "cutout", "slot_id", "locked"]);
    const parsed = bucketSchema.parse({ ...bucket(), builder: oldBuilder, pieces: [oldPiece], slots_total: undefined });
    expect([parsed.builder.slots, parsed.pieces[0].size, parsed.pieces[0].locked, parsed.slots_total]).toEqual([[], "m", false, 0]);
  });
});
