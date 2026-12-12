"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bot,
  Check,
  Clock,
  Loader2,
  SendHorizontal,
  ShieldAlert,
  User,
  X,
} from "lucide-react";
import SafeMarkdown from "@/components/SafeMarkdown";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, api, clearToken, type ChatTurn, type ToolUse } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import { cn } from "@/lib/utils";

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

const EXAMPLES = [
  "Je cherche un riad à Marrakech",
  "Show me villas in Casablanca under 3,000,000 MAD",
  "I'd like an agent to contact me about an apartment in Maarif",
];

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

/** A visit request filed for staff approval (M11.1) is not a failure. */
function awaitsApproval(tool: ToolUse): boolean {
  return !tool.success && (tool.error ?? "").startsWith("HUMAN_APPROVAL_REQUIRED");
}

function ToolBadge({ tool }: { tool: ToolUse }) {
  const pending = awaitsApproval(tool);
  const Icon = tool.success ? Check : pending ? Clock : X;
  return (
    <Badge
      variant="outline"
      title={tool.error ?? "succeeded"}
      className={cn(
        "font-mono",
        tool.success && "border-emerald-600/30 text-emerald-700 dark:text-emerald-400",
        pending && "border-amber-500/40 text-amber-700 dark:text-amber-400",
        !tool.success && !pending && "border-destructive/30 text-destructive",
      )}
    >
      <Icon data-icon="inline-start" />
      {tool.tool}
      {pending && " · awaiting approval"}
    </Badge>
  );
}

function Avatar({ role }: { role: Message["role"] }) {
  const Icon = role === "user" ? User : Bot;
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-7 shrink-0 items-center justify-center rounded-full border",
        role === "assistant" && "bg-primary text-primary-foreground",
      )}
    >
      <Icon className="size-4" />
    </span>
  );
}

function MessageBubble({ m }: { m: Message }) {
  const isUser = m.role === "user";
  const warning = m.blocked || m.notice;
  return (
    <div className={cn("flex gap-2", isUser && "flex-row-reverse")}>
      <Avatar role={m.role} />
      <div className={cn("flex max-w-[85%] flex-col gap-1.5", isUser && "items-end")}>
        <div
          className={cn(
            "rounded-2xl px-3.5 py-2 text-sm",
            isUser && "rounded-tr-sm bg-primary text-primary-foreground",
            !isUser && !warning && "rounded-tl-sm bg-muted",
            warning && "rounded-tl-sm border border-amber-500/40 bg-amber-500/10",
          )}
        >
          {m.blocked && (
            <div className="mb-1 flex items-center gap-1 text-xs font-semibold">
              <ShieldAlert className="size-3.5" aria-hidden />
              Blocked by guardrails
            </div>
          )}
          {/* Only real assistant answers are Markdown (rendered safely: no HTML,
              no clickable links). The user's own text and local notices are
              shown exactly as typed. */}
          {m.role === "assistant" && !warning ? (
            <SafeMarkdown text={m.content} />
          ) : (
            <div className="whitespace-pre-wrap">{m.content}</div>
          )}
        </div>
        {m.tools && m.tools.length > 0 && (
          <ul className="flex flex-wrap gap-1" aria-label="Tools used">
            {m.tools.map((t, j) => (
              <li key={j}>
                <ToolBadge tool={t} />
              </li>
            ))}
          </ul>
        )}
        {m.provider && (
          <span className="font-mono text-[10px] text-muted-foreground">via {m.provider}</span>
        )}
      </div>
    </div>
  );
}

export default function ChatPage() {
  // undefined while rendering on the server, then the token or null.
  const token = useToken();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);

  // Braces matter: an effect may only return a cleanup function, and in newer
  // browsers smooth scrollIntoView() returns a Promise.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, sending]);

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

  // Enter sends, Shift+Enter adds a new line.
  function onKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      formRef.current?.requestSubmit();
    }
  }

  if (token === undefined) {
    return (
      <div className="flex justify-center py-16 text-muted-foreground">
        <Loader2 className="size-5 animate-spin" aria-label="Loading" />
      </div>
    );
  }

  if (!token) {
    return (
      <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
        <Card className="items-center text-center">
          <CardHeader className="w-full items-center">
            <span className="flex size-10 items-center justify-center rounded-full bg-primary text-primary-foreground">
              <Bot className="size-5" aria-hidden />
            </span>
            <CardTitle className="text-xl">DarPilot assistant</CardTitle>
            <CardDescription>
              Log in to ask about listings, get in touch with an agent, or plan a visit.
            </CardDescription>
          </CardHeader>
          <CardFooter className="w-full justify-center">
            <Link href="/login" className={buttonVariants({ size: "lg" })}>
              Log in or create an account
            </Link>
          </CardFooter>
        </Card>
      </div>
    );
  }

  const offline = messages.some((m) => m.provider === OFFLINE);

  return (
    <div className="mx-auto flex h-[calc(100dvh-3.5rem)] max-w-3xl flex-col gap-3 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">DarPilot assistant</h1>
        <p className="text-sm text-muted-foreground">
          Ask in French or English. Answers cite listings as [id: N]. Fictional agency,
          synthetic data only.
        </p>
      </div>

      {offline && (
        <Alert>
          <AlertTriangle />
          <AlertTitle>Offline demo mode</AlertTitle>
          <AlertDescription>
            No LLM provider answered, so the assistant cannot search listings or use tools. Set
            a <code>GEMINI_API_KEY</code> in <code>.env</code> and run{" "}
            <code>python scripts/check_llm.py</code> to test it.
          </AlertDescription>
        </Alert>
      )}

      <Card className="min-h-0 flex-1 py-0">
        <CardContent
          className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto py-4"
          aria-live="polite"
        >
          {messages.length === 0 && (
            <div className="m-auto flex max-w-sm flex-col items-center gap-3 text-center">
              <Bot className="size-8 text-muted-foreground" aria-hidden />
              <p className="text-sm text-muted-foreground">
                Start with one of these, or type your own question.
              </p>
              <div className="flex flex-col gap-2">
                {EXAMPLES.map((example) => (
                  <Button
                    key={example}
                    variant="outline"
                    className="h-auto py-1.5 whitespace-normal"
                    onClick={() => setInput(example)}
                  >
                    {example}
                  </Button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <MessageBubble key={i} m={m} />
          ))}
          {sending && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Avatar role="assistant" />
              <Loader2 className="size-4 animate-spin" aria-hidden />
              Assistant is thinking...
            </div>
          )}
          <div ref={endRef} />
        </CardContent>
      </Card>

      <form ref={formRef} onSubmit={send} className="flex items-end gap-2">
        <label htmlFor="chat-input" className="sr-only">Message</label>
        <Textarea
          id="chat-input"
          className="max-h-40 min-h-10 resize-none"
          rows={1}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Type your message... (Enter to send, Shift+Enter for a new line)"
          maxLength={MAX_MESSAGE_LENGTH}
          autoComplete="off"
        />
        <Button
          type="submit"
          size="icon-lg"
          disabled={sending || !input.trim()}
          aria-label="Send message"
        >
          <SendHorizontal />
        </Button>
      </form>
    </div>
  );
}
