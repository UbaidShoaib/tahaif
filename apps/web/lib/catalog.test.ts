import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { primaryImage, standInImage, type ProductImage } from "@/lib/catalog";

const image = (o: Partial<ProductImage>): ProductImage => ({
  id: "i", url: "https://cdn.test/a.jpg", alt_text: null, sort_order: 0, is_primary: false, ...o,
});

describe("product images", () => {
  it("uses the primary image, else the first one", () => {
    const images = [image({ url: "https://cdn.test/first.jpg" }), image({ url: "https://cdn.test/main.jpg", is_primary: true })];
    expect(primaryImage({ slug: "cake", images })).toBe("https://cdn.test/main.jpg");
    expect(primaryImage({ slug: "cake", images: [images[0]] })).toBe("https://cdn.test/first.jpg");
  });

  it("gives a product with no photo the same stand-in every time", () => {
    const shown = primaryImage({ slug: "sample-barfi-tray", images: [] });
    expect(shown).toMatch(/^\/catalog\/bouquet-bar-\d{2}\.jpg$/);
    expect(primaryImage({ slug: "sample-barfi-tray", images: [] })).toBe(shown);
  });

  it("spreads products across stand-ins that all exist", () => {
    const used = new Set(Array.from({ length: 300 }, (_, i) => standInImage(`product-${i}`)));
    expect(used.size).toBeGreaterThan(20);
    for (const path of used) expect(existsSync(join(process.cwd(), "public", path))).toBe(true);
  });
});
