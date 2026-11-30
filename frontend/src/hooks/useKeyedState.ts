"use client";

import { useCallback, useState, type Dispatch, type SetStateAction } from "react";

/** Reset a local draft when its source changes, before committing stale UI.
 * Setters from an obsolete identity cannot write into the new draft.
 */
export function useKeyedState<T>(key: unknown, initial: T): [T, Dispatch<SetStateAction<T>>] {
  const [record, setRecord] = useState(() => ({ key, value: initial, identity: {} }));
  let current = record;
  if (!Object.is(record.key, key)) {
    current = { key, value: initial, identity: {} };
    setRecord(current);
  }
  const identity = current.identity;
  const setValue = useCallback((update: SetStateAction<T>) => {
    setRecord((previous) => previous.identity === identity ? {
      ...previous,
      value: typeof update === "function" ? (update as (value: T) => T)(previous.value) : update,
    } : previous);
  }, [identity]);
  return [current.value, setValue];
}
