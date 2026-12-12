"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, setToken } from "@/lib/api";

type Mode = "login" | "register";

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

  const isLogin = mode === "login";

  return (
    <div className="mx-auto flex max-w-md flex-col gap-4 px-4 py-12 sm:px-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">{isLogin ? "Log in" : "Create an account"}</CardTitle>
          <CardDescription>
            {isLogin
              ? "Log in to chat with the DarPilot assistant."
              : "New accounts can search listings and contact an agent through the assistant."}
          </CardDescription>
        </CardHeader>

        <form onSubmit={handleSubmit}>
          <CardContent className="flex flex-col gap-4">
            {error && (
              <Alert variant="destructive">
                <AlertCircle />
                {/* Shown as text: React escapes it, so a server message cannot inject HTML. */}
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <div className="flex flex-col gap-2">
              <Label htmlFor="username">Username</Label>
              <Input
                id="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                maxLength={50}
                required
              />
            </div>

            {!isLogin && (
              <div className="flex flex-col gap-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  required
                />
              </div>
            )}

            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={isLogin ? "current-password" : "new-password"}
                minLength={isLogin ? undefined : 8}
                maxLength={128}
                required
              />
              {!isLogin && (
                <p className="text-xs text-muted-foreground">At least 8 characters.</p>
              )}
            </div>
          </CardContent>

          <CardFooter className="mt-6 flex flex-col gap-3">
            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              {loading && <Loader2 className="animate-spin" data-icon="inline-start" />}
              {loading ? "Please wait..." : isLogin ? "Log in" : "Create account"}
            </Button>
            <p className="text-sm text-muted-foreground">
              {isLogin ? "No account yet? " : "Already have an account? "}
              <Button
                type="button"
                variant="link"
                className="h-auto p-0"
                onClick={() => {
                  setMode(isLogin ? "register" : "login");
                  setError(null);
                }}
              >
                {isLogin ? "Create one" : "Log in"}
              </Button>
            </p>
          </CardFooter>
        </form>
      </Card>

      <p className="text-center text-xs text-muted-foreground">
        Agent and admin accounts are created by an administrator. Or just{" "}
        <Link href="/listings" className="underline underline-offset-4 hover:text-foreground">
          browse listings
        </Link>
        .
      </p>
    </div>
  );
}
