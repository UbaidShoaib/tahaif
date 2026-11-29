import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { BucketLayoutView } from "@/components/builder/BucketLayoutView";
import type { BucketLayout, BucketLayoutPiece } from "@/lib/buckets";

const p = (over: Partial<BucketLayoutPiece>): BucketLayoutPiece => ({
  slot_label: null, name: "Rose", qty: 1, x: 0.5, y: 0.5, z: 1, rotation: 0, size: "m", image: null, cutout: null, included: false, ...over,
});
const layout = (pieces: BucketLayoutPiece[]): BucketLayout => ({ kind: "hamper", art_back: null, art_front: null, pieces });

describe("BucketLayoutView", () => {
  it("lists what goes in which place, marking what came with the deal", () => {
    render(
      <BucketLayoutView
        name="Deal Hamper"
        layout={layout([p({ slot_label: "Back", name: "Teddy", included: true, size: "l" }), p({ slot_label: "Front left", name: "Chocolate" })])}
      />,
    );
    expect(screen.getByText("How Deal Hamper was arranged")).toBeInTheDocument();
    const lines = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(lines).toEqual(["Back: Teddy (included)", "Front left: Chocolate"]);
    expect(screen.getByTestId("art-front")).toBeInTheDocument();
  });

  it("shows a freely placed bucket without the container, and nothing when empty", () => {
    const { rerender, container } = render(<BucketLayoutView name="Bouquet" layout={layout([p({ qty: 3 })])} />);
    expect(screen.getByRole("listitem")).toHaveTextContent("3 × Rose");
    expect(screen.queryByTestId("art-front")).not.toBeInTheDocument();
    rerender(<BucketLayoutView name="Bouquet" layout={layout([])} />);
    expect(container).toBeEmptyDOMElement();
  });
});
