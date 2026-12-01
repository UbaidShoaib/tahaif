"use client";

import { useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { Lock, Trash2 } from "lucide-react";
import { ContainerArt } from "@/components/builder/ContainerArt";
import { PieceVisual } from "@/components/builder/PieceImage";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { SIZE_WIDTH } from "@/lib/buckets";
import {
  buildersAdminApi,
  presetChoices,
  QUICK_LAYOUTS,
  ROLE_OPTIONS,
  SIZE_OPTIONS,
  wholeNumber,
  type AdminBuilderConfig,
  type AdminBuilderSlot,
  type ArtLayer,
  type BuilderKind,
  type ComponentRole,
  type Size,
} from "@/lib/builders-admin";
import { cn } from "@/lib/utils";

type Run = (work: () => Promise<AdminBuilderConfig>, done: string) => Promise<void>;
type Draft = { label: string; size: Size; z: string; left: string; top: string; tilt: string; role: ComponentRole | ""; preset: string; locked: boolean };

const clamp01 = (n: number) => Math.min(1, Math.max(0, n));
const round = (n: number) => Math.round(n * 1000) / 1000;

function draftOf(s: AdminBuilderSlot): Draft {
  return {
    label: s.label, size: s.size, z: String(s.z), left: String(Math.round(s.x * 100)), top: String(Math.round(s.y * 100)),
    tilt: String(s.rotation), role: s.accepts_roles?.[0] ?? "", preset: s.preset_component_id ?? "", locked: s.preset_locked,
  };
}

/**
 * Where items go inside the container (ADR 0016). Click the picture to add a place,
 * drag a place to move it, and pick what (if anything) it starts with: an item
 * marked "included" is part of the deal and buyers can't take it out. With no
 * places at all, buyers put items anywhere, as before.
 */
export function SlotLayoutEditor({
  token,
  productId,
  kind,
  config,
  busy,
  run,
}: {
  token: string;
  productId: string;
  kind: BuilderKind;
  config: AdminBuilderConfig;
  busy: boolean;
  run: Run;
}) {
  const canvas = useRef<HTMLDivElement>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [dragging, setDragging] = useState<{ id: string; x: number; y: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const slots = config.slots;
  const selected = slots.find((s) => s.id === selectedId) ?? null;

  const select = (s: AdminBuilderSlot | null) => {
    setSelectedId(s?.id ?? null);
    setDraft(s ? draftOf(s) : null);
    setError(null);
  };

  const at = (e: { clientX: number; clientY: number }) => {
    const r = canvas.current?.getBoundingClientRect();
    if (!r || r.width === 0) return { x: 0.5, y: 0.5 };
    return { x: round(clamp01((e.clientX - r.left) / r.width)), y: round(clamp01((e.clientY - r.top) / r.height)) };
  };

  const addAt = (x: number, y: number) =>
    void run(
      () => buildersAdminApi.addSlot(token, productId, { label: `Place ${slots.length + 1}`, x, y, size: "m", z: slots.length + 1 }),
      "Place added. Drag it where it belongs.",
    );

  const quickLayout = () =>
    void run(async () => {
      let latest = config;
      for (const s of QUICK_LAYOUTS[kind]) latest = await buildersAdminApi.addSlot(token, productId, s);
      return latest;
    }, "Starting layout added. Adjust the places to match your picture.");

  // Dragging a marker: follow the pointer, save once on release.
  const onMarkerDown = (e: ReactPointerEvent<HTMLButtonElement>, s: AdminBuilderSlot) => {
    if (busy) return;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    setDragging({ id: s.id, x: s.x, y: s.y });
  };
  const onMarkerMove = (e: ReactPointerEvent<HTMLButtonElement>) => {
    if (dragging) setDragging({ id: dragging.id, ...at(e) });
  };
  const onMarkerUp = (s: AdminBuilderSlot) => {
    const d = dragging;
    setDragging(null);
    if (!d || (Math.abs(d.x - s.x) < 0.01 && Math.abs(d.y - s.y) < 0.01)) return select(s);
    void run(() => buildersAdminApi.updateSlot(token, productId, s.id, { x: d.x, y: d.y }), `${s.label} moved.`).then(() =>
      select({ ...s, x: d.x, y: d.y }),
    );
  };

  const save = () => {
    if (!selected || !draft) return;
    const z = wholeNumber(draft.z, 0, 1199);
    const left = wholeNumber(draft.left, 0, 100);
    const top = wholeNumber(draft.top, 0, 100);
    const tilt = Number(draft.tilt);
    if (!draft.label.trim()) return setError("Give the place a name, like “Back left”.");
    if (z === null) return setError("Layer must be a whole number from 0 to 1199.");
    if (left === null || top === null) return setError("Left and top must be whole numbers from 0 to 100.");
    if (!Number.isFinite(tilt) || Math.abs(tilt) > 180) return setError("Tilt must be between -180 and 180.");
    setError(null);
    void run(
      () =>
        buildersAdminApi.updateSlot(token, productId, selected.id, {
          label: draft.label.trim(), size: draft.size, z, x: left / 100, y: top / 100, rotation: tilt,
          accepts_roles: draft.role ? [draft.role] : null,
          preset_component_id: draft.preset || null,
          preset_locked: !!draft.preset && draft.locked,
        }),
      `${draft.label.trim()} saved.`,
    );
  };

  const uploadArt = (layer: ArtLayer, file: File | undefined) => {
    if (file) void run(() => buildersAdminApi.uploadArt(token, productId, layer, file), layer === "back" ? "Back picture saved." : "Front rim saved.");
  };

  const set = (patch: Partial<Draft>) => setDraft((d) => (d ? { ...d, ...patch } : d));
  const choices = draft ? presetChoices({ size: draft.size, accepts_roles: draft.role ? [draft.role] : null }, config.components) : [];

  return (
    <div className="space-y-3 border-t pt-4">
      <div>
        <h3 className="text-sm font-semibold">Places inside the {kind}</h3>
        <p className="text-sm text-muted-foreground">
          Each place holds one item of its size or smaller, so the {kind} looks real and is full when the places run out.
          Click the picture to add a place and drag to move it. No places = buyers put items anywhere.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,360px)_1fr]">
        <div>
          <div
            ref={canvas}
            role="application"
            aria-label="Layout picture. Click to add a place."
            onClick={(e) => {
              if (e.target === e.currentTarget && !busy) {
                const p = at(e);
                addAt(p.x, p.y);
              }
            }}
            className="relative isolate aspect-square w-full cursor-crosshair overflow-hidden rounded-xl border bg-gradient-to-b from-primary-soft/60 to-muted/60"
          >
            <div className="pointer-events-none absolute inset-0"><ContainerArt kind={kind} layer="back" src={config.art_back} /></div>
            {slots.map((s) => {
              const preset = config.components.find((c) => c.component_product_id === s.preset_component_id);
              const pos = dragging?.id === s.id ? dragging : s;
              return preset ? (
                <span
                  key={`p-${s.id}`}
                  aria-hidden
                  className="pointer-events-none absolute aspect-square -translate-x-1/2 -translate-y-[88%]"
                  style={{ left: `${pos.x * 100}%`, top: `${pos.y * 100}%`, width: `${SIZE_WIDTH[preset.size] * 100}%`, zIndex: s.z, rotate: `${s.rotation}deg` }}
                >
                  <PieceVisual cutout={preset.cutout} image={preset.image} sizes="140px" />
                </span>
              ) : null;
            })}
            <div className="pointer-events-none absolute inset-0 z-[1100]"><ContainerArt kind={kind} layer="front" src={config.art_front} /></div>
            {slots.map((s, i) => {
              const pos = dragging?.id === s.id ? dragging : s;
              return (
                <button
                  key={s.id}
                  type="button"
                  aria-label={`${s.label} (${SIZE_OPTIONS.find((o) => o.value === s.size)?.label})`}
                  aria-pressed={selectedId === s.id}
                  onPointerDown={(e) => onMarkerDown(e, s)}
                  onPointerMove={onMarkerMove}
                  onPointerUp={() => onMarkerUp(s)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(s); } }}
                  className={cn(
                    "absolute z-[1200] flex -translate-x-1/2 -translate-y-1/2 cursor-grab touch-none items-center justify-center rounded-[50%] border-2 border-dashed border-foreground/60 bg-background/70 text-xs font-semibold",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    selectedId === s.id && "border-solid border-primary bg-primary/20",
                  )}
                  style={{ left: `${pos.x * 100}%`, top: `${pos.y * 100}%`, width: `${SIZE_WIDTH[s.size] * 80}%`, aspectRatio: "2.4" }}
                >
                  {i + 1}
                  {s.preset_locked && <Lock aria-hidden className="ml-0.5 h-3 w-3" />}
                </button>
              );
            })}
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {slots.length === 0 && (
              <Button size="sm" variant="outline" disabled={busy} onClick={quickLayout}>
                Start with a ready-made layout
              </Button>
            )}
            <Button size="sm" variant="outline" disabled={busy} onClick={() => addAt(0.5, 0.5)}>Add a place</Button>
          </div>
        </div>

        <div className="space-y-3">
          {selected && draft ? (
            <div className="space-y-2 rounded-lg border p-3">
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                <FormField label="Name" className="col-span-2 sm:col-span-1">
                  {(p) => <Input {...p} value={draft.label} maxLength={60} onChange={(e) => set({ label: e.target.value })} />}
                </FormField>
                <FormField label="Size">
                  {(p) => (
                    <Select {...p} value={draft.size} onChange={(e) => set({ size: e.target.value as Size })}>
                      {SIZE_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </Select>
                  )}
                </FormField>
                <FormField label="Takes">
                  {(p) => (
                    <Select {...p} value={draft.role} onChange={(e) => set({ role: e.target.value as ComponentRole | "" })}>
                      <option value="">Anything</option>
                      {ROLE_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label} only</option>)}
                    </Select>
                  )}
                </FormField>
                <FormField label="Left %">
                  {(p) => <Input {...p} inputMode="numeric" value={draft.left} onChange={(e) => set({ left: e.target.value })} />}
                </FormField>
                <FormField label="Top %">
                  {(p) => <Input {...p} inputMode="numeric" value={draft.top} onChange={(e) => set({ top: e.target.value })} />}
                </FormField>
                <FormField label="Layer" hint="Higher = in front. 1101+ sits over the front of the basket or wrap.">
                  {(p) => <Input {...p} inputMode="numeric" value={draft.z} onChange={(e) => set({ z: e.target.value })} />}
                </FormField>
                <FormField label="Tilt (degrees)">
                  {(p) => <Input {...p} inputMode="decimal" value={draft.tilt} onChange={(e) => set({ tilt: e.target.value })} />}
                </FormField>
                <FormField label="Starts with" className="col-span-2">
                  {(p) => (
                    <Select {...p} value={draft.preset} onChange={(e) => set({ preset: e.target.value })}>
                      <option value="">Empty (buyer chooses)</option>
                      {choices.map((c) => <option key={c.id} value={c.component_product_id}>{c.name}</option>)}
                    </Select>
                  )}
                </FormField>
              </div>
              <label className={cn("flex items-start gap-2 text-sm", !draft.preset && "opacity-50")}>
                <input
                  type="checkbox"
                  className="mt-1"
                  disabled={!draft.preset}
                  checked={!!draft.preset && draft.locked}
                  onChange={(e) => set({ locked: e.target.checked })}
                />
                <span>
                  Included in the deal
                  <span className="block text-xs text-muted-foreground">
                    Buyers can&apos;t remove it and don&apos;t pay extra: its cost is part of the main price. Unticked, it is only a suggestion they can swap.
                  </span>
                </span>
              </label>
              {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
              <div className="flex gap-2">
                <Button size="sm" disabled={busy} onClick={save}>Save place</Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={busy}
                  aria-label={`Remove ${selected.label}`}
                  onClick={() => void run(() => buildersAdminApi.removeSlot(token, productId, selected.id), `${selected.label} removed.`).then(() => select(null))}
                >
                  <Trash2 aria-hidden className="mr-1 h-4 w-4" /> Remove
                </Button>
              </div>
            </div>
          ) : (
            <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">
              {slots.length === 0
                ? "No places yet. Start with a ready-made layout, or click the picture."
                : "Choose a place on the picture to rename it, resize it or decide what it starts with."}
            </p>
          )}

          <div className="grid gap-2 sm:grid-cols-2">
            {(["back", "front"] as const).map((layer) => {
              const url = layer === "back" ? config.art_back : config.art_front;
              return (
                <div key={layer} className="space-y-1 rounded-lg border p-3 text-sm">
                  <label className="block font-medium" htmlFor={`art-${layer}`}>
                    {layer === "back" ? "Back picture" : "Front rim picture"}
                  </label>
                  <p className="text-xs text-muted-foreground">
                    {layer === "back"
                      ? "Square photo of the empty basket or wrap, drawn behind the items."
                      : "The front edge only, on a transparent background (PNG or WebP), drawn over the items."}
                  </p>
                  <input
                    id={`art-${layer}`}
                    type="file"
                    accept={layer === "back" ? "image/jpeg,image/png,image/webp" : "image/png,image/webp"}
                    disabled={busy}
                    className="block w-full text-xs"
                    onChange={(e) => { uploadArt(layer, e.target.files?.[0]); e.target.value = ""; }}
                  />
                  {url ? (
                    <Button size="sm" variant="ghost" disabled={busy}
                      onClick={() => void run(() => buildersAdminApi.removeArt(token, productId, layer), "Using the built-in drawing again.")}>
                      Use the built-in drawing
                    </Button>
                  ) : (
                    <p className="text-xs text-muted-foreground">Using the built-in drawing.</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
