export interface Session {
  userId: number;
  role: "admin" | "agent" | "viewer" | string;
}

/**
 * Read the user id and role from the login token, to choose what to SHOW.
 *
 * The signature is not checked here (the browser does not have the key), so
 * this is never a security decision: the server checks the token and the
 * role on every request, and refuses what the role does not allow.
 */
export function readSession(token: string | null | undefined): Session | null {
  if (!token) return null;
  try {
    const payload = token.split(".")[1];
    if (!payload) return null;
    const json = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/")));
    const userId = Number(json.sub);
    if (!Number.isInteger(userId) || typeof json.role !== "string") return null;
    return { userId, role: json.role };
  } catch {
    return null;
  }
}
