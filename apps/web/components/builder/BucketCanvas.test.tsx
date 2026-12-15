import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { DndContext, PointerSensor, useSensor, useSensors } from "@dnd-kit/core";
import { BucketCanvas } from "@/components/builder/BucketCanvas";
import { choc, dealSlots, piece, rose, teddy } from "@/test/bucket-fixtures";

const free = { kind: "bouquet" as const, slots: [], components: [rose], art_back: null, art_front: null };
const deal = { kind: "hamper" as const, slots: dealSlots, components: [teddy, choc], art_back: null, art_front: null };
const base = { builder: free, editors: [], cursors: {}, you: "me", onPointer: vi.fn(), onMoveToSlot: vi.fn() };

const included = piece({
  key: "t1", component_id: "teddy", name: "Teddy", slot_id: "s1", locked: true, size: "l", cutout: "/teddy.png", x: 0.5, y: 0.4,
});
const chocolate = piece({ key: "c1", component_id: "choc", name: "Chocolate", slot_id: "s2", size: "s", x: 0.3, y: 0.8 });

/** As in the builder: a press only becomes a drag after moving, so a tap stays a tap. */
function Dnd({ children }: { children: ReactNode }) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));
  return <DndContext sensors={sensors}>{children}</DndContext>;
}

describe("BucketCanvas", () => {
  it("prompts when empty", () => {
    render(<DndContext><BucketCanvas {...base} pieces={[]} disabled={false} onRemove={vi.fn()} /></DndContext>);
    expect(screen.getByText(/Drag items here/)).toBeInTheDocument();
  });

  it("places pieces by fraction and removes them", async () => {
    const onRemove = vi.fn();
    render(
      <DndContext>
        <BucketCanvas {...base} pieces={[piece({ x: 0.25, y: 0.75, qty: 2 })]} disabled={false} onRemove={onRemove} />
      </DndContext>,
    );
    const handle = screen.getByRole("button", { name: /Red Rose × 2/ });
    const wrapper = handle.closest("[data-piece]") as HTMLElement;
    expect([wrapper.style.left, wrapper.style.top]).toEqual(["25%", "75%"]);
    await userEvent.click(screen.getByRole("button", { name: "Remove Red Rose" }));
    expect(onRemove).toHaveBeenCalledWith("k1");
  });

  it("shows other people's cursors but not your own", () => {
    render(
      <DndContext>
        <BucketCanvas
          {...base}
          pieces={[]}
          disabled
          onRemove={vi.fn()}
          editors={[{ id: "me", name: "Me", color: "#111" }, { id: "c2", name: "Bilal", color: "#222" }]}
          cursors={{ me: { x: 0.1, y: 0.1 }, c2: { x: 0.5, y: 0.5 } }}
        />
      </DndContext>,
    );
    expect(screen.getByText("Bilal")).toBeInTheDocument();
    expect(screen.queryByText("Me")).not.toBeInTheDocument();
  });

  describe("with slots", () => {
    const slotted = { ...base, builder: deal };

    it("draws the container around the items and sizes them", () => {
      render(
        <DndContext>
          <BucketCanvas {...slotted} pieces={[included, chocolate]} disabled={false} onRemove={vi.fn()} />
        </DndContext>,
      );
      expect(screen.getByTestId("art-back")).toBeInTheDocument();
      expect(screen.getByTestId("art-front")).toBeInTheDocument();
      const big = document.querySelector('[data-piece="t1"]') as HTMLElement;
      const small = document.querySelector('[data-piece="c1"]') as HTMLElement;
      expect(parseFloat(big.style.width)).toBeGreaterThan(parseFloat(small.style.width));
    });

    it("uses uploaded artwork when the builder has some", () => {
      render(
        <DndContext>
          <BucketCanvas
            {...slotted}
            builder={{ ...deal, art_back: "http://localhost/back.jpg", art_front: "http://localhost/front.png" }}
            pieces={[]}
            disabled={false}
            onRemove={vi.fn()}
          />
        </DndContext>,
      );
      expect(screen.getByTestId("art-front").tagName).toBe("IMG");
    });

    it("keeps an included item in place: no removing, no picking up", () => {
      render(
        <DndContext>
          <BucketCanvas {...slotted} pieces={[included]} disabled={false} onRemove={vi.fn()} />
        </DndContext>,
      );
      expect(screen.getByText("Included")).toBeInTheDocument();
      expect(screen.getByLabelText(/Teddy\. Included with this deal/)).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Remove Teddy" })).not.toBeInTheDocument();
    });

    it("marks the empty places, and a tap on one says which place to choose for", async () => {
      const onChoosePlace = vi.fn();
      const onSelect = vi.fn();
      render(
        <Dnd>
          <BucketCanvas
            {...slotted}
            pieces={[chocolate]}
            disabled={false}
            onRemove={vi.fn()}
            onChoosePlace={onChoosePlace}
            onSelect={onSelect}
            selectedKey={null}
          />
        </Dnd>,
      );
      // The chocolate sits in the front left place; the other two are marked.
      expect(screen.getAllByRole("button", { name: /Choose for/ }).map((b) => b.getAttribute("aria-label"))).toEqual([
        "Choose for Back", "Choose for Front right",
      ]);
      await userEvent.click(screen.getByRole("button", { name: "Choose for Back" }));
      expect(onChoosePlace).toHaveBeenCalledWith(expect.objectContaining({ id: "s1" }));
      // Selection belongs to the page when it asks for it.
      await userEvent.click(screen.getByRole("button", { name: /Chocolate\. Drag or tap to move/ }));
      expect(onSelect).toHaveBeenCalledWith("c1");
    });

    it("moves a tapped item to a free place that fits", async () => {
      const onMoveToSlot = vi.fn();
      render(
        <Dnd>
          <BucketCanvas {...slotted} onMoveToSlot={onMoveToSlot} pieces={[chocolate]} disabled={false} onRemove={vi.fn()} />
        </Dnd>,
      );
      // Nothing in hand: places are only outlines.
      expect(screen.queryByRole("button", { name: /Put it in/ })).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: /Chocolate\. Drag or tap to move/ }));
      // A small chocolate fits the other small place and the empty large one, not its own.
      expect(screen.getAllByRole("button", { name: /Put it in/ }).map((b) => b.getAttribute("aria-label"))).toEqual([
        "Put it in Back", "Put it in Front right",
      ]);
      await userEvent.click(screen.getByRole("button", { name: "Put it in Front right" }));
      expect(onMoveToSlot).toHaveBeenCalledWith("c1", "s3");
    });
  });
});
