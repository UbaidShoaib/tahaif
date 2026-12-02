import { SIZE_WIDTH, type BucketLayout, type Size } from "@/lib/buckets";
import { ContainerArt } from "./ContainerArt";
import { PieceVisual } from "./PieceImage";

const widthOf = (size: string) => SIZE_WIDTH[(size in SIZE_WIDTH ? size : "m") as Size];

/**
 * A build-your-own bucket exactly as the buyer arranged it, for whoever packs it:
 * the picture, plus a numbered list saying what goes in which place (ADR 0016).
 */
export function BucketLayoutView({ layout, name }: { layout: BucketLayout; name: string }) {
  if (layout.pieces.length === 0) return null;
  const kind = layout.kind === "bouquet" || layout.kind === "deal" ? layout.kind : "hamper";
  const placed = layout.pieces.some((p) => p.slot_label);
  return (
    <details className="rounded-lg border p-2 text-sm">
      <summary className="cursor-pointer font-medium">How {name} was arranged</summary>
      <div className="mt-2 grid gap-3 sm:grid-cols-[minmax(0,220px)_1fr]">
        <div
          role="img"
          aria-label={`Arrangement of ${name}`}
          className="relative isolate aspect-square w-full overflow-hidden rounded-lg bg-gradient-to-b from-primary-soft/60 to-muted/60"
        >
          {placed && <ContainerArt kind={kind} layer="back" src={layout.art_back} />}
          {layout.pieces.map((p, i) => (
            <span
              key={i}
              className={`absolute aspect-square -translate-x-1/2 ${placed ? "-translate-y-[88%]" : "-translate-y-1/2"}`}
              style={{ left: `${p.x * 100}%`, top: `${p.y * 100}%`, width: `${widthOf(p.size) * 100}%`, zIndex: p.z, rotate: `${p.rotation}deg` }}
            >
              <PieceVisual cutout={p.cutout} image={p.image} round={kind === "bouquet"} sizes="100px" />
              <span className="absolute left-1/2 top-1/2 flex h-5 w-5 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-foreground text-[10px] font-semibold text-background">
                {i + 1}
              </span>
            </span>
          ))}
          {placed && (
            <div className="pointer-events-none absolute inset-0 z-[1100]">
              <ContainerArt kind={kind} layer="front" src={layout.art_front} />
            </div>
          )}
        </div>
        <ol className="list-decimal space-y-0.5 ps-5">
          {layout.pieces.map((p, i) => (
            <li key={i}>
              {p.slot_label && <span className="text-muted-foreground">{p.slot_label}: </span>}
              {p.qty > 1 && `${p.qty} × `}
              {p.name}
              {p.included && <span className="text-muted-foreground"> (included)</span>}
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}
