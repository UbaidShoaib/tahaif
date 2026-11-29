/**
 * E2E: build-your-own deal hamper (ADR 0016).
 * Needs the seed data: `teddy-treats-deal-hamper` has five places, a teddy that
 * comes with the deal and a suggested chocolate box.
 */
import { expect, test } from "@playwright/test";
import { BASE } from "./helpers";

test("a deal starts with its items in place and fills up as the buyer adds more", async ({ page }) => {
  await page.goto(`${BASE}/build/teddy-treats-deal-hamper`);
  await expect(page).toHaveURL(/\/build\/b\/.+\?t=/, { timeout: 30_000 });
  const hamper = page.getByRole("region", { name: "Your hamper", exact: true });
  await expect(hamper).toBeVisible();
  await expect(page.getByText("Live", { exact: true })).toBeVisible({ timeout: 10_000 });

  // The teddy is part of the deal: in place, marked, and not removable.
  await expect(hamper.getByLabel(/Small Teddy Bear\. Included with this deal/)).toBeVisible();
  await expect(hamper.getByRole("button", { name: "Remove Small Teddy Bear" })).toHaveCount(0);
  await expect(page.getByText("2 of 5 places filled")).toBeVisible();
  // Nowhere left for another large item.
  await expect(page.getByRole("button", { name: "Add Small Teddy Bear" })).toBeDisabled();

  // The suggested chocolate box can be swapped out; a candle drops into a place that fits.
  await page.getByRole("button", { name: "Remove Assorted Chocolate Box" }).last().click();
  await expect(page.getByText("1 of 5 places filled")).toBeVisible();
  await page.getByRole("button", { name: "Add Scented Candle" }).click();
  await page.getByRole("button", { name: "Add Scented Candle" }).click();
  await page.getByRole("button", { name: "Add Three Red Roses" }).click();
  await page.getByRole("button", { name: "Add Three Red Roses" }).click();
  await expect(page.getByText("Your hamper is full")).toBeVisible();
  await expect(page.getByRole("button", { name: "Add Assorted Chocolate Box" })).toBeDisabled();

  // The teddy is covered by the deal price: 2,400 + 2 × 1,200 + 2 × 750.
  await expect(page.getByText(/6,300/).first()).toBeVisible();

  await page.getByRole("button", { name: "Add to cart" }).click();
  await expect(page.getByText("Added to your cart", { exact: true })).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText(/can't be changed any more/)).toBeVisible();
});
