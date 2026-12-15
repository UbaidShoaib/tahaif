"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { bucketsApi, forgetDraft, recallDraft, rememberDraft } from "@/lib/buckets";
import { ApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/auth.store";
import { BuilderSkeleton } from "@/components/builder/BuilderSkeleton";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

/**
 * Opens a builder: carries on with the unfinished one this browser was working on,
 * or starts a new one, then moves to its shareable editing link.
 */
export default function StartBuilderPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const started = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const open = (id: string, token: string) => router.replace(`/build/b/${id}?t=${encodeURIComponent(token)}`);
    const startNew = () =>
      bucketsApi.create(slug, accessToken).then((b) => {
        const token = b.share_token ?? "";
        rememberDraft(slug, { id: b.id, token });
        open(b.id, token);
      });
    const draft = recallDraft(slug);
    const resumed = draft
      ? bucketsApi.get(draft.id, draft.token).then(
          (b) => (b.status === "draft" && b.builder.slug === slug ? (open(b.id, draft.token), true) : false),
          () => false,
        )
      : Promise.resolve(false);
    resumed
      .then((ok) => {
        if (ok) return;
        forgetDraft(slug);
        return startNew();
      })
      .catch((err: unknown) =>
        setError(err instanceof ApiError ? err.detail : "We couldn't reach the shop. Check your connection and try again."),
      );
  }, [slug, accessToken, router]);

  if (error) {
    return (
      <EmptyState
        title="We can't open this right now"
        description={error}
        action={
          <div className="flex flex-wrap justify-center gap-2">
            <Button onClick={() => window.location.reload()}>Try again</Button>
            <Button variant="outline" asChild>
              <Link href="/">Back to the shop</Link>
            </Button>
          </div>
        }
      />
    );
  }
  return <BuilderSkeleton label="Getting things ready…" />;
}
