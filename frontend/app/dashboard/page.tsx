"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, Bot, ClipboardCheck, Loader2, LogIn } from "lucide-react";
import { ListingStatusBadge } from "@/components/ListingStatusBadge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api, type Listing } from "@/lib/api";
import { formatMad } from "@/lib/format";
import { readSession } from "@/lib/session";
import { useToken } from "@/lib/useToken";

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-md px-4 py-12 sm:px-6">{children}</div>;
}

export default function DashboardPage() {
  // undefined during server rendering, then the token or null.
  const token = useToken();
  const session = readSession(token);
  const isStaff = session?.role === "admin" || session?.role === "agent";

  const [listings, setListings] = useState<Listing[] | null>(null);
  const [pending, setPending] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token || !session || !isStaff) return;
    let cancelled = false;
    api.getListings()
      .then((data) => {
        if (cancelled) return;
        // Display filter only: agents see their own listings first. What an
        // agent may change is enforced by the server, not by this list.
        setListings(session.role === "admin" ? data : data.filter((l) => l.agent_id === session.userId));
      })
      .catch(() => !cancelled && setError("Failed to load listings"));
    if (session.role === "admin") {
      api.listApprovals("pending", token)
        .then((rows) => !cancelled && setPending(rows.length))
        .catch(() => !cancelled && setPending(null));
    }
    return () => {
      cancelled = true;
    };
    // session is derived from token; depending on token is enough.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, isStaff]);

  if (token === undefined) {
    return (
      <div className="flex justify-center py-16 text-muted-foreground">
        <Loader2 className="size-5 animate-spin" aria-label="Loading" />
      </div>
    );
  }

  if (!token || !session) {
    return (
      <Centered>
        <Card>
          <CardHeader>
            <CardTitle className="text-xl">Staff dashboard</CardTitle>
            <CardDescription>
              Log in with an agent or admin account to see your listings. Staff accounts are
              created by an administrator with <code>scripts/create_user.py</code>;
              self-registration only creates viewer accounts.
            </CardDescription>
          </CardHeader>
          <CardFooter>
            <Link href="/login" className={buttonVariants()}>
              <LogIn data-icon="inline-start" />
              Log in
            </Link>
          </CardFooter>
        </Card>
      </Centered>
    );
  }

  if (!isStaff) {
    return (
      <Centered>
        <Card>
          <CardHeader>
            <CardTitle className="text-xl">No dashboard for viewer accounts</CardTitle>
            <CardDescription>
              Viewer accounts search listings and contact an agent through the assistant.
            </CardDescription>
          </CardHeader>
          <CardFooter>
            <Link href="/chat" className={buttonVariants()}>
              <Bot data-icon="inline-start" />
              Open the assistant
            </Link>
          </CardFooter>
        </Card>
      </Centered>
    );
  }

  const isAdmin = session.role === "admin";
  const available = listings?.filter((l) => l.status === "available").length ?? 0;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6">
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
          <Badge variant="secondary" className="capitalize">{session.role}</Badge>
        </div>
        <p className="text-sm text-muted-foreground">Signed in as user #{session.userId}.</p>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertCircle />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader>
            <CardDescription>{isAdmin ? "All listings" : "Your listings"}</CardDescription>
            <CardTitle className="text-3xl">{listings?.length ?? "—"}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Available</CardDescription>
            <CardTitle className="text-3xl">{listings ? available : "—"}</CardTitle>
          </CardHeader>
        </Card>
        {isAdmin ? (
          <Card>
            <CardHeader>
              <CardDescription>Visit requests waiting</CardDescription>
              <CardTitle className="text-3xl">{pending ?? "—"}</CardTitle>
            </CardHeader>
            <CardFooter>
              <Link href="/dashboard/approvals" className={buttonVariants({ variant: "outline", size: "sm" })}>
                <ClipboardCheck data-icon="inline-start" />
                Review requests
              </Link>
            </CardFooter>
          </Card>
        ) : (
          <Card>
            <CardHeader>
              <CardDescription>Visits</CardDescription>
              <CardTitle className="text-base font-normal text-muted-foreground">
                Visits the assistant requests for your listings are approved by an admin.
              </CardTitle>
            </CardHeader>
          </Card>
        )}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{isAdmin ? "All listings" : "Your listings"}</CardTitle>
          <CardDescription>
            {isAdmin ? "Every listing in the agency." : "Listings assigned to your account."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {listings === null && !error ? (
            <div className="flex justify-center py-8 text-muted-foreground">
              <Loader2 className="size-5 animate-spin" aria-label="Loading" />
            </div>
          ) : listings && listings.length > 0 ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-14">#</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead className="hidden md:table-cell">Location</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Price</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {listings.map((l) => (
                  <TableRow key={l.id}>
                    <TableCell className="text-muted-foreground">{l.id}</TableCell>
                    <TableCell>
                      <Link href={`/listings/${l.id}`} className="font-medium hover:underline">
                        {l.title}
                      </Link>
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground md:table-cell">
                      {l.neighborhood ? `${l.neighborhood}, ${l.city}` : l.city}
                    </TableCell>
                    <TableCell><ListingStatusBadge status={l.status} /></TableCell>
                    <TableCell className="text-right font-medium">{formatMad(l.price_mad)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <p className="py-8 text-center text-sm text-muted-foreground">
              {isAdmin ? "No listings yet." : "No listings are assigned to you yet."}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
