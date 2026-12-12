"use client";

import Link from "next/link";
import { useState } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";

// Same limits as the server (backend/services.py), so the browser stops an
// oversized value before the request. The server still checks.
const LIMITS = { name: 100, email: 255, phone: 20, message: 2000 };

const EMPTY = { name: "", phone: "", email: "", message: "" };

export default function LeadForm({ defaultListingId }: { defaultListingId?: number }) {
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const set = (field: keyof typeof EMPTY) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setForm({ ...form, [field]: e.target.value });

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await api.createLead({
        name: form.name,
        phone: form.phone || undefined,
        email: form.email,
        message: form.message,
        listing_id: defaultListingId,
        status: "new", // the server forces "new" anyway
      });
      setSuccess(true);
      setForm(EMPTY);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setLoading(false);
    }
  }

  if (success) {
    return (
      <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
        <Card className="items-center text-center">
          <CardHeader className="w-full items-center">
            <CheckCircle2 className="size-10 text-emerald-600" aria-hidden />
            <CardTitle className="text-xl">Message sent</CardTitle>
            <CardDescription>An agent will get back to you shortly.</CardDescription>
          </CardHeader>
          <CardFooter className="w-full justify-center gap-2">
            <Link href="/listings" className={buttonVariants({ variant: "outline" })}>
              Browse listings
            </Link>
            <Button variant="ghost" onClick={() => setSuccess(false)}>
              Send another
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Contact an agent</CardTitle>
          <CardDescription>
            {defaultListingId
              ? `About listing #${defaultListingId}. An agent will reply by email or phone.`
              : "Tell us what you are looking for. An agent will reply by email or phone."}
          </CardDescription>
        </CardHeader>

        <form onSubmit={handleSubmit}>
          <CardContent className="flex flex-col gap-4">
            {error && (
              <Alert variant="destructive">
                <AlertCircle />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <div className="flex flex-col gap-2">
              <Label htmlFor="name">Full name</Label>
              <Input id="name" value={form.name} onChange={set("name")} autoComplete="name"
                     placeholder="Youssef Benali" maxLength={LIMITS.name} required />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" value={form.email} onChange={set("email")}
                     autoComplete="email" placeholder="youssef@example.com"
                     maxLength={LIMITS.email} required />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="phone">
                Phone <span className="font-normal text-muted-foreground">(optional)</span>
              </Label>
              <Input id="phone" type="tel" value={form.phone} onChange={set("phone")}
                     autoComplete="tel" placeholder="0612345678" maxLength={LIMITS.phone} />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="message">Message</Label>
              <Textarea id="message" value={form.message} onChange={set("message")} rows={4}
                        placeholder="I am interested in this listing..."
                        maxLength={LIMITS.message} />
              <p className="text-right text-xs text-muted-foreground">
                {form.message.length}/{LIMITS.message}
              </p>
            </div>
          </CardContent>

          <CardFooter className="mt-2">
            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              {loading && <Loader2 className="animate-spin" data-icon="inline-start" />}
              {loading ? "Sending..." : "Send message"}
            </Button>
          </CardFooter>
        </form>
      </Card>
    </div>
  );
}
