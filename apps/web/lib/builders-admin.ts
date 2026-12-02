/** Admin API for build-your-own builders (ADR 0014) and their slot layouts (ADR 0016). */
import { apiFetch } from "@/lib/api";

export type BuilderKind = "hamper" | "bouquet" | "deal";
export type ComponentRole =
  | "item" | "stem" | "filler" | "wrap" | "ribbon"
  | "flowers" | "cake" | "balloons" | "toy" | "treat";
export type Size = "s" | "m" | "l";
export type ArtLayer = "back" | "front";

export const SIZE_OPTIONS: { value: Size; label: string }[] = [
  { value: "s", label: "Small" },
  { value: "m", label: "Medium" },
  { value: "l", label: "Large" },
];
const SIZE_RANK: Record<Size, number> = { s: 1, m: 2, l: 3 };

export const ROLE_OPTIONS: { value: ComponentRole; label: string }[] = [
  { value: "item", label: "Gift" },
  { value: "stem", label: "Flower stem" },
  { value: "filler", label: "Filler" },
  { value: "wrap", label: "Wrapping" },
  { value: "ribbon", label: "Ribbon" },
  { value: "flowers", label: "Flowers (deal)" },
  { value: "cake", label: "Cake (deal)" },
  { value: "balloons", label: "Balloons (deal)" },
  { value: "toy", label: "Soft toy (deal)" },
  { value: "treat", label: "Chocolates & treats (deal)" },
];

export type AdminBuilderComponent = {
  id: string;
  component_product_id: string;
  name: string;
  slug: string;
  image: string | null;
  price_pkr: number;
  product_is_active: boolean;
  role: ComponentRole;
  max_qty: number;
  sort_order: number;
  is_active: boolean;
  size: Size;
  cutout: string | null;
  cutout_source: "auto" | "manual" | null;
  cutout_status: "none" | "pending" | "ready" | "failed";
};

/** One place in the container. `x`/`y` are fractions of the picture (0–1). */
export type AdminBuilderSlot = {
  id: string;
  label: string;
  x: number;
  y: number;
  size: Size;
  z: number;
  rotation: number;
  accepts_roles: ComponentRole[] | null;
  /** Product put here when a bucket starts; with `preset_locked` it's part of the deal. */
  preset_component_id: string | null;
  preset_locked: boolean;
  sort_order: number;
  is_active: boolean;
};
export type SlotInput = Pick<AdminBuilderSlot, "label" | "x" | "y" | "size" | "z"> &
  Partial<Pick<AdminBuilderSlot, "rotation" | "accepts_roles" | "preset_component_id" | "preset_locked">>;

export type AdminBuilderConfig = {
  product_id: string;
  vendor_id: string;
  builder_kind: BuilderKind | null;
  min_items: number;
  max_items: number | null;
  art_back: string | null;
  art_front: string | null;
  components: AdminBuilderComponent[];
  slots: AdminBuilderSlot[];
};

export type AdminBuilderSummary = {
  product_id: string;
  name: string;
  slug: string;
  vendor_name: string;
  builder_kind: BuilderKind;
  is_active: boolean;
  base_price_pkr: number;
  min_items: number;
  max_items: number | null;
  component_count: number;
  bucket_count: number;
};

const base = (productId: string) => `/admin/products/${productId}/builder`;

export const buildersAdminApi = {
  list: (token: string) => apiFetch<AdminBuilderSummary[]>("/admin/builders", { token }),
  get: (token: string, productId: string) => apiFetch<AdminBuilderConfig>(base(productId), { token }),
  saveSettings: (
    token: string,
    productId: string,
    body: { builder_kind: BuilderKind | null; min_items: number; max_items: number | null },
  ) => apiFetch<AdminBuilderConfig>(base(productId), { method: "PUT", token, body }),
  addComponent: (token: string, productId: string, body: { component_product_id: string; role: ComponentRole; max_qty: number }) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/components`, { method: "POST", token, body }),
  updateComponent: (
    token: string,
    productId: string,
    componentId: string,
    body: Partial<Pick<AdminBuilderComponent, "role" | "max_qty" | "sort_order" | "is_active" | "size">>,
  ) => apiFetch<AdminBuilderConfig>(`${base(productId)}/components/${componentId}`, { method: "PATCH", token, body }),
  removeComponent: (token: string, productId: string, componentId: string) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/components/${componentId}`, { method: "DELETE", token }),

  addSlot: (token: string, productId: string, body: SlotInput) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/slots`, { method: "POST", token, body }),
  updateSlot: (token: string, productId: string, slotId: string, body: Partial<SlotInput>) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/slots/${slotId}`, { method: "PATCH", token, body }),
  removeSlot: (token: string, productId: string, slotId: string) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/slots/${slotId}`, { method: "DELETE", token }),

  uploadArt: (token: string, productId: string, layer: ArtLayer, file: File) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/art/${layer}`, { method: "POST", token, body: fileForm(file) }),
  removeArt: (token: string, productId: string, layer: ArtLayer) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/art/${layer}`, { method: "DELETE", token }),

  uploadCutout: (token: string, productId: string, componentId: string, file: File) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/components/${componentId}/cutout`, {
      method: "POST", token, body: fileForm(file),
    }),
  generateCutout: (token: string, productId: string, componentId: string) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/components/${componentId}/cutout/generate`, { method: "POST", token }),
  removeCutout: (token: string, productId: string, componentId: string) =>
    apiFetch<AdminBuilderConfig>(`${base(productId)}/components/${componentId}/cutout`, { method: "DELETE", token }),
};

function fileForm(file: File): FormData {
  const form = new FormData();
  form.append("file", file);
  return form;
}

/** Items that can start in a slot: switched on, small enough, and of a role it takes. */
export function presetChoices(slot: Pick<AdminBuilderSlot, "size" | "accepts_roles">, components: AdminBuilderComponent[]) {
  return components.filter(
    (c) =>
      c.is_active &&
      SIZE_RANK[c.size] <= SIZE_RANK[slot.size] &&
      (!slot.accepts_roles?.length || slot.accepts_roles.includes(c.role)),
  );
}

/**
 * Ready-made starting layouts, so nobody has to place every slot by hand. Places
 * sit around the container's opening: the drawn rim covers the bottom of each item.
 */
export const QUICK_LAYOUTS: Record<BuilderKind, SlotInput[]> = {
  hamper: [
    { label: "Back centre", x: 0.5, y: 0.56, size: "l", z: 1 },
    { label: "Back left", x: 0.29, y: 0.6, size: "m", z: 2 },
    { label: "Back right", x: 0.71, y: 0.6, size: "m", z: 2 },
    { label: "Front left", x: 0.39, y: 0.68, size: "s", z: 3 },
    { label: "Front right", x: 0.61, y: 0.68, size: "s", z: 3 },
  ],
  bouquet: [
    { label: "Top left", x: 0.3, y: 0.4, size: "m", z: 1, rotation: -12 },
    { label: "Top centre", x: 0.5, y: 0.34, size: "m", z: 1 },
    { label: "Top right", x: 0.7, y: 0.4, size: "m", z: 1, rotation: 12 },
    { label: "Middle left", x: 0.38, y: 0.52, size: "m", z: 2, rotation: -6 },
    { label: "Middle right", x: 0.62, y: 0.52, size: "m", z: 2, rotation: 6 },
    { label: "Front left", x: 0.44, y: 0.64, size: "s", z: 3 },
    { label: "Front right", x: 0.56, y: 0.64, size: "s", z: 3 },
  ],
  // A deal: balloons float behind, everything else stands on the counter.
  deal: [
    { label: "Balloons left", x: 0.22, y: 0.5, size: "l", z: 1, accepts_roles: ["balloons"] },
    { label: "Balloons right", x: 0.78, y: 0.5, size: "l", z: 1, accepts_roles: ["balloons"] },
    { label: "Flowers", x: 0.22, y: 0.88, size: "l", z: 3, accepts_roles: ["flowers"] },
    { label: "Soft toy", x: 0.8, y: 0.9, size: "l", z: 4, accepts_roles: ["toy"] },
    { label: "Cake", x: 0.5, y: 0.9, size: "m", z: 5, accepts_roles: ["cake"] },
    { label: "Treat left", x: 0.35, y: 0.95, size: "s", z: 6, accepts_roles: ["treat"] },
    { label: "Treat right", x: 0.66, y: 0.95, size: "s", z: 6, accepts_roles: ["treat"] },
  ],
};

/** A whole number in range from a text box; null when it isn't one. */
export function wholeNumber(text: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const n = Number(text.trim());
  return n >= min && n <= max ? n : null;
}

/** Move one item up or down: the new sort_order for both rows that swap. */
export function swapOrder(
  components: AdminBuilderComponent[],
  id: string,
  direction: -1 | 1,
): { id: string; sort_order: number }[] {
  const list = [...components].sort((a, b) => a.sort_order - b.sort_order);
  const i = list.findIndex((c) => c.id === id);
  const j = i + direction;
  if (i < 0 || j < 0 || j >= list.length) return [];
  // Rewrite as 0..n-1 so equal or gapped orders still swap cleanly.
  return [
    { id: list[i].id, sort_order: j },
    { id: list[j].id, sort_order: i },
  ];
}
