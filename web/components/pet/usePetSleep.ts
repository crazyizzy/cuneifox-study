"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useSyncExternalStore,
} from "react";

import {
  fetchPetState,
  petStateTimestamp,
  savePetState,
  type PetState,
} from "@/lib/pet-api";
import { browserStorage } from "@/shared/storage";

/** Immediate cache + offline fallback (the original, pre-sync key). */
export const PET_FOX_SLEEP_STORAGE_KEY = "cuneifox.pet.sleeping";

/**
 * Set while an optimistic toggle has not been confirmed by the server. It
 * survives reloads so a toggle made offline is pushed on the next sync.
 */
const PET_FOX_PENDING_STORAGE_KEY = "cuneifox.pet.sleeping-pending";

const PET_FOX_SLEEP_EVENT = "cuneifox:pet-sleep";
const PET_SYNC_INTERVAL_MS = 15_000;

// Used only when the browser refuses localStorage: the pet still toggles for
// this page view instead of freezing awake. A missing key is not a fallback
// case while storage works, so clearing site data or adopting server state
// always wins over these stale in-memory copies.
let memoryAsleep = false;
let memoryPending = false;
let memoryHasPreference = false;
let memoryFallback = false;

function readAsleep(): boolean {
  const stored = browserStorage.readRaw("local", PET_FOX_SLEEP_STORAGE_KEY);
  if (stored === null) return memoryFallback ? memoryAsleep : false;
  return stored === "1";
}

function hasLocalPreference(): boolean {
  return (
    browserStorage.readRaw("local", PET_FOX_SLEEP_STORAGE_KEY) !== null ||
    (memoryFallback && memoryHasPreference)
  );
}

function readPending(): boolean {
  const stored = browserStorage.readRaw("local", PET_FOX_PENDING_STORAGE_KEY);
  if (stored === null) return memoryFallback ? memoryPending : false;
  return stored === "1";
}

function setPending(pending: boolean): void {
  memoryPending = pending;
  const written = browserStorage.writeRaw(
    "local",
    PET_FOX_PENDING_STORAGE_KEY,
    pending ? "1" : "0",
  );
  if (!written) memoryFallback = true;
}

function cacheAsleep(asleep: boolean): void {
  memoryAsleep = asleep;
  memoryHasPreference = true;
  const written = browserStorage.writeRaw(
    "local",
    PET_FOX_SLEEP_STORAGE_KEY,
    asleep ? "1" : "0",
  );
  if (!written) memoryFallback = true;
  window.dispatchEvent(new Event(PET_FOX_SLEEP_EVENT));
}

function subscribe(onChange: () => void): () => void {
  // Same-tab writes notify through the custom event; other tabs arrive as
  // storage events. The mounted effect separately watches those to avoid a
  // stale in-flight write overwriting a sibling tab's newer choice.
  const onStorage = (event: StorageEvent) => {
    if (
      event.key === PET_FOX_SLEEP_STORAGE_KEY ||
      event.key === PET_FOX_PENDING_STORAGE_KEY
    ) {
      onChange();
    }
  };
  window.addEventListener(PET_FOX_SLEEP_EVENT, onChange);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(PET_FOX_SLEEP_EVENT, onChange);
    window.removeEventListener("storage", onStorage);
  };
}

export interface PetSleep {
  asleep: boolean;
  toggle: () => void;
}

/**
 * Sleep/wake state for the pet fox with cross-device sync.
 *
 * localStorage stays the instant paint/offline source. The server copy is
 * refreshed on mount, on focus, when the tab becomes visible, on reconnect
 * and every 15 s while visible. Toggling is optimistic: the local cache
 * updates immediately and a PUT follows; failures leave a pending marker that
 * the next sync retries. A first sync against a server with no preference
 * migrates an existing browser-local choice. A local toggle or a sibling
 * tab's write invalidates older in-flight responses so they cannot flicker
 * the pet back.
 */
export function usePetSleep(enabled: boolean): PetSleep {
  // Server and first client paint use the awake snapshot; the stored state
  // arrives right after hydration, so SSR and the client agree on markup.
  const asleep = useSyncExternalStore(subscribe, readAsleep, () => false);

  // Bumped by this tab's toggle and by another tab's storage writes; an async
  // response only applies while it still matches.
  const revisionRef = useRef(0);
  // Latest server updated_at adopted, in ms; older responses are dropped.
  const serverStampRef = useRef(0);
  // Revision whose write is currently queued/in flight, for retry/race guards.
  const queuedRevisionRef = useRef(-1);
  const writeQueueRef = useRef<Promise<void>>(Promise.resolve());
  const fetchSeqRef = useRef(0);
  const fetchAbortRef = useRef<AbortController | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      fetchAbortRef.current?.abort();
    };
  }, []);

  // Another tab wrote the shared cache: this tab's in-flight write belongs to
  // an older revision and must not clear the pending marker or overwrite it.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (
        event.key === PET_FOX_SLEEP_STORAGE_KEY ||
        event.key === PET_FOX_PENDING_STORAGE_KEY
      ) {
        revisionRef.current += 1;
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const queueWrite = useCallback((asleepValue: boolean, revision: number) => {
    // A write for this revision is already queued; focus/poll retries should
    // not pile up duplicate PUTs behind it.
    if (queuedRevisionRef.current === revision) return;
    queuedRevisionRef.current = revision;

    writeQueueRef.current = writeQueueRef.current
      .then(async () => {
        // A newer toggle (or a sibling tab) superseded this write; skip it.
        if (!mountedRef.current || revision !== revisionRef.current) return;
        try {
          const state = await savePetState(asleepValue);
          if (!mountedRef.current || revision !== revisionRef.current) return;
          const stamp = petStateTimestamp(state);
          if (stamp > 0 && stamp < serverStampRef.current) {
            // Another device wrote later; keep its newer state, but our write
            // did reach the server so no retry is needed.
            setPending(false);
            return;
          }
          if (stamp > 0) serverStampRef.current = stamp;
          setPending(false);
          if (readAsleep() !== state.asleep) cacheAsleep(state.asleep);
        } catch {
          // Offline or server error: keep the optimistic local state and the
          // pending marker; the next sync retries this revision.
        }
      })
      .catch(() => {
        /* keep the queue usable after any unexpected failure */
      })
      .finally(() => {
        if (queuedRevisionRef.current === revision) {
          queuedRevisionRef.current = -1;
        }
      });
  }, []);

  const syncNow = useCallback(() => {
    if (!mountedRef.current) return;
    if (typeof document !== "undefined" && document.visibilityState === "hidden") {
      return;
    }

    // A local change has not reached the server yet: retry that, not a read
    // that could overwrite it.
    if (readPending()) {
      queueWrite(readAsleep(), revisionRef.current);
      return;
    }

    const revision = revisionRef.current;
    const seq = ++fetchSeqRef.current;
    fetchAbortRef.current?.abort();
    const controller = new AbortController();
    fetchAbortRef.current = controller;

    void (async () => {
      let state: PetState;
      try {
        state = await fetchPetState({ signal: controller.signal });
      } catch {
        return;
      } finally {
        if (fetchAbortRef.current === controller) {
          fetchAbortRef.current = null;
        }
      }
      if (!mountedRef.current || seq !== fetchSeqRef.current) return;
      if (revision !== revisionRef.current || readPending()) return;

      const stamp = petStateTimestamp(state);
      if (stamp > 0 && stamp < serverStampRef.current) return;

      if (state.updated_at === null) {
        // No server preference yet: migrate an existing local choice once.
        if (hasLocalPreference()) {
          setPending(true);
          queueWrite(readAsleep(), revisionRef.current);
        }
        return;
      }

      if (stamp > 0) serverStampRef.current = stamp;
      if (readAsleep() !== state.asleep) cacheAsleep(state.asleep);
    })();
  }, [queueWrite]);

  useEffect(() => {
    if (!enabled) return;

    const refresh = () => syncNow();
    const onVisibility = () => {
      if (document.visibilityState === "hidden") {
        fetchAbortRef.current?.abort();
        return;
      }
      refresh();
    };

    refresh();
    window.addEventListener("focus", refresh);
    window.addEventListener("online", refresh);
    document.addEventListener("visibilitychange", onVisibility);
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "hidden") refresh();
    }, PET_SYNC_INTERVAL_MS);

    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("online", refresh);
      document.removeEventListener("visibilitychange", onVisibility);
      fetchAbortRef.current?.abort();
      fetchSeqRef.current += 1;
    };
  }, [enabled, syncNow]);

  const toggle = useCallback(() => {
    const next = !readAsleep();
    revisionRef.current += 1;
    const revision = revisionRef.current;
    setPending(true);
    cacheAsleep(next);
    queueWrite(next, revision);
  }, [queueWrite]);

  return { asleep, toggle };
}
