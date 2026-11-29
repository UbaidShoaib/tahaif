import Image from "next/image";
import { isOptimizable } from "@/lib/image-hosts";

type Kind = "hamper" | "bouquet";
type Layer = "back" | "front";

/**
 * The container the items sit in, in two layers: `back` goes behind the items and
 * `front` (the rim) over them, which is what makes things look like they're inside.
 * Uses the builder's uploaded artwork when there is some, else a built-in drawing
 * in the brand colours (ADR 0016).
 */
export function ContainerArt({ kind, layer, src }: { kind: Kind; layer: Layer; src: string | null }) {
  if (src) {
    return (
      <Image
        src={src}
        alt=""
        fill
        sizes="(min-width: 1024px) 640px, 100vw"
        className="pointer-events-none select-none object-contain"
        unoptimized={!isOptimizable(src)}
        data-testid={`art-${layer}`}
      />
    );
  }
  const Drawing = kind === "hamper" ? (layer === "back" ? BasketBack : BasketFront) : layer === "back" ? WrapBack : WrapFront;
  return (
    <svg
      viewBox="0 0 100 100"
      aria-hidden
      data-testid={`art-${layer}`}
      className="pointer-events-none absolute inset-0 h-full w-full select-none"
    >
      <Drawing />
    </svg>
  );
}

const WICKER = "hsl(32 45% 52%)";
const WICKER_DARK = "hsl(28 45% 36%)";
const WICKER_LIGHT = "hsl(36 55% 66%)";

function BasketBack() {
  return (
    <>
      {/* Handle */}
      <path d="M17 60 C 17 4, 83 4, 83 60" fill="none" stroke={WICKER_DARK} strokeWidth="3.4" strokeLinecap="round" />
      <path d="M17 60 C 17 4, 83 4, 83 60" fill="none" stroke={WICKER_LIGHT} strokeWidth="1" strokeDasharray="2 2.4" strokeLinecap="round" />
      {/* The inside of the basket, seen through the opening */}
      <ellipse cx="50" cy="60" rx="38" ry="13" fill="hsl(26 38% 22%)" />
      <ellipse cx="50" cy="62" rx="34" ry="10" fill="hsl(40 60% 88%)" opacity="0.9" />
      {/* Ground shadow */}
      <ellipse cx="50" cy="94" rx="34" ry="3.5" fill="black" opacity="0.12" />
    </>
  );
}

function BasketFront() {
  const rows = [66, 72, 78, 84, 90];
  return (
    <>
      <defs>
        <clipPath id="basket-body">
          <path d="M12 60 C 12 72, 88 72, 88 60 L 80 90 C 78 96, 22 96, 20 90 Z" />
        </clipPath>
      </defs>
      <path d="M12 60 C 12 72, 88 72, 88 60 L 80 90 C 78 96, 22 96, 20 90 Z" fill={WICKER} />
      <g clipPath="url(#basket-body)" fill="none">
        {rows.map((y, i) => (
          <path
            key={y}
            d={`M8 ${y} C 30 ${y + 7}, 70 ${y + 7}, 92 ${y}`}
            stroke={i % 2 ? WICKER_LIGHT : WICKER_DARK}
            strokeWidth="1.3"
            strokeDasharray="5 3"
            strokeDashoffset={i % 2 ? 4 : 0}
          />
        ))}
        {[24, 37, 50, 63, 76].map((x) => (
          <path key={x} d={`M${x} 62 L ${50 + (x - 50) * 0.82} 96`} stroke={WICKER_DARK} strokeWidth="0.7" opacity="0.5" />
        ))}
      </g>
      {/* Front lip of the rim */}
      <path d="M12 60 C 12 72, 88 72, 88 60" fill="none" stroke={WICKER_DARK} strokeWidth="3" strokeLinecap="round" />
      <path d="M12 60 C 12 72, 88 72, 88 60" fill="none" stroke={WICKER_LIGHT} strokeWidth="0.9" strokeDasharray="2 2.2" />
      {/* Ribbon in the brand colour */}
      <path d="M15 76 C 30 84, 70 84, 85 76 L 84 81 C 70 89, 30 89, 16 81 Z" className="fill-primary" opacity="0.92" />
      <path d="M46 80 l-7 -4 v10 z M54 80 l7 -4 v10 z" className="fill-primary" />
      <circle cx="50" cy="81" r="2.2" className="fill-primary" stroke="white" strokeWidth="0.4" />
    </>
  );
}

function WrapBack() {
  return (
    <>
      <ellipse cx="50" cy="95" rx="20" ry="2.5" fill="black" opacity="0.12" />
      {/* Back sheet of paper, fanned out behind the stems */}
      <path d="M50 96 L 6 30 C 20 12, 80 12, 94 30 Z" fill="hsl(36 45% 84%)" />
      <path d="M50 96 L 16 30 C 28 20, 72 20, 84 30 Z" fill="hsl(36 40% 90%)" />
      {/* Stems gathered at the bottom */}
      <g stroke="hsl(120 30% 34%)" strokeWidth="1.1" strokeLinecap="round">
        <path d="M50 92 L 38 52" />
        <path d="M50 92 L 46 50" />
        <path d="M50 92 L 54 50" />
        <path d="M50 92 L 62 52" />
      </g>
    </>
  );
}

function WrapFront() {
  return (
    <>
      {/* Front folds of the wrap */}
      <path d="M50 97 L 10 46 C 22 60, 40 68, 50 70 Z" fill="hsl(34 42% 76%)" />
      <path d="M50 97 L 90 46 C 78 60, 60 68, 50 70 Z" fill="hsl(34 38% 70%)" />
      <path d="M50 97 L 10 46" stroke="hsl(30 30% 56%)" strokeWidth="0.5" fill="none" />
      <path d="M50 97 L 90 46" stroke="hsl(30 30% 52%)" strokeWidth="0.5" fill="none" />
      {/* Ribbon tie */}
      <path d="M40 82 C 46 86, 54 86, 60 82 L 59 86 C 54 90, 46 90, 41 86 Z" className="fill-primary" />
      <path d="M47 86 l-8 -5 v11 z M53 86 l8 -5 v11 z" className="fill-primary" />
      <circle cx="50" cy="86.5" r="2" className="fill-primary" stroke="white" strokeWidth="0.4" />
    </>
  );
}
