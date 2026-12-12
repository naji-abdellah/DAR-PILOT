"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, setToken } from "@/lib/api";

type Mode = "login" | "register";

const inputClass =
  "w-full border rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-600";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (mode === "register") {
        // The server always creates a viewer account here; staff accounts
        // are created by an administrator (scripts/create_user.py).
        await api.register({ username, email, password });
      }
      const { access_token } = await api.login(username, password);
      setToken(access_token); // the navbar updates via useToken
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setLoading(false);
    }
  }

  return (
    <div className="max-w-md mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <h1 className="text-2xl font-bold mb-2">
        {mode === "login" ? "Log in" : "Create an account"}
      </h1>
      <p className="text-sm text-muted-foreground mb-6">
        {mode === "login"
          ? "Log in to chat with the DarPilot assistant."
          : "New accounts can search listings and contact an agent through the assistant."}
      </p>

      {error && (
        <div
          role="alert"
          className="mb-4 p-3 rounded bg-red-50 text-red-700 text-sm border border-red-100"
        >
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="username" className="block text-sm font-medium mb-1">Username</label>
          <input
            id="username"
            className={inputClass}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            maxLength={50}
            required
          />
        </div>
        {mode === "register" && (
          <div>
            <label htmlFor="email" className="block text-sm font-medium mb-1">Email</label>
            <input
              id="email"
              type="email"
              className={inputClass}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </div>
        )}
        <div>
          <label htmlFor="password" className="block text-sm font-medium mb-1">Password</label>
          <input
            id="password"
            type="password"
            className={inputClass}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "register" ? 8 : undefined}
            maxLength={128}
            required
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="w-full bg-blue-600 text-white px-4 py-2 rounded font-medium disabled:opacity-50 hover:bg-blue-700 transition-colors"
        >
          {loading ? "Please wait..." : mode === "login" ? "Log in" : "Create account"}
        </button>
      </form>

      <p className="mt-6 text-sm text-muted-foreground">
        {mode === "login" ? "No account yet? " : "Already have an account? "}
        <button
          type="button"
          onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(null); }}
          className="font-medium text-blue-600 hover:underline"
        >
          {mode === "login" ? "Create one" : "Log in"}
        </button>
      </p>
      <p className="mt-2 text-xs text-muted-foreground">
        Agent and admin accounts are created by an administrator. Or just{" "}
        <Link href="/listings" className="hover:underline">browse listings</Link>.
      </p>
    </div>
  );
}
