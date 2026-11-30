import { StrictMode, type ReactNode, useCallback } from "react";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useAsyncResource } from "./useAsyncResource";
import { useKeyedState } from "./useKeyedState";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
afterEach(cleanup);

describe("resource lifecycle", () => {
  it("hides the old tenant immediately and ignores its late response", async () => {
    const a = deferred<string>();
    const b = deferred<string>();
    const fetch = vi.fn((id: string) => id === "a" ? a.promise : b.promise);
    const { result, rerender } = renderHook(({ id }) => useAsyncResource(useCallback(() => fetch(id), [id]), null), { initialProps: { id: "a" } });
    expect(result.current.loading).toBe(true);
    rerender({ id: "b" });
    expect(result.current.data).toBeNull();
    await act(async () => { b.resolve("tenant-b"); });
    expect(result.current.data).toBe("tenant-b");
    await act(async () => { a.resolve("tenant-a"); });
    expect(result.current.data).toBe("tenant-b");
    expect(result.current.loading).toBe(false);
  });

  it("clears an existing result synchronously when the query changes", async () => {
    const pending = deferred<string>();
    const { result, rerender } = renderHook(({ id }) => useAsyncResource(useCallback(() => id === "a" ? Promise.resolve("old") : pending.promise, [id]), null), { initialProps: { id: "a" } });
    await waitFor(() => expect(result.current.data).toBe("old"));
    rerender({ id: "b" });
    expect(result.current.data).toBeNull();
    expect(result.current.loading).toBe(true);
    await act(async () => { pending.resolve("new"); });
  });

  it("shows retry loading, clears errors and keeps the latest overlapping response", async () => {
    const first = deferred<string>();
    const second = deferred<string>();
    const third = deferred<string>();
    const loader = vi.fn().mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise).mockReturnValueOnce(third.promise);
    const { result } = renderHook(() => useAsyncResource<string | null>(loader, null));
    await act(async () => { first.reject(new Error("offline")); });
    expect(result.current.error).toBe("offline");
    let retry!: Promise<void>;
    act(() => { retry = result.current.reload(); });
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(true);
    let newer!: Promise<void>;
    act(() => { newer = result.current.reload(); });
    await act(async () => { third.resolve("latest"); await newer; });
    await act(async () => { second.resolve("obsolete"); await retry; });
    expect(result.current.data).toBe("latest");
  });

  it("does not let a pending request overwrite a successful mutation", async () => {
    const pending = deferred<string>();
    const loader = () => pending.promise;
    const { result } = renderHook(() => useAsyncResource<string | null>(loader, null));
    act(() => result.current.setData("saved"));
    await act(async () => { pending.resolve("old server version"); });
    expect(result.current.data).toBe("saved");
    expect(result.current.loading).toBe(false);
  });

  it("ignores obsolete setters even when navigating back to the same loader", async () => {
    const a = () => Promise.resolve("a");
    const b = () => Promise.resolve("b");
    const { result, rerender } = renderHook(({ loader }) => useAsyncResource<string | null>(loader, null), { initialProps: { loader: a } });
    await waitFor(() => expect(result.current.data).toBe("a"));
    const oldSetter = result.current.setData;
    rerender({ loader: b });
    await waitFor(() => expect(result.current.data).toBe("b"));
    rerender({ loader: a });
    await waitFor(() => expect(result.current.data).toBe("a"));
    act(() => oldSetter("obsolete"));
    expect(result.current.data).toBe("a");
  });

  it("tolerates StrictMode effect replay and unmount during fetch", async () => {
    const first = deferred<string>(); const second = deferred<string>();
    const loader = vi.fn().mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const wrapper = ({ children }: { children: ReactNode }) => <StrictMode>{children}</StrictMode>;
    const { result, unmount } = renderHook(() => useAsyncResource<string | null>(loader, null), { wrapper });
    // React may replay only a root StrictMode boundary. Both schedules must work.
    const replayed = loader.mock.calls.length > 1;
    if (replayed) {
      await act(async () => { first.resolve("discarded mount"); });
      expect(result.current.data).toBeNull();
    }
    unmount();
    await act(async () => { (replayed ? second : first).resolve("unmounted"); });
    expect(result.current.data).toBeNull();
  });
});

describe("keyed drafts", () => {
  it("preserves edits until the source changes and rejects obsolete saves", () => {
    const { result, rerender } = renderHook(({ source, initial }) => useKeyedState(source, initial), { initialProps: { source: "a", initial: "server a" } });
    const oldSetter = result.current[1];
    act(() => oldSetter("edited"));
    rerender({ source: "a", initial: "ignored without a source change" });
    expect(result.current[0]).toBe("edited");
    rerender({ source: "b", initial: "server b" });
    expect(result.current[0]).toBe("server b");
    act(() => oldSetter("late save a"));
    expect(result.current[0]).toBe("server b");
  });
});
