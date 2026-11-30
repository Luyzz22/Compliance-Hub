"use client";

import { useCallback, useEffect, useMemo, useState, type SetStateAction } from "react";

/** A resource is scoped to a stable loader (including its tenant and query).
 * Changing that identity hides the previous result before children render.
 * Effect cleanup and request generations prevent late responses from winning.
 */
export function useAsyncResource<T>(loader: () => Promise<T>, initial: T) {
  const requests = useMemo(() => ({ loader, generation: 0 }), [loader]);
  const [state, setState] = useState(() => ({ loader, requests, initial, data: initial, error: null as string | null, loading: true }));
  if (state.requests !== requests) {
    setState({ loader, requests, initial, data: initial, error: null, loading: true });
  }
  const execute = useCallback(async () => {
    const request = ++requests.generation;
    try {
      const data = await loader();
      if (request === requests.generation) {
        setState((current) => current.requests === requests ? { ...current, data, error: null, loading: false } : current);
      }
    } catch (error) {
      if (request === requests.generation) {
        setState((current) => current.requests === requests ? { ...current, data: current.initial, error: error instanceof Error ? error.message : "Laden fehlgeschlagen", loading: false } : current);
      }
    }
  }, [loader, requests]);
  useEffect(() => {
    void execute();
    return () => { requests.generation += 1; };
  }, [execute, requests]);
  const reload = useCallback(async () => {
    setState((current) => current.requests === requests ? { ...current, error: null, loading: true } : current);
    await execute();
  }, [execute, requests]);
  const setData = useCallback((update: SetStateAction<T>) => {
    requests.generation += 1;
    setState((current) => current.requests === requests ? {
      ...current, loading: false, data: typeof update === "function" ? (update as (previous: T) => T)(current.data) : update,
    } : current);
  }, [requests]);
  const setError = useCallback((error: string | null) => {
    setState((current) => current.requests === requests ? { ...current, error } : current);
  }, [requests]);
  return { data: state.data, error: state.error, loading: state.loading, reload, setData, setError };

}
