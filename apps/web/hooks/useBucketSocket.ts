"use client";

import { useCallback, useEffect, useRef } from "react";
import { ApiError } from "@/lib/api";
import { bucketsApi, bucketSocketUrl, serverMessageSchema, type BucketEdit } from "@/lib/buckets";
import { useBucketStore } from "@/stores/bucket.store";

const PING_MS = 15_000;
const CURSOR_MS = 80;
const OFFLINE = "Check your connection and try again.";

/**
 * Keeps a shared bucket in step with the server.
 *
 * The bucket is loaded over REST straight away, so the page shows without waiting
 * for the live connection; the WebSocket then carries edits and other people's
 * changes, reconnecting with backoff. While it is down, edits go over REST instead,
 * so a network that blocks WebSockets can still build and check out.
 */
export function useBucketSocket(bucketId: string, shareToken: string, name: string) {
  const socket = useRef<WebSocket | null>(null);
  const lastCursor = useRef(0);

  useEffect(() => {
    const store = useBucketStore.getState();
    let closed = false;
    let attempt = 0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let ping: ReturnType<typeof setInterval> | undefined;

    const load = () =>
      bucketsApi
        .get(bucketId, shareToken)
        .then((bucket) => {
          if (!closed) useBucketStore.getState().setBucket(bucket);
        })
        .catch((err: unknown) => {
          if (closed || useBucketStore.getState().bucket) return;
          const gone = err instanceof ApiError && (err.status === 404 || err.status === 422);
          useBucketStore.getState().setLoadError(gone ? "gone" : "network");
        });

    const connect = () => {
      // Only the first try reads as "connecting"; while retrying it stays "offline", so the notice doesn't blink.
      if (attempt === 0) store.setConnection("connecting");
      const ws = new WebSocket(bucketSocketUrl(bucketId, shareToken, name));
      socket.current = ws;

      // A socket from an earlier mount (React strict mode, a reconnect) can still
      // fire events; only the current one may touch shared state.
      const current = () => !closed && socket.current === ws;

      ws.onopen = () => {
        if (!current()) return;
        attempt = 0;
        store.setConnection("live");
        ping = setInterval(() => ws.send(JSON.stringify({ type: "ping" })), PING_MS);
      };
      ws.onmessage = (event: MessageEvent<string>) => {
        if (!current()) return;
        const parsed = serverMessageSchema.safeParse(JSON.parse(event.data));
        if (parsed.success) useBucketStore.getState().receive(parsed.data);
      };
      ws.onclose = (event) => {
        if (!current()) return;
        clearInterval(ping);
        socket.current = null;
        store.setConnection("offline");
        // 4404: wrong link or expired bucket; 4429: too many editors. Retrying won't help.
        if (event.code === 4404) useBucketStore.getState().setLoadError("gone");
        if (event.code === 4404 || event.code === 4429) return;
        attempt += 1;
        retry = setTimeout(() => {
          // Whatever changed while the socket was away, and a second go at a first load that failed.
          void load();
          connect();
        }, Math.min(10_000, 500 * 2 ** attempt));
      };
    };

    void load();
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      clearInterval(ping);
      socket.current?.close();
      useBucketStore.getState().reset();
    };
  }, [bucketId, shareToken, name]);

  /** Send an edit: over the socket when it is open, else over REST. A refusal or a dead network ends up in `lastReject`. */
  const send = useCallback(
    (edit: BucketEdit): void => {
      const opId = crypto.randomUUID();
      const store = useBucketStore.getState();
      store.track(opId, edit);
      const ws = socket.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "edit", client_op_id: opId, edit }));
        return;
      }
      bucketsApi
        .edit(bucketId, shareToken, edit)
        .then((bucket) => {
          const st = useBucketStore.getState();
          st.setBucket(bucket);
          st.receive({ type: "ack", client_op_id: opId, version: bucket.version });
        })
        .catch((err: unknown) => {
          useBucketStore.getState().fail(opId, err instanceof ApiError ? err.detail : OFFLINE);
          // A refusal usually means someone else changed it first: show what is there now.
          if (err instanceof ApiError) {
            void bucketsApi.get(bucketId, shareToken).then((b) => useBucketStore.getState().setBucket(b), () => undefined);
          }
        });
    },
    [bucketId, shareToken],
  );

  const sendCursor = useCallback((x: number, y: number) => {
    const now = Date.now();
    const ws = socket.current;
    if (!ws || ws.readyState !== WebSocket.OPEN || now - lastCursor.current < CURSOR_MS) return;
    lastCursor.current = now;
    ws.send(JSON.stringify({ type: "cursor", x, y }));
  }, []);

  return { send, sendCursor };
}
