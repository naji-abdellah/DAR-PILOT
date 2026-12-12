import { useSyncExternalStore } from "react";
import { getToken, subscribeToToken } from "./api";

/**
 * The current login token, kept in sync with localStorage.
 *
 * Returns ``undefined`` during server rendering and hydration (the token is
 * not known there), then the token or ``null``. Using useSyncExternalStore
 * keeps server and client HTML consistent and re-renders on login/logout.
 */
export function useToken(): string | null | undefined {
  return useSyncExternalStore(subscribeToToken, getToken, () => undefined);
}
