import Image from "next/image";
import { Gift } from "lucide-react";
import { isOptimizable } from "@/lib/image-hosts";
import { cn } from "@/lib/utils";

export function PieceImage({ src, sizes }: { src: string | null; sizes: string }) {
  return src ? (
    <Image src={src} alt="" fill sizes={sizes} className="object-cover" unoptimized={!isOptimizable(src)} />
  ) : (
    <Gift aria-hidden className="absolute inset-0 m-auto h-5 w-5 text-muted-foreground" />
  );
}

/**
 * How an item looks inside the container. With a cutout it is the object itself,
 * free-standing with a soft shadow; without one it falls back to a photo tile.
 * Fills its parent, which sets the size.
 */
export function PieceVisual({
  cutout,
  image,
  round = false,
  sizes,
}: {
  cutout: string | null;
  image: string | null;
  round?: boolean;
  sizes: string;
}) {
  if (cutout) {
    return (
      <Image
        src={cutout}
        alt=""
        fill
        sizes={sizes}
        draggable={false}
        className="select-none object-contain object-bottom drop-shadow-[0_6px_5px_rgba(0,0,0,0.3)]"
        unoptimized={!isOptimizable(cutout)}
      />
    );
  }
  return (
    <span
      className={cn(
        "absolute inset-[8%] overflow-hidden border-2 border-background bg-muted shadow-md",
        round ? "rounded-full" : "rounded-lg",
      )}
    >
      <PieceImage src={image} sizes={sizes} />
    </span>
  );
}
