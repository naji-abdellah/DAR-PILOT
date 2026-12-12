export interface Listing {
  id: number;
  title: string;
  description: string;
  price_mad: number;
  city: string;
  neighborhood: string;
  property_type: string;
  status: string;
  agent_id: number | null;
  created_at: string;
}

export interface Lead {
  id: number;
  name: string;
  phone: string | null;
  email: string;
  message: string;
  listing_id: number | null;
  status: string;
  created_at: string;
}

export interface Visit {
  id: number;
  lead_id: number;
  listing_id: number;
  scheduled_at: string;
  status: string;
  notes: string;
  created_at: string;
}

export type ApprovalStatus = "pending" | "approved" | "rejected";

/** A visit the assistant asked to book, waiting for an admin (M11.1). */
export interface VisitApproval {
  id: number;
  requested_by: number;
  lead_id: number;
  listing_id: number;
  scheduled_at: string;
  /** Written by the model: show as plain text only. */
  notes: string | null;
  status: ApprovalStatus;
  visit_id: number | null;
  decided_by: number | null;
  decided_at: string | null;
  created_at: string;
}

export interface ApprovalDecision {
  approval_id: number;
  status: ApprovalStatus;
  visit_id?: number;
}

export interface User {
  id: number;
  username: string;
  email: string;
  role: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ToolUse {
  tool: string;
  success: boolean;
  error: string | null;
}

export interface ChatResponse {
  answer: string;
  blocked: boolean;
  tools_used: ToolUse[];
  iterations: number;
  /** Which LLM answered: "gemini", "openrouter", "offline-demo"; null if blocked. */
  provider: string | null;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** An HTTP error from the API, carrying the status code (401, 429, ...). */
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

/** Turn FastAPI's `{"detail": ...}` error body into a readable message. */
function errorMessage(body: string, status: number): string {
  try {
    const detail = JSON.parse(body)?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  } catch {
    // not JSON: fall through
  }
  return body || `Request failed with status ${status}`;
}

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    ...opts,
    // Merged last, so passing an Authorization header keeps the JSON content type.
    headers: { "Content-Type": "application/json", ...opts?.headers },
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new ApiError(res.status, errorMessage(body, res.status));
  }
  return (await res.json()) as T;
}

export const api = {
  getListings: () => request<Listing[]>("/listings"),
  getListing: (id: number) => request<Listing>(`/listings/${id}`),
  createLead: (body: {
    name: string;
    phone?: string | null;
    email: string;
    message?: string;
    listing_id?: number | null;
    status?: string;
  }) => request<Lead>("/leads", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  createListing: (body: {
    title: string;
    description?: string;
    price_mad: number;
    city: string;
    neighborhood?: string;
    property_type: string;
    status?: string;
    agent_id?: number | null;
  }, token: string) => request<Listing>("/listings", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  }),
  getLead: (id: number, token: string) => request<Lead>(`/leads/${id}`, {
    headers: { Authorization: `Bearer ${token}` },
  }),
  getLeadsForListing: (listingId: number, token: string) => request<Lead[]>(`/leads/listing/${listingId}`, {
    headers: { Authorization: `Bearer ${token}` },
  }),
  chat: (
    body: { message: string; conversation_history: ChatTurn[] },
    token: string,
  ) => request<ChatResponse>("/agent/chat", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  }),
  listApprovals: (status: ApprovalStatus, token: string) =>
    request<VisitApproval[]>(`/admin/approvals?status=${status}`, {
      headers: { Authorization: `Bearer ${token}` },
    }),
  decideApproval: (id: number, decision: "approve" | "reject", token: string) =>
    request<ApprovalDecision>(`/admin/approvals/${id}/${decision}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    }),
  login: (username: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  register: (body: {
    username: string;
    email: string;
    password: string;
    role?: string;
  }) => request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify(body),
  }),
};

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("darpilot_token");
}

export function setToken(token: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem("darpilot_token", token);
  notifyTokenChange();
}

export function clearToken() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("darpilot_token");
  notifyTokenChange();
}

// ── Token change subscription (used by useToken via useSyncExternalStore) ──

const tokenListeners = new Set<() => void>();

function notifyTokenChange() {
  tokenListeners.forEach((listener) => listener());
}

/** Call ``listener`` when the token changes, in this tab or another one. */
export function subscribeToToken(listener: () => void): () => void {
  tokenListeners.add(listener);
  window.addEventListener("storage", listener); // login/logout in other tabs
  return () => {
    tokenListeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}


