"use client";

import { create } from "zustand";
import type { Bucket, BucketEdit, Editor, ServerMessage } from "@/lib/buckets";

export type Connection = "connecting" | "live" | "offline";

interface BucketState {
  bucket: Bucket | null;
  /** Edits sent but not yet acknowledged, by client_op_id. */
  pending: Map<string, BucketEdit>;
  editors: Editor[];
  cursors: Record<string, { x: number; y: number }>;
  you: string | null;
  connection: Connection;
  /** Last edit the server refused, for a toast. */
  lastReject: { id: string; detail: string } | null;
  /** Why the bucket can't be shown: the link is wrong or has expired, or the network is down. */
  loadError: "gone" | "network" | null;
  setConnection: (c: Connection) => void;
  /** Take a bucket loaded or edited over REST; a newer one from the socket is kept. */
  setBucket: (b: Bucket) => void;
  setLoadError: (e: "gone" | "network" | null) => void;
  /** An edit that could not be sent or was refused: forget it and say why. */
  fail: (opId: string, detail: string) => void;
  track: (opId: string, edit: BucketEdit) => void;
  receive: (msg: ServerMessage) => void;
  reset: () => void;
}

const initial = {
  bucket: null,
  pending: new Map<string, BucketEdit>(),
  editors: [],
  cursors: {},
  you: null,
  connection: "connecting" as Connection,
  lastReject: null,
  loadError: null as "gone" | "network" | null,
};

function without(pending: Map<string, BucketEdit>, opId: string): Map<string, BucketEdit> {
  const next = new Map(pending);
  next.delete(opId);
  return next;
}

export const useBucketStore = create<BucketState>((set, get) => ({
  ...initial,

  setConnection: (connection) => set({ connection }),
  setBucket: (bucket) => {
    const current = get().bucket;
    if (!current || current.id !== bucket.id || bucket.version >= current.version) set({ bucket, loadError: null });
  },
  setLoadError: (loadError) => set({ loadError }),
  fail: (opId, detail) => set({ pending: without(get().pending, opId), lastReject: { id: opId, detail } }),
  track: (opId, edit) => set({ pending: new Map(get().pending).set(opId, edit) }),

  receive: (msg) => {
    const { bucket } = get();
    switch (msg.type) {
      case "snapshot":
        // A (re)connect: anything still pending was lost with the old socket.
        set({ bucket: msg.bucket, you: msg.you, pending: new Map(), loadError: null });
        break;
      case "bucket":
        // Out-of-order delivery can't go backwards: versions only grow.
        if (!bucket || msg.bucket.version >= bucket.version) set({ bucket: msg.bucket });
        break;
      case "ack":
        set({ pending: without(get().pending, msg.client_op_id) });
        break;
      case "reject":
        set({
          pending: without(get().pending, msg.client_op_id),
          lastReject: { id: msg.client_op_id, detail: msg.detail },
          ...(msg.bucket ? { bucket: msg.bucket } : {}),
        });
        break;
      case "presence": {
        const ids = new Set(msg.editors.map((e) => e.id));
        const cursors = Object.fromEntries(Object.entries(get().cursors).filter(([id]) => ids.has(id)));
        set({ editors: msg.editors, cursors });
        break;
      }
      case "cursor":
        set({ cursors: { ...get().cursors, [msg.by]: { x: msg.x, y: msg.y } } });
        break;
      case "pong":
        break;
    }
  },

  reset: () => set({ ...initial, pending: new Map() }),
}));
