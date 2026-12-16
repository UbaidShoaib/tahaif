import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DndContext } from "@dnd-kit/core";
import type { ComponentProps } from "react";
import { ItemPicker } from "@/components/builder/ItemPicker";
import { pickAction, type Bucket } from "@/lib/buckets";
import { bucket, choc, dealBucket, piece, rose, teddy } from "@/test/bucket-fixtures";

function show(b: Bucket, over: Partial<ComponentProps<typeof ItemPicker>> = {}) {
  const props = {
    bucket: b,
    pieces: b.pieces,
    disabled: false,
    role: "",
    onRole: vi.fn(),
    query: "",
    onQuery: vi.fn(),
    sort: "recommended" as const,
    onSort: vi.fn(),
    actionFor: (c: Parameters<typeof pickAction>[1]) => pickAction(b, c),
    onPick: vi.fn(),
    onRemove: vi.fn(),
    ...over,
  };
  render(<DndContext><ItemPicker {...props} /></DndContext>);
  return props;
}

const chocolate = (key: string, slot: string) =>
  piece({ key, component_id: "choc", name: "Chocolate", slot_id: slot, size: "s", unit_price_pkr: 20000 });

describe("ItemPicker", () => {
  it("shows one tab per kind of item and the first one's items", async () => {
    const props = show(bucket());
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["Flowers", "Wrapping"]);
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("button", { name: "Add Red Rose" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add Kraft Wrap" })).not.toBeInTheDocument();
    await userEvent.click(tabs[1]);
    expect(props.onRole).toHaveBeenCalledWith("wrap");
  });

  it("adds with a tap", async () => {
    const props = show(bucket());
    await userEvent.click(screen.getByRole("button", { name: "Add Red Rose" }));
    expect(props.onPick).toHaveBeenCalledWith(rose);
  });

  it("says when there is no room left", () => {
    show(bucket({ pieces: [piece({ qty: 3 })] }));
    const add = screen.getByRole("button", { name: "Add Red Rose" });
    expect(add).toBeDisabled();
    expect(add).toHaveTextContent("No room left");
  });

  it("marks what is chosen, counts it on the tab, and takes it out again", async () => {
    const b = dealBucket([chocolate("c1", "s2")]);
    const props = show(b);
    expect(within(screen.getByRole("tab", { name: /Gifts/ })).getByText("1")).toBeInTheDocument();
    expect(screen.getByText("Added")).toBeInTheDocument();
    // One small place is still free, so a second chocolate can go in beside the first.
    await userEvent.click(screen.getByRole("button", { name: "Add another Chocolate" }));
    expect(props.onPick).toHaveBeenCalledWith(choc);
    await userEvent.click(screen.getByRole("button", { name: "Remove Chocolate" }));
    expect(props.onRemove).toHaveBeenCalledWith("c1");
    // The teddy that comes with the deal is not the buyer's pick: no badge, and no room for another.
    expect(screen.getByRole("button", { name: "Add Teddy" })).toBeDisabled();
  });

  it("offers a swap when the item's place is taken", async () => {
    const props = show(dealBucket([chocolate("c1", "s2")]), { actionFor: (c) => (c.product_id === "teddy" ? "swap" : "add") });
    await userEvent.click(screen.getByRole("button", { name: "Swap in Teddy" }));
    expect(props.onPick).toHaveBeenCalledWith(teddy);
  });

  it("searches every tab at once and sorts by price", () => {
    const many = Array.from({ length: 9 }, (_, i) => ({ ...choc, product_id: `c${i}`, name: `Treat ${i}`, role: "treat", price_pkr: 1000 * (9 - i) }));
    const base = bucket();
    const b = { ...base, builder: { ...base.builder, components: [rose, ...many] } };
    const props = show(b, { query: "treat 3" });
    expect(screen.getByRole("searchbox", { name: "Search items" })).toHaveValue("treat 3");
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText(/1 item for/)).toBeInTheDocument();
    expect(screen.getAllByRole("tab").every((t) => t.getAttribute("aria-selected") === "false")).toBe(true);
    expect(props.onQuery).not.toHaveBeenCalled();
  });

  it("names the shop behind another shop's item, and finds it by that name", () => {
    const base = bucket();
    const cake = { ...choc, product_id: "cake", name: "Lotus Cake", role: "treat", shop: "Layers" };
    const many = Array.from({ length: 8 }, (_, i) => ({ ...choc, product_id: `c${i}`, name: `Treat ${i}`, role: "treat" }));
    show({ ...base, builder: { ...base.builder, components: [cake, ...many] } }, { query: "layers" });
    const [found, ...rest] = screen.getAllByRole("listitem");
    expect(rest).toHaveLength(0);
    expect(found).toHaveTextContent("Lotus Cake");
    expect(found).toHaveTextContent("by Layers");
  });

  it("lists cheapest first when asked", () => {
    const many = Array.from({ length: 9 }, (_, i) => ({ ...choc, product_id: `c${i}`, name: `Treat ${i}`, role: "treat", price_pkr: 1000 * (9 - i) }));
    const base = bucket();
    show({ ...base, builder: { ...base.builder, components: many } }, { sort: "price-asc" });
    expect(screen.getAllByRole("listitem")[0]).toHaveTextContent("Treat 8");
  });
});
