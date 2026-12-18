import { useCallback, useEffect, useState } from "react";

import { toApiError, type ApiError } from "../api/client";

interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: ApiError | null;
}

/**
 * Small read hook for GET screens. Pass a memoized loader (useCallback) so the
 * effect only re-runs when the request actually changes.
 */
export function useApi<T>(loader: () => Promise<T>) {
  const [state, setState] = useState<AsyncState<T>>({
    data: null,
    loading: true,
    error: null,
  });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let active = true;
    loader()
      .then((data) => {
        if (active) setState({ data, loading: false, error: null });
      })
      .catch((error: unknown) => {
        if (active) setState({ data: null, loading: false, error: toApiError(error) });
      });
    return () => {
      active = false;
    };
  }, [loader, tick]);

  const reload = useCallback(() => {
    setState((previous) => ({ ...previous, loading: true, error: null }));
    setTick((value) => value + 1);
  }, []);
  return { ...state, reload };
}
