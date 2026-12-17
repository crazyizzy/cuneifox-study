import { requestJson } from "@/shared/api/client";

/**
 * Cross-device pet-fox state client (`/api/cuneifox/pet`).
 *
 * The server stores one boolean and the time it last changed. `updated_at` is
 * null until the first write, which lets a browser tell "no server preference
 * yet" apart from "the server says awake" and migrate a local choice once.
 */

export const PET_API_PATH = "/api/cuneifox/pet";

export interface PetState {
  schema_version: number;
  asleep: boolean;
  updated_at: string | null;
}

interface PetRequestOptions {
  signal?: AbortSignal;
}

/** Validate a response instead of trusting the cast. */
export function parsePetState(value: unknown): PetState | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  if (typeof record.asleep !== "boolean") return null;
  const updatedAt = record.updated_at;
  if (updatedAt !== null && typeof updatedAt !== "string") return null;
  const schemaVersion = record.schema_version;
  return {
    schema_version:
      typeof schemaVersion === "number" && Number.isFinite(schemaVersion)
        ? schemaVersion
        : 1,
    asleep: record.asleep,
    updated_at: updatedAt,
  };
}

/** Parse a server timestamp for ordering; unusable values sort first. */
export function petStateTimestamp(
  state: Pick<PetState, "updated_at">,
): number {
  if (!state.updated_at) return 0;
  const parsed = Date.parse(state.updated_at);
  return Number.isFinite(parsed) ? parsed : 0;
}

async function requestPetState(
  init: RequestInit,
): Promise<PetState> {
  const payload = await requestJson<unknown>(PET_API_PATH, {
    cache: "no-store",
    skipAuthRedirect: true,
    ...init,
  });
  const state = parsePetState(payload);
  if (!state) {
    throw new Error("The server returned an invalid pet state response");
  }
  return state;
}

export function fetchPetState(
  options: PetRequestOptions = {},
): Promise<PetState> {
  return requestPetState({ signal: options.signal });
}

export function savePetState(
  asleep: boolean,
  options: PetRequestOptions = {},
): Promise<PetState> {
  return requestPetState({
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ asleep }),
    signal: options.signal,
  });
}
