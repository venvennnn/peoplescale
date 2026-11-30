"use client";

import { useCallback, useEffect, useState } from "react";

export function useLive<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => {
    return loader();
    // The caller passes the values loader closes over.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    let alive = true;
    const pull = () => {
      reload()
        .then((value) => {
          if (alive) {
            setData(value);
            setError(null);
          }
        })
        .catch((err: unknown) => {
          if (alive) setError(err instanceof Error ? err.message : "Could not reach the API");
        });
    };
    pull();
    const poll = window.setInterval(pull, 2000);
    let source: EventSource | null = null;
    try {
      source = new EventSource("/api/stream");
      source.addEventListener("unit_updated", pull);
      source.addEventListener("queue_updated", pull);
      source.addEventListener("rr_updated", pull);
    } catch {
      source = null;
    }
    return () => {
      alive = false;
      window.clearInterval(poll);
      source?.close();
    };
  }, [reload]);

  return { data, error };
}
