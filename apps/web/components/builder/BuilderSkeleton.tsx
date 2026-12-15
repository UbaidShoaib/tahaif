import { Skeleton } from "@/components/ui/skeleton";

/** The builder's outline while its bucket loads, so the page doesn't jump when it arrives. */
export function BuilderSkeleton({ label }: { label: string }) {
  return (
    <div className="container mx-auto max-w-6xl px-4 py-6" role="status" aria-live="polite">
      <span className="sr-only">{label}</span>
      <Skeleton className="h-9 w-64 max-w-full" />
      <Skeleton className="mt-2 h-4 w-80 max-w-full" />
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_26rem]">
        <Skeleton className="mx-auto aspect-square w-full max-w-[34rem] rounded-2xl" />
        <div>
          <div className="flex gap-2">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-10 w-24 rounded-full" />
            ))}
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="aspect-[4/5] rounded-xl" />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
