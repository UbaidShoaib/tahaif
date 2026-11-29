import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SlotLayoutEditor } from "@/components/admin/SlotLayoutEditor";
import { apiFetch } from "@/lib/api";
import type * as ApiModule from "@/lib/api";
import { presetChoices, QUICK_LAYOUTS, type AdminBuilderComponent, type AdminBuilderConfig, type AdminBuilderSlot } from "@/lib/builders-admin";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof ApiModule>("@/lib/api");
  return { ...actual, apiFetch: vi.fn() };
});

const item = (over: Partial<AdminBuilderComponent>): AdminBuilderComponent => ({
  id: "c1", component_product_id: "teddy", name: "Teddy", slug: "teddy", image: null, price_pkr: 90000,
  product_is_active: true, role: "item", max_qty: 2, sort_order: 0, is_active: true,
  size: "l", cutout: null, cutout_source: null, cutout_status: "none", ...over,
});
const teddy = item({});
const choc = item({ id: "c2", component_product_id: "choc", name: "Chocolate", size: "s" });
const back: AdminBuilderSlot = {
  id: "s1", label: "Back", x: 0.5, y: 0.56, size: "m", z: 1, rotation: 0, accepts_roles: null,
  preset_component_id: null, preset_locked: false, sort_order: 0, is_active: true,
};
const config = (slots: AdminBuilderSlot[] = []): AdminBuilderConfig => ({
  product_id: "base", vendor_id: "v1", builder_kind: "hamper", min_items: 1, max_items: null,
  art_back: null, art_front: null, components: [teddy, choc], slots,
});

function renderEditor(c: AdminBuilderConfig) {
  // Like the parent's run(): do the work, ignore the message.
  const run = vi.fn(async (work: () => Promise<AdminBuilderConfig>) => { await work(); });
  render(<SlotLayoutEditor token="t" productId="base" kind="hamper" config={c} busy={false} run={run} />);
  return run;
}

describe("SlotLayoutEditor", () => {
  beforeEach(() => {
    vi.mocked(apiFetch).mockReset();
    vi.mocked(apiFetch).mockResolvedValue(config());
  });

  it("offers a ready-made layout when there are no places", async () => {
    renderEditor(config());
    await userEvent.click(screen.getByRole("button", { name: "Start with a ready-made layout" }));
    expect(apiFetch).toHaveBeenCalledTimes(QUICK_LAYOUTS.hamper.length);
    expect(apiFetch).toHaveBeenCalledWith("/admin/products/base/builder/slots", {
      method: "POST", token: "t", body: QUICK_LAYOUTS.hamper[0],
    });
  });

  it("makes a place part of the deal", async () => {
    renderEditor(config([back]));
    await userEvent.click(screen.getByRole("button", { name: "Back (Medium)" }));
    // A medium place can't start with the large teddy.
    const starts = screen.getByLabelText<HTMLSelectElement>("Starts with");
    expect([...starts.options].map((o) => o.text)).toEqual(["Empty (buyer chooses)", "Chocolate"]);
    expect(screen.getByRole("checkbox", { name: /Included in the deal/ })).toBeDisabled();

    await userEvent.selectOptions(starts, "choc");
    await userEvent.click(screen.getByRole("checkbox", { name: /Included in the deal/ }));
    await userEvent.click(screen.getByRole("button", { name: "Save place" }));
    expect(apiFetch).toHaveBeenCalledWith("/admin/products/base/builder/slots/s1", {
      method: "PATCH", token: "t",
      body: {
        label: "Back", size: "m", z: 1, x: 0.5, y: 0.56, rotation: 0,
        accepts_roles: null, preset_component_id: "choc", preset_locked: true,
      },
    });
  });

  it("checks the numbers and removes a place", async () => {
    renderEditor(config([back]));
    await userEvent.click(screen.getByRole("button", { name: "Back (Medium)" }));
    await userEvent.clear(screen.getByLabelText("Left %"));
    await userEvent.type(screen.getByLabelText("Left %"), "140");
    await userEvent.click(screen.getByRole("button", { name: "Save place" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/from 0 to 100/);
    expect(apiFetch).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", { name: "Remove Back" }));
    expect(apiFetch).toHaveBeenCalledWith("/admin/products/base/builder/slots/s1", { method: "DELETE", token: "t" });
  });

  it("uploads the container picture", async () => {
    renderEditor(config());
    const file = new File(["x"], "rim.png", { type: "image/png" });
    await userEvent.upload(screen.getByLabelText("Front rim picture"), file);
    const [path, opts] = vi.mocked(apiFetch).mock.calls[0] as [string, { method: string; body: FormData }];
    expect([path, opts.method, opts.body.get("file")]).toEqual(["/admin/products/base/builder/art/front", "POST", file]);
  });
});

describe("presetChoices", () => {
  it("only offers switched-on items that fit and match the role", () => {
    const names = (size: "s" | "m" | "l", roles: AdminBuilderSlot["accepts_roles"] = null) =>
      presetChoices({ size, accepts_roles: roles }, [teddy, choc, item({ id: "c3", name: "Off", size: "s", is_active: false })]).map((c) => c.name);
    expect(names("l")).toEqual(["Teddy", "Chocolate"]);
    expect(names("s")).toEqual(["Chocolate"]);
    expect(names("l", ["stem"])).toEqual([]);
  });
});
