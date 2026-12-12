"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import SafeMarkdown from "@/components/SafeMarkdown";
import { ApiError, api, clearToken, type ChatTurn, type ToolUse } from "@/lib/api";
import { useToken } from "@/lib/useToken";

// Mirror the server's limits (backend/schemas.py) so requests are not rejected.
const MAX_MESSAGE_LENGTH = 2000;
const MAX_HISTORY_TURNS = 20;

interface Message {
  role: "user" | "assistant";
  content: string;
  tools?: ToolUse[];
  /** True when the guardrails blocked this exchange. */
  blocked?: boolean;
  /** True for local notices (errors), which are never sent to the server. */
  notice?: boolean;
  /** Which LLM produced this answer. */
  provider?: string | null;
}

const OFFLINE = "offline-demo";

/**
 * Build the history to send with the next message.
 *
 * Blocked exchanges and local notices are left out: re-sending a blocked
 * message would trip the injection filter again and block every later turn.
 */
function buildHistory(messages: Message[]): ChatTurn[] {
  const turns: ChatTurn[] = [];
  for (let i = 0; i < messages.length; i++) {
    const m = messages[i];
    const next = messages[i + 1];
    if (m.notice || m.blocked) continue;
    if (m.role === "user" && next?.blocked) continue; // the message that got blocked
    const content = m.content.trim().slice(0, MAX_MESSAGE_LENGTH);
    if (content) turns.push({ role: m.role, content });
  }
  return turns.slice(-MAX_HISTORY_TURNS);
}

export default function ChatPage() {
  // undefined while rendering on the server, then the token or null.
  const token = useToken();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  // Braces matter: an effect may only return a cleanup function, and in newer
  // browsers smooth scrollIntoView() returns a Promise.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || !token || sending) return;

    const history = buildHistory(messages);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setSending(true);
    try {
      const res = await api.chat({ message: text, conversation_history: history }, token);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          tools: res.tools_used,
          blocked: res.blocked,
          provider: res.provider,
        },
      ]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearToken(); // session expired: useToken re-renders into the login prompt
        return;
      }
      const content =
        err instanceof ApiError && err.status === 429
          ? "You are sending messages too fast. Please wait a minute and try again."
          : `Could not reach the assistant: ${err instanceof Error ? err.message : "unknown error"}`;
      setMessages((prev) => [...prev, { role: "assistant", content, notice: true }]);
    } finally {
      setSending(false);
    }
  }

  if (token === undefined) {
    return <div className="py-12 text-center">Loading...</div>;
  }

  if (!token) {
    return (
      <div className="max-w-md mx-auto px-4 py-12 text-center">
        <h1 className="text-2xl font-bold mb-2">DarPilot assistant</h1>
        <p className="text-muted-foreground mb-6">
          Log in to ask about listings, get in touch with an agent, or plan a visit.
        </p>
        <Link
          href="/login"
          className="inline-block bg-blue-600 text-white px-4 py-2 rounded font-medium hover:bg-blue-700"
        >
          Log in or create an account
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 flex flex-col h-[calc(100vh-4rem)]">
      <div className="mb-4">
        <h1 className="text-2xl font-bold">DarPilot assistant</h1>
        <p className="text-sm text-muted-foreground">
          Ask in French or English, e.g. &ldquo;Je cherche un riad à Marrakech&rdquo;. Answers cite
          listings as [id: N]. Fictional agency, synthetic data only.
        </p>
      </div>

      {messages.some((m) => m.provider === OFFLINE) && (
        <div
          role="status"
          className="mb-3 p-3 rounded text-sm bg-amber-50 text-amber-900 border border-amber-200"
        >
          <strong>Offline demo mode:</strong> no LLM provider answered, so the assistant
          cannot search listings or use tools. Set a <code>GEMINI_API_KEY</code> in{" "}
          <code>.env</code> and run <code>python scripts/check_llm.py</code> to test it.
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-4 border rounded-xl p-4" aria-live="polite">
        {messages.length === 0 && (
          <p className="text-sm text-muted-foreground">No messages yet.</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div
              className={
                "max-w-[85%] rounded-lg px-4 py-2 text-sm " +
                (m.role === "user"
                  ? "bg-blue-600 text-white"
                  : m.blocked || m.notice
                    ? "bg-amber-50 text-amber-900 border border-amber-200"
                    : "bg-gray-100 text-gray-900")
              }
            >
              {m.blocked && <div className="text-xs font-semibold mb-1">Blocked by guardrails</div>}
              {/* Only real assistant answers are Markdown; the user's own text and
                  local notices are shown exactly as typed. */}
              {m.role === "assistant" && !m.notice && !m.blocked ? (
                <SafeMarkdown text={m.content} />
              ) : (
                <div className="whitespace-pre-wrap">{m.content}</div>
              )}
              {m.tools && m.tools.length > 0 && (
                <ul className="mt-2 flex flex-wrap gap-1">
                  {m.tools.map((t, j) => (
                    <li
                      key={j}
                      title={t.error ?? "succeeded"}
                      className={
                        "text-xs font-mono rounded px-2 py-0.5 border " +
                        (t.success
                          ? "border-green-300 text-green-800 bg-green-50"
                          : "border-red-300 text-red-800 bg-red-50")
                      }
                    >
                      {t.success ? "✓" : "✗"} {t.tool}
                    </li>
                  ))}
                </ul>
              )}
              {m.provider && (
                <div className="mt-1 text-[10px] font-mono opacity-60">via {m.provider}</div>
              )}
            </div>
          </div>
        ))}
        {sending && <p className="text-sm text-muted-foreground">Assistant is thinking...</p>}
        <div ref={endRef} />
      </div>

      <form onSubmit={send} className="mt-4 flex gap-2">
        <label htmlFor="chat-input" className="sr-only">Message</label>
        <input
          id="chat-input"
          className="flex-1 border rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-600"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your message..."
          maxLength={MAX_MESSAGE_LENGTH}
          autoComplete="off"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="bg-blue-600 text-white px-4 py-2 rounded font-medium disabled:opacity-50 hover:bg-blue-700"
        >
          Send
        </button>
      </form>
    </div>
  );
}
