import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ContainerArt } from "@/components/builder/ContainerArt";
import { kindLabel, kindNoun } from "@/lib/buckets";

describe("ContainerArt", () => {
  it("puts the shop's name on the sign behind a deal's counter", () => {
    render(<ContainerArt kind="deal" layer="back" src={null} sign="Bouquet Bar" />);
    const sign = screen.getByTestId("shop-sign");
    expect(sign).toHaveTextContent("BOUQUET");
    expect(sign).toHaveTextContent("BAR");
  });

  it("draws the counter without a sign when the shop is unknown, and nothing in front", () => {
    const { container } = render(
      <>
        <ContainerArt kind="deal" layer="back" src={null} />
        <ContainerArt kind="deal" layer="front" src={null} />
      </>,
    );
    expect(screen.queryByTestId("shop-sign")).not.toBeInTheDocument();
    expect(container.querySelectorAll("svg")).toHaveLength(1);
  });

  it("keeps a long shop name on one line", () => {
    render(<ContainerArt kind="deal" layer="back" src={null} sign="The Very Long Flower Company" />);
    expect(screen.getByTestId("shop-sign").querySelectorAll("text")).toHaveLength(1);
  });

  it("names each kind of builder", () => {
    expect(kindLabel("deal")).toBe("Deal");
    expect(kindNoun("bouquet")).toBe("bouquet");
    expect(kindNoun(null)).toBe("hamper");
  });
});
