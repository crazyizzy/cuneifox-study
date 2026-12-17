import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { usePetSleep } from "@/components/pet/usePetSleep";

const api = vi.hoisted(() => ({ fetch: vi.fn(), save: vi.fn() }));

vi.mock("@/lib/pet-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/pet-api")>();
  return { ...actual, fetchPetState: api.fetch, savePetState: api.save };
});

const SLEEP_KEY = "cuneifox.pet.sleeping";
const PENDING_KEY = "cuneifox.pet.sleeping-pending";
const AWAKE = {
  schema_version: 1,
  asleep: false,
  updated_at: "2026-12-17T00:00:00.000Z",
};
const ASLEEP = {
  schema_version: 1,
  asleep: true,
  updated_at: "2026-12-17T01:00:00.000Z",
};

beforeEach(() => {
  api.fetch.mockReset();
  api.save.mockReset();
});

describe("pet fox cross-device sleep sync", () => {
  it("adopts a server state that differs from the local cache", async () => {
    localStorage.setItem(SLEEP_KEY, "1");
    api.fetch.mockResolvedValue(AWAKE);

    const { result } = renderHook(() => usePetSleep(true));

    await waitFor(() => expect(result.current.asleep).toBe(false));
    expect(localStorage.getItem(SLEEP_KEY)).toBe("0");
    expect(api.save).not.toHaveBeenCalled();
  });

  it("toggles optimistically and confirms the write with the server", async () => {
    localStorage.setItem(SLEEP_KEY, "0");
    api.fetch.mockResolvedValue(AWAKE);
    let confirm!: (state: typeof ASLEEP) => void;
    api.save.mockReturnValue(
      new Promise<typeof ASLEEP>((resolve) => {
        confirm = resolve;
      }),
    );

    const { result } = renderHook(() => usePetSleep(true));
    await waitFor(() => expect(api.fetch).toHaveBeenCalledTimes(1));
    await act(async () => {});

    act(() => result.current.toggle());

    expect(result.current.asleep).toBe(true);
    expect(localStorage.getItem(SLEEP_KEY)).toBe("1");
    expect(localStorage.getItem(PENDING_KEY)).toBe("1");
    await waitFor(() => expect(api.save).toHaveBeenCalledWith(true));

    await act(async () => confirm(ASLEEP));
    await waitFor(() =>
      expect(localStorage.getItem(PENDING_KEY)).toBe("0"),
    );
    expect(result.current.asleep).toBe(true);
  });

  it("migrates an existing local preference when the server has no state", async () => {
    localStorage.setItem(SLEEP_KEY, "1");
    api.fetch.mockResolvedValue({
      schema_version: 1,
      asleep: false,
      updated_at: null,
    });
    api.save.mockResolvedValue(ASLEEP);

    const { result } = renderHook(() => usePetSleep(true));

    await waitFor(() => expect(api.save).toHaveBeenCalledWith(true));
    await waitFor(() =>
      expect(localStorage.getItem(PENDING_KEY)).toBe("0"),
    );
    expect(result.current.asleep).toBe(true);
    expect(localStorage.getItem(SLEEP_KEY)).toBe("1");
  });

  it("keeps an offline toggle local and marks it pending for retry", async () => {
    localStorage.setItem(SLEEP_KEY, "0");
    api.fetch.mockRejectedValue(new Error("offline"));
    api.save.mockRejectedValue(new Error("offline"));

    const { result } = renderHook(() => usePetSleep(true));
    await waitFor(() => expect(api.fetch).toHaveBeenCalledTimes(1));

    act(() => result.current.toggle());
    await waitFor(() => expect(api.save).toHaveBeenCalledWith(true));

    expect(result.current.asleep).toBe(true);
    expect(localStorage.getItem(SLEEP_KEY)).toBe("1");
    expect(localStorage.getItem(PENDING_KEY)).toBe("1");
  });

  it("refreshes from the server when the window regains focus", async () => {
    localStorage.setItem(SLEEP_KEY, "0");
    api.fetch.mockResolvedValueOnce(AWAKE).mockResolvedValueOnce(ASLEEP);

    const { result } = renderHook(() => usePetSleep(true));
    await waitFor(() => expect(api.fetch).toHaveBeenCalledTimes(1));

    act(() => {
      window.dispatchEvent(new Event("focus"));
    });

    await waitFor(() => expect(result.current.asleep).toBe(true));
    expect(api.fetch).toHaveBeenCalledTimes(2);
    expect(api.save).not.toHaveBeenCalled();
  });

  it("does not call the server while disabled", async () => {
    localStorage.setItem(SLEEP_KEY, "0");
    api.fetch.mockResolvedValue(AWAKE);

    const { result } = renderHook(() => usePetSleep(false));

    expect(api.fetch).not.toHaveBeenCalled();
    expect(result.current.asleep).toBe(false);
  });
});
