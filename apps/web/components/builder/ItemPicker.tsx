"use client";

import { useSyncExternalStore } from "react";
import Image from "next/image";
import { useDraggable } from "@dnd-kit/core";
import { ArrowLeftRight, Check, Gift, Plus, Search, X } from "lucide-react";
import { Price } from "@/components/money/Price";
import { Button } from "@/components/ui/button";
import { fits, roleLabel, rolesOf, type Bucket, type BuilderComponent, type PickAction, type Piece } from "@/lib/buckets";
import { isOptimizable } from "@/lib/image-hosts";
import { cn } from "@/lib/utils";

export type PickerSort = "recommended" | "price-asc" | "price-desc";

/** Show the search box and the sort once scrolling the list stops being quicker than typing. */
const SEARCH_FROM = 9;

const FINE_POINTER = "(pointer: fine)";
const finePointer = (): MediaQueryList | null =>
  typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(FINE_POINTER) : null;
function subscribePointer(onChange: () => void): () => void {
  const query = finePointer();
  query?.addEventListener("change", onChange);
  return () => query?.removeEventListener("change", onChange);
}
/** A mouse or trackpad: dragging from the list is offered there, never on a touch screen, where it would fight scrolling. */
function useFinePointer(): boolean {
  return useSyncExternalStore(
    subscribePointer,
    () => finePointer()?.matches ?? false,
    () => false,
  );
}

/** A product photo fills its tile; an item that is already a cut-out (or a drawing) is shown whole. */
function ItemPhoto({ src, whole }: { src: string | null; whole: boolean }) {
  if (!src) return <Gift aria-hidden className="absolute inset-0 m-auto h-8 w-8 text-muted-foreground" />;
  return (
    <Image
      src={src}
      alt=""
      fill
      sizes="(min-width: 1024px) 200px, 45vw"
      draggable={false}
      className={cn("select-none", whole ? "object-contain p-2" : "object-cover")}
      unoptimized={!isOptimizable(src)}
    />
  );
}

function ItemCard({
  component,
  action,
  chosen,
  slotted,
  disabled,
  draggable,
  onPick,
  onRemove,
}: {
  component: BuilderComponent;
  action: PickAction;
  /** This item's pieces in the bucket that the buyer chose (not the ones that come with the deal). */
  chosen: Piece[];
  slotted: boolean;
  disabled: boolean;
  draggable: boolean;
  onPick: () => void;
  onRemove: (key: string) => void;
}) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: `palette:${component.product_id}`,
    data: { componentId: component.product_id },
    disabled: !draggable || disabled || action !== "add",
  });
  const count = chosen.reduce((n, p) => n + p.qty, 0);
  const picked = count > 0;
  const last = chosen[chosen.length - 1];
  const canDrag = draggable && !disabled && action === "add";
  return (
    <li
      data-picked={picked}
      className={cn(
        "flex flex-col overflow-hidden rounded-xl border bg-card transition-shadow",
        picked ? "border-primary ring-1 ring-primary" : "hover:shadow-md",
        isDragging && "opacity-50",
        action === "full" && !picked && "opacity-60",
      )}
    >
      <span
        ref={setNodeRef}
        {...(canDrag ? listeners : {})}
        {...(canDrag ? attributes : {})}
        aria-label={canDrag ? `Drag ${component.name} into place` : undefined}
        className={cn("relative block aspect-[4/3] bg-muted sm:aspect-square", canDrag && "cursor-grab active:cursor-grabbing")}
      >
        <ItemPhoto src={component.image} whole={component.image === component.cutout || !!component.image?.startsWith("/builder/")} />
        {picked && (
          <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-primary px-2 py-0.5 text-xs font-medium text-primary-foreground shadow-sm">
            <Check aria-hidden className="h-3 w-3" />
            {count > 1 ? `Added × ${count}` : "Added"}
          </span>
        )}
      </span>
      <div className="flex flex-1 flex-col gap-2 p-2.5">
        <p className="line-clamp-2 min-h-[2.5rem] text-sm font-medium leading-tight">
          {component.name}
          {component.shop && <span className="block text-xs font-normal text-muted-foreground">by {component.shop}</span>}
        </p>
        <Price pkr={component.price_pkr} className="text-sm text-muted-foreground" />
        <div className="mt-auto flex gap-1.5">
          {picked && slotted ? (
            <>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="min-w-0 flex-1 px-2"
                disabled={disabled}
                onClick={() => last && onRemove(last.key)}
                aria-label={`Remove ${component.name}`}
              >
                <X aria-hidden className="h-4 w-4" /> Remove
              </Button>
              {action === "add" && (
                <Button
                  type="button"
                  variant="soft"
                  size="sm"
                  className="w-9 shrink-0 px-0"
                  disabled={disabled}
                  onClick={onPick}
                  aria-label={`Add another ${component.name}`}
                >
                  <Plus aria-hidden className="h-4 w-4" />
                </Button>
              )}
            </>
          ) : action === "swap" ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="min-w-0 flex-1 px-2"
              disabled={disabled}
              onClick={onPick}
              aria-label={`Swap in ${component.name}`}
            >
              <ArrowLeftRight aria-hidden className="h-4 w-4" /> Swap in
            </Button>
          ) : (
            <Button
              type="button"
              variant="soft"
              size="sm"
              className="min-w-0 flex-1 px-2"
              disabled={disabled || action === "full"}
              onClick={onPick}
              aria-label={`Add ${component.name}`}
            >
              {action === "full" ? "No room left" : <><Plus aria-hidden className="h-4 w-4" /> Add</>}
            </Button>
          )}
        </div>
      </div>
    </li>
  );
}

/**
 * Everything that can go in: one tab per kind of item, each a grid of photo cards.
 * A card adds its item, swaps it in when its place is taken, or takes it out again.
 */
export function ItemPicker({
  bucket,
  pieces,
  disabled,
  role,
  onRole,
  query,
  onQuery,
  sort,
  onSort,
  actionFor,
  onPick,
  onRemove,
  tabsClassName,
}: {
  bucket: Bucket;
  /** The pieces as shown (with this browser's unconfirmed moves). */
  pieces: Piece[];
  disabled: boolean;
  role: string;
  onRole: (role: string) => void;
  query: string;
  onQuery: (query: string) => void;
  sort: PickerSort;
  onSort: (sort: PickerSort) => void;
  actionFor: (component: BuilderComponent) => PickAction;
  onPick: (component: BuilderComponent) => void;
  onRemove: (key: string) => void;
  tabsClassName?: string;
}) {
  const fine = useFinePointer();
  const { components, slots } = bucket.builder;
  const slotted = slots.length > 0;
  const roles = rolesOf(components);
  const active = roles.includes(role) ? role : roles[0];
  const chosenOf = (c: BuilderComponent) => pieces.filter((p) => p.component_id === c.product_id && !p.locked);
  const chosenIn = (r: string) => components.filter((c) => c.role === r).reduce((n, c) => n + chosenOf(c).length, 0);

  const needle = query.trim().toLowerCase();
  const shown = components
    .filter((c) => (needle ? `${c.name} ${c.shop ?? ""}`.toLowerCase().includes(needle) : c.role === active))
    .sort((a, b) => (sort === "price-asc" ? a.price_pkr - b.price_pkr : sort === "price-desc" ? b.price_pkr - a.price_pkr : 0));
  // How many of this kind the layout has room for, as a hint under the tabs.
  const places = slotted ? slots.filter((s) => components.some((c) => c.role === active && fits(c, s))).length : 0;

  return (
    <section aria-label="Choose your items">
      <div className={cn("bg-background py-1", tabsClassName)}>
        <div role="tablist" aria-label="Kinds of item" className="-mx-1 flex gap-2 overflow-x-auto px-1 py-1 [scrollbar-width:none] lg:flex-wrap">
          {roles.map((r) => {
            const n = chosenIn(r);
            const current = !needle && r === active;
            return (
              <button
                key={r}
                type="button"
                role="tab"
                id={`tab-${r}`}
                aria-selected={current}
                aria-controls="picker-panel"
                onClick={() => {
                  onQuery("");
                  onRole(r);
                }}
                className={cn(
                  "inline-flex h-10 shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  current ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-muted",
                )}
              >
                {roleLabel(r)}
                {n > 0 && (
                  <span
                    className={cn(
                      "inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-xs tabular-nums",
                      current ? "bg-primary-foreground/20" : "bg-primary text-primary-foreground",
                    )}
                  >
                    {n}
                    <span className="sr-only"> chosen</span>
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
      <div className="pb-2">
        {components.length >= SEARCH_FROM && (
          <div className="mt-1 flex gap-2">
            <label className="relative min-w-0 flex-1">
              <span className="sr-only">Search items</span>
              <Search aria-hidden className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                type="search"
                value={query}
                onChange={(e) => onQuery(e.target.value)}
                placeholder="Search all items"
                className="h-10 w-full rounded-full border border-input bg-background pe-3 ps-9 text-base focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:text-sm"
              />
            </label>
            <label>
              <span className="sr-only">Sort by</span>
              <select
                value={sort}
                onChange={(e) => onSort(e.target.value as PickerSort)}
                className="h-10 rounded-full border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="recommended">Recommended</option>
                <option value="price-asc">Price: low to high</option>
                <option value="price-desc">Price: high to low</option>
              </select>
            </label>
          </div>
        )}
      </div>

      <div id="picker-panel" role="tabpanel" aria-labelledby={needle ? undefined : `tab-${active}`} aria-label={needle ? "Search results" : undefined}>
        <p className="mb-2 text-xs text-muted-foreground" aria-live="polite">
          {needle
            ? `${shown.length} ${shown.length === 1 ? "item" : "items"} for “${query.trim()}”`
            : places > 0
              ? `${shown.length} to choose from · room for ${places === 1 ? "one" : `up to ${places}`}`
              : `${shown.length} to choose from`}
        </p>
        {shown.length === 0 ? (
          <p className="rounded-xl border border-dashed p-6 text-center text-sm text-muted-foreground">
            Nothing matches that. Try another word, or pick a tab above.
          </p>
        ) : (
          <ul className="grid grid-cols-2 gap-3">
            {shown.map((c) => (
              <ItemCard
                key={c.product_id}
                component={c}
                action={actionFor(c)}
                chosen={chosenOf(c)}
                slotted={slotted}
                disabled={disabled}
                draggable={fine}
                onPick={() => onPick(c)}
                onRemove={onRemove}
              />
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
