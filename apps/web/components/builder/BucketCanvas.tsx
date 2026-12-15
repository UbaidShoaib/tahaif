"use client";

import { useState } from "react";
import { useDndContext, useDraggable, useDroppable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { motion, useReducedMotion } from "framer-motion";
import { Lock, Plus, X } from "lucide-react";
import { fits, freeSlots, kindNoun, SIZE_WIDTH, type Builder, type BuilderKind, type Editor, type Piece, type Size, type Slot } from "@/lib/buckets";
import { cn } from "@/lib/utils";
import { ContainerArt } from "./ContainerArt";
import { PieceVisual } from "./PieceImage";

export const CANVAS_ID = "bucket-canvas";
export const slotDropId = (slotId: string) => `slot:${slotId}`;

/** What is being dragged or has been picked up with a tap, if anything. */
type Carried = { size: Size; role?: string; fromSlot: string | null } | null;

/** Things that hang in the air: they cast no shadow on the counter. */
const FLOATING = new Set(["balloons"]);

/**
 * An empty place while nothing is in hand: a marker standing where the item would,
 * which opens the picker at the things that go there.
 */
function PlaceMarker({ slot, onChoose }: { slot: Slot; onChoose?: () => void }) {
  const floating = slot.accepts_roles?.every((r) => FLOATING.has(r)) ?? false;
  const style = { left: `${slot.x * 100}%`, top: `${slot.y * 100}%`, zIndex: 1150 };
  const body = (
    <>
      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-background/90 text-primary shadow-sm ring-1 ring-primary/30 transition-transform group-hover/place:scale-110 sm:h-9 sm:w-9">
        <Plus aria-hidden className="h-4 w-4" />
      </span>
      <span className="mt-1 max-w-[5.5rem] truncate rounded-full bg-background/80 px-1.5 py-0.5 text-[10px] font-medium leading-tight text-foreground/80 sm:text-xs">
        {slot.label}
      </span>
      {!floating && <span aria-hidden className="mt-0.5 h-1.5 w-10 rounded-[50%] bg-foreground/15 blur-[2px]" />}
    </>
  );
  const className = "group/place absolute flex -translate-x-1/2 -translate-y-full flex-col items-center";
  return onChoose ? (
    <button
      type="button"
      onClick={onChoose}
      aria-label={`Choose for ${slot.label}`}
      data-testid={`place-${slot.id}`}
      className={cn(className, "rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring")}
      style={style}
    >
      {body}
    </button>
  ) : (
    <span aria-hidden data-testid={`place-${slot.id}`} className={cn(className, "pointer-events-none")} style={style}>
      {body}
    </span>
  );
}

/** A place in the container: a soft pad that lights up when the carried item fits. */
function SlotPad({
  slot,
  carried,
  occupied,
  onPick,
}: {
  slot: Slot;
  carried: Carried;
  occupied: boolean;
  onPick?: () => void;
}) {
  const open = !occupied && carried !== null && fits(carried, slot);
  const { setNodeRef, isOver } = useDroppable({ id: slotDropId(slot.id), disabled: !open });
  const width = SIZE_WIDTH[slot.size] * 0.8 * 100;
  const className = cn(
    "absolute -translate-x-1/2 -translate-y-1/2 rounded-[50%] border-2 border-dashed transition-all duration-200",
    occupied && "border-transparent",
    !occupied && !carried && "border-transparent",
    !occupied && carried && !open && "border-foreground/10 opacity-40",
    open && "border-primary bg-primary/15 shadow-[0_0_0_4px_hsl(var(--primary)/0.15)]",
    open && isOver && "scale-110 bg-primary/30",
  );
  const style = { left: `${slot.x * 100}%`, top: `${slot.y * 100}%`, width: `${width}%`, aspectRatio: "2.4", zIndex: occupied ? slot.z : 1150 };
  if (open && onPick) {
    return (
      <button
        ref={setNodeRef}
        type="button"
        onClick={onPick}
        aria-label={`Put it in ${slot.label}`}
        className={cn(className, "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring")}
        style={style}
      />
    );
  }
  return <span ref={setNodeRef} aria-hidden data-testid={`slot-${slot.id}`} data-open={open} className={cn(className, "pointer-events-none")} style={style} />;
}

function PlacedPiece({
  piece,
  kind,
  slotted,
  floating,
  disabled,
  selected,
  onSelect,
  onRemove,
}: {
  piece: Piece;
  kind: BuilderKind;
  slotted: boolean;
  floating: boolean;
  disabled: boolean;
  selected: boolean;
  onSelect: () => void;
  onRemove: () => void;
}) {
  const fixed = disabled || piece.locked;
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `piece:${piece.key}`,
    data: { pieceKey: piece.key },
    disabled: fixed,
  });
  const still = useReducedMotion();
  const sitting = piece.slot_id !== null;
  // Free placement keeps the old fixed tiles; in a slot the item's size decides.
  const width = slotted ? SIZE_WIDTH[piece.size] * 100 : kind === "bouquet" ? 16 : 22;
  const position = { left: `${piece.x * 100}%`, top: `${piece.y * 100}%` };
  return (
    <motion.div
      className="group absolute"
      data-piece={piece.key}
      // Drop in from above and settle; glide when moved to another place.
      initial={still ? false : { ...position, opacity: 0, y: "-60%", scale: 0.85 }}
      animate={{ ...position, opacity: 1, y: "0%", scale: 1 }}
      transition={still ? { duration: 0 } : { type: "spring", stiffness: 420, damping: 22, mass: 0.7 }}
      style={{ ...position, width: `${width}%`, zIndex: isDragging ? 2000 : piece.z }}
    >
      <div
        className={cn("relative aspect-square w-full", sitting ? "-translate-x-1/2 -translate-y-[88%]" : "-translate-x-1/2 -translate-y-1/2")}
        style={{ rotate: `${piece.rotation}deg` }}
      >
        {/* Where it touches the counter: a soft, flat shadow right under it. */}
        {sitting && !floating && piece.cutout && !isDragging && (
          <span aria-hidden className="absolute bottom-[-2%] left-1/2 h-[9%] w-[72%] -translate-x-1/2 rounded-[50%] bg-black/35 blur-[6px]" />
        )}
        <span
          ref={setNodeRef}
          {...listeners}
          {...attributes}
          onClick={fixed ? undefined : onSelect}
          aria-label={
            `${piece.name}${piece.qty > 1 ? ` × ${piece.qty}` : ""}. ` +
            (piece.locked ? "Included with this deal." : slotted ? "Drag or tap to move." : "Drag to move.")
          }
          aria-pressed={fixed ? undefined : selected}
          className={cn(
            "absolute inset-0 block touch-none rounded-lg",
            !fixed && "cursor-grab",
            isDragging && "cursor-grabbing",
            (isDragging || selected) && "ring-2 ring-primary ring-offset-2 ring-offset-transparent",
          )}
          style={{ transform: CSS.Translate.toString(transform) }}
        >
          <PieceVisual cutout={piece.cutout} image={piece.image} round={kind === "bouquet"} floating={floating} sizes="(min-width: 1024px) 240px, 40vw" />
          {piece.qty > 1 && (
            <span className="absolute bottom-0 right-0 rounded bg-background/90 px-1 text-xs font-semibold tabular-nums">
              ×{piece.qty}
            </span>
          )}
        </span>
        {piece.locked && (
          <span className="absolute left-1/2 top-0 inline-flex -translate-x-1/2 items-center gap-1 rounded-full bg-foreground/85 px-2 py-0.5 text-[10px] font-medium text-background">
            <Lock aria-hidden className="h-2.5 w-2.5" /> Included
          </span>
        )}
        {!fixed && (
          <button
            type="button"
            onClick={onRemove}
            aria-label={`Remove ${piece.name}`}
            className={cn(
              "absolute right-[6%] top-[6%] hidden h-7 w-7 items-center justify-center rounded-full bg-foreground text-background shadow-md group-hover:flex group-focus-within:flex",
              selected && "flex",
            )}
          >
            <X aria-hidden className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </motion.div>
  );
}

export function BucketCanvas({
  builder,
  pieces,
  editors,
  cursors,
  you,
  disabled,
  selectedKey: selectedProp,
  onSelect,
  onChoosePlace,
  onRemove,
  onMoveToSlot,
  onPointer,
  className,
}: {
  builder: Pick<Builder, "kind" | "slots" | "components" | "art_back" | "art_front"> & { shop_name?: string | null };
  pieces: Piece[];
  editors: Editor[];
  cursors: Record<string, { x: number; y: number }>;
  you: string | null;
  disabled: boolean;
  /** The tapped item, when the page around the canvas needs to know (to swap it). Kept here otherwise. */
  selectedKey?: string | null;
  onSelect?: (key: string | null) => void;
  /** An empty place was tapped with nothing in hand: show what can go there. */
  onChoosePlace?: (slot: Slot) => void;
  onRemove: (key: string) => void;
  onMoveToSlot: (key: string, slotId: string) => void;
  onPointer: (x: number, y: number) => void;
  className?: string;
}) {
  const { kind, slots } = builder;
  const slotted = slots.length > 0;
  const { setNodeRef, isOver } = useDroppable({ id: CANVAS_ID });
  const { active } = useDndContext();
  const [ownSelected, setOwnSelected] = useState<string | null>(null);
  const selectedKey = selectedProp === undefined ? ownSelected : selectedProp;
  const setSelectedKey = (key: string | null) => {
    setOwnSelected(key);
    onSelect?.(key);
  };
  const roleOf = (componentId: string) => builder.components.find((c) => c.product_id === componentId)?.role;
  const selected = pieces.find((p) => p.key === selectedKey && !p.locked) ?? null;

  // The item in hand: one being dragged (from the palette or the bucket), or one tapped.
  const drag = active?.data.current as { componentId?: string; pieceKey?: string } | undefined;
  const dragComponent = builder.components.find((c) => c.product_id === drag?.componentId);
  const dragPiece = pieces.find((p) => p.key === drag?.pieceKey);
  const held = dragPiece ?? (active ? null : selected);
  const carried: Carried = dragComponent
    ? { size: dragComponent.size, role: dragComponent.role, fromSlot: null }
    : held
      ? { size: held.size, role: roleOf(held.component_id), fromSlot: held.slot_id }
      : null;
  const free = new Set(freeSlots(slots, pieces).map((s) => s.id));

  return (
    <div
      ref={setNodeRef}
      role="region"
      aria-label={`Your ${kindNoun(kind)}`}
      onPointerMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        onPointer((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
      }}
      className={cn(
        // clip, not just hidden: an item hanging over the edge must never let the picture scroll inside its frame.
        "relative isolate aspect-square w-full overflow-hidden overflow-clip rounded-2xl border-2 transition-colors",
        slotted
          ? "border-transparent bg-gradient-to-b from-primary-soft/60 to-muted/60 shadow-sm ring-1 ring-border"
          : "border-dashed bg-muted/40",
        !slotted && kind === "hamper" && "bg-primary-soft/40",
        isOver && !slotted && "border-primary bg-primary/5",
        className,
      )}
    >
      {slotted && <ContainerArt kind={kind} layer="back" src={builder.art_back} sign={builder.shop_name} />}
      {pieces.length === 0 && !slotted && (
        <p className="absolute inset-x-0 top-0 z-[1200] p-4 text-center text-sm text-muted-foreground">
          Drag items here, or tap + to add them
        </p>
      )}
      {!disabled &&
        !carried &&
        slots.filter((s) => free.has(s.id)).map((s) => (
          <PlaceMarker key={`marker:${s.id}`} slot={s} onChoose={onChoosePlace ? () => onChoosePlace(s) : undefined} />
        ))}
      {!disabled &&
        slots.map((s) => (
          <SlotPad
            key={s.id}
            slot={s}
            carried={carried}
            occupied={!free.has(s.id)}
            onPick={selected && !active ? () => { onMoveToSlot(selected.key, s.id); setSelectedKey(null); } : undefined}
          />
        ))}
      {pieces.map((p) => (
        <PlacedPiece
          key={p.key}
          piece={p}
          kind={kind}
          slotted={slotted}
          floating={FLOATING.has(roleOf(p.component_id) ?? "")}
          disabled={disabled}
          selected={slotted && selectedKey === p.key}
          onSelect={() => slotted && setSelectedKey(selectedKey === p.key ? null : p.key)}
          onRemove={() => onRemove(p.key)}
        />
      ))}
      {slotted && (
        <div className="pointer-events-none absolute inset-0 z-[1100]">
          <ContainerArt kind={kind} layer="front" src={builder.art_front} />
        </div>
      )}
      {editors
        .filter((e) => e.id !== you && cursors[e.id])
        .map((e) => (
          <span
            key={e.id}
            aria-hidden
            className="pointer-events-none absolute z-[2100] flex items-center gap-1 text-xs font-medium"
            style={{ left: `${cursors[e.id].x * 100}%`, top: `${cursors[e.id].y * 100}%` }}
          >
            <span className="h-3 w-3 rounded-full ring-2 ring-background" style={{ background: e.color }} />
            <span className="rounded px-1 text-white" style={{ background: e.color }}>{e.name}</span>
          </span>
        ))}
    </div>
  );
}
