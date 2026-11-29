"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useAuthStore } from "@/stores/auth.store";
import {
  NEXT_STATUS,
  vendorApi,
  type FulfillmentStatus,
  type VendorFulfillmentRead,
} from "@/lib/vendor";
import { OrderStatusBadge, statusLabel } from "@/components/orders/OrderStatusBadge";
import { DeliveryPhotoForm } from "@/components/vendor/DeliveryPhotoForm";
import { formatCalendarDate } from "@/lib/datetime";
import { usePolling } from "@/hooks/use-polling";
import { BucketLayoutView } from "@/components/builder/BucketLayoutView";

const FULFILLMENT_STATUSES: FulfillmentStatus[] = [
  "pending",
  "preparing",
  "ready",
  "dispatched",
  "out_for_delivery",
  "delivered",
  "failed",
];

// Button wording for moving a fulfilment to its next status.
const ACTION_LABELS: Record<FulfillmentStatus, string> = {
  pending: "Pending",
  preparing: "Preparing",
  ready: "Ready",
  dispatched: "Dispatched",
  out_for_delivery: "Out for Delivery",
  delivered: "Delivered",
  failed: "Failed",
};

// Once the gift has left the shop, the rider can confirm delivery with a photo.
const PHOTO_STATUSES = new Set<FulfillmentStatus>(["dispatched", "out_for_delivery", "delivered"]);

function formatPKR(paisa: number) {
  return `PKR ${(paisa / 100).toLocaleString("en-PK", { minimumFractionDigits: 0 })}`;
}

function formatDate(isoDate: string) {
  return formatCalendarDate(isoDate, { day: "numeric", month: "short", year: "numeric" });
}

export default function VendorOrdersPage() {
  const { accessToken, isLoading: authLoading } = useAuthStore();
  const [fulfillments, setFulfillments] = useState<VendorFulfillmentRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filterStatus, setFilterStatus] = useState<FulfillmentStatus | "">("");
  const [updating, setUpdating] = useState<string | null>(null);
  const [rowError, setRowError] = useState<Record<string, string>>({});

  const load = useCallback(
    (token: string) => {
      setLoading(true);
      vendorApi
        .listFulfillments(token, filterStatus || undefined)
        .then(setFulfillments)
        .catch(() => setError("Failed to load fulfillments."))
        .finally(() => setLoading(false));
    },
    [filterStatus],
  );

  useEffect(() => {
    if (authLoading) return;
    if (!accessToken) {
      setLoading(false);
      return;
    }
    load(accessToken);
  }, [accessToken, authLoading, load]);

  // New and newly paid orders appear without a manual refresh; paused mid-update.
  usePolling(
    () => {
      if (accessToken) {
        vendorApi.listFulfillments(accessToken, filterStatus || undefined).then(setFulfillments).catch(() => {});
      }
    },
    !!accessToken && updating === null,
    30_000,
  );

  const advance = async (f: VendorFulfillmentRead) => {
    if (!accessToken) return;
    const next = NEXT_STATUS[f.status];
    if (!next) return;
    setUpdating(f.id);
    setRowError((prev) => {
      const copy = { ...prev };
      delete copy[f.id];
      return copy;
    });
    try {
      const updated = await vendorApi.updateFulfillment(f.id, { status: next }, accessToken);
      setFulfillments((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not update this fulfillment";
      setRowError((prev) => ({ ...prev, [f.id]: msg }));
    } finally {
      setUpdating(null);
    }
  };

  if (authLoading || loading) {
    return (
      <div className="container mx-auto px-4 py-16 text-center">
        <p className="text-muted-foreground">Loading fulfillments…</p>
      </div>
    );
  }

  if (!accessToken) {
    return (
      <div className="container mx-auto px-4 py-16 text-center">
        <p className="text-muted-foreground mb-6">Please sign in to view your fulfillments.</p>
        <Link href="/login" className="text-sm text-link hover:underline">
          Sign In
        </Link>
      </div>
    );
  }

  if (error) {
    return (
      <div className="container mx-auto px-4 py-16 text-center">
        <p className="text-destructive">{error}</p>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8 max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Fulfillments</h1>
        <Link href="/vendor/dashboard" className="text-sm text-link hover:underline">
          ← Dashboard
        </Link>
      </div>

      <div className="mb-5">
        <label htmlFor="status-filter" className="text-sm font-medium me-3">
          Filter by status:
        </label>
        <select
          id="status-filter"
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value as FulfillmentStatus | "")}
          className="text-sm border rounded-lg px-3 py-1.5 bg-background"
        >
          <option value="">All</option>
          {FULFILLMENT_STATUSES.map((s) => (
            <option key={s} value={s}>
              {statusLabel(s, "fulfillment")}
            </option>
          ))}
        </select>
      </div>

      {fulfillments.length === 0 ? (
        <p className="text-muted-foreground text-center py-16">No fulfillments found.</p>
      ) : (
        <ul className="space-y-4">
          {fulfillments.map((f) => {
            const nextStatus = NEXT_STATUS[f.status];
            const isUpdating = updating === f.id;
            // Only COD orders may be prepared before payment is verified.
            const awaitingPayment = f.payment_method !== "cod" && f.order_status === "pending_payment";

            return (
              <li
                key={f.id}
                className="border rounded-xl p-5 hover:border-primary-700 transition-colors"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
                  <div>
                    <OrderStatusBadge status={f.status} kind="fulfillment" />
                    <span className="ms-3 text-xs text-muted-foreground">
                      Deliver by {formatDate(f.delivery_date)}
                    </span>
                  </div>

                  {nextStatus && awaitingPayment && (
                    <span className="text-xs font-medium text-warning">
                      Awaiting payment
                    </span>
                  )}
                  {nextStatus && !awaitingPayment && (
                    <button
                      onClick={() => { void advance(f); }}
                      disabled={isUpdating}
                      className="text-xs font-medium bg-primary-700 text-white px-3 py-1 rounded-lg hover:bg-primary-800 disabled:opacity-50 transition-colors"
                    >
                      {isUpdating ? "Updating…" : `Mark ${ACTION_LABELS[nextStatus]}`}
                    </button>
                  )}
                </div>
                {f.surprise && (
                  <p className="mb-3 rounded-md bg-gold-soft px-3 py-2 text-sm font-medium text-gold-ink">
                    🤫 Surprise gift: don&apos;t call the recipient ahead unless you can&apos;t find the address, and
                    don&apos;t include a receipt or price.
                  </p>
                )}
                {rowError[f.id] && (
                  <p role="alert" className="mb-3 text-sm text-destructive">{rowError[f.id]}</p>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1 text-sm">
                  <p>
                    <span className="text-muted-foreground">Recipient: </span>
                    <span className="font-medium">{f.recipient_name}</span>
                  </p>
                  <p>
                    <span className="text-muted-foreground">Phone: </span>
                    {f.recipient_phone}
                  </p>
                  <p className="sm:col-span-2">
                    <span className="text-muted-foreground">Address: </span>
                    {f.address_line1}
                    {f.address_line2 ? `, ${f.address_line2}` : ""} · {f.city_name}
                  </p>
                  {f.landmark && (
                    <p className="sm:col-span-2">
                      <span className="text-muted-foreground">Landmark: </span>
                      {f.landmark}
                    </p>
                  )}
                  <p>
                    <span className="text-muted-foreground">Items: </span>
                    {f.item_count}
                  </p>
                  <p>
                    <span className="text-muted-foreground">Subtotal: </span>
                    {formatPKR(f.subtotal_pkr)}
                  </p>
                  {f.courier_tracking && (
                    <p className="sm:col-span-2">
                      <span className="text-muted-foreground">Tracking: </span>
                      {f.courier_tracking}
                    </p>
                  )}
                  {f.items
                    .filter((i) => i.bucket_contents && i.bucket_contents.length > 0)
                    .map((i, n) => (
                      <div key={`bucket-${n}`} className="sm:col-span-2">
                        <span className="text-muted-foreground">{i.product_name}, pack: </span>
                        {i.bucket_contents?.join(", ")}
                        {i.bucket_layout && (
                          <div className="mt-1"><BucketLayoutView layout={i.bucket_layout} name={i.product_name} /></div>
                        )}
                      </div>
                    ))}
                  {f.items.some((i) => i.greeting_message || i.note_token) && (
                    <div className="sm:col-span-2 mt-1 space-y-1">
                      <span className="text-muted-foreground">Card messages: </span>
                      {f.items
                        .filter((i) => i.greeting_message)
                        .map((i, n) => (
                          <p key={n} className="rounded-md bg-muted/60 px-2 py-1">
                            <span className="text-xs text-muted-foreground">{i.product_name}: </span>
                            <span dir="auto" className="italic">“{i.greeting_message}”</span>
                          </p>
                        ))}
                      {f.items.some((i) => i.note_token) && (
                        <p className="text-xs text-muted-foreground">Includes a voice/video note: print the card with its QR code.</p>
                      )}
                      <Link href={`/vendor/orders/${f.id}/cards`} className="inline-block text-sm text-link hover:underline">
                        Print cards
                      </Link>
                    </div>
                  )}
                  {f.received_by && (
                    <p className="sm:col-span-2">
                      <span className="text-muted-foreground">Received by: </span>
                      {f.received_by}
                    </p>
                  )}
                </div>
                {f.delivery_photo_url && (
                  // Signed, short-lived S3 link: not a configured next/image host.
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={f.delivery_photo_url}
                    alt={`Delivery photo for ${f.recipient_name}`}
                    className="mt-3 h-32 w-auto rounded-lg border object-cover"
                  />
                )}
                {PHOTO_STATUSES.has(f.status) && (
                  <div className="mt-3">
                    <DeliveryPhotoForm
                      fulfillment={f}
                      token={accessToken}
                      onDone={(updated) =>
                        setFulfillments((prev) => prev.map((x) => (x.id === updated.id ? updated : x)))
                      }
                    />
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
