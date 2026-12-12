"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, Check, CheckCircle2, Loader2, ShieldAlert, X } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError, api, clearToken, type ApprovalStatus, type VisitApproval } from "@/lib/api";
import { readSession } from "@/lib/session";
import { useToken } from "@/lib/useToken";
import { cn } from "@/lib/utils";

type Decision = "approve" | "reject";

const TABS: { value: ApprovalStatus; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

/** "2027-01-15T10:00:00" -> "2027-01-15 10:00:00". The value is shown as
 *  text: it came from the model, so it is not parsed or trusted as a date. */
function showTime(value: string): string {
  return value.replace("T", " ");
}

function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Only admins can review visit requests.";
    if (err.status === 409) return "This request was already decided (perhaps by another admin). The list is refreshed.";
    return err.message;
  }
  return err instanceof Error ? err.message : "Something went wrong";
}

export default function ApprovalsPage() {
  const token = useToken();
  const session = readSession(token);
  const isAdmin = session?.role === "admin";
  const [tab, setTab] = useState<ApprovalStatus>("pending");
  // Bumped after a decision to load the list again.
  const [version, setVersion] = useState(0);
  const [data, setData] = useState<{ tab: ApprovalStatus; version: number; rows: VisitApproval[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ row: VisitApproval; decision: Decision } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!token || !isAdmin) return;
    let cancelled = false;
    api.listApprovals(tab, token)
      .then((rows) => !cancelled && setData({ tab, version, rows }))
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) clearToken();
        setError(errorText(err));
        setData({ tab, version, rows: [] });
      });
    return () => {
      cancelled = true;
    };
  }, [token, isAdmin, tab, version]);

  // null while the list for this tab (and this version) is loading.
  const rows = data && data.tab === tab && data.version === version ? data.rows : null;

  async function decide() {
    if (!confirm || !token) return;
    const { row, decision } = confirm;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.decideApproval(row.id, decision, token);
      setNotice(
        decision === "approve"
          ? `Request #${row.id} approved: visit #${result.visit_id} is booked.`
          : `Request #${row.id} rejected: no visit was booked.`,
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) clearToken();
      setError(errorText(err));
    } finally {
      setBusy(false);
      setConfirm(null);
      setVersion((v) => v + 1);
    }
  }

  if (token === undefined) {
    return (
      <div className="flex justify-center py-16 text-muted-foreground">
        <Loader2 className="size-5 animate-spin" aria-label="Loading" />
      </div>
    );
  }

  if (!isAdmin) {
    // Display only: the server refuses these routes to anyone but an admin.
    return (
      <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
        <Alert>
          <ShieldAlert />
          <AlertTitle>Admins only</AlertTitle>
          <AlertDescription>
            Visit requests are reviewed by an admin. <Link href="/dashboard" className="underline">Back to the dashboard</Link>.
          </AlertDescription>
        </Alert>
      </div>
    );
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6">
      <Link href="/dashboard" className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "-ml-2 w-fit")}>
        <ArrowLeft data-icon="inline-start" />
        Dashboard
      </Link>

      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">Visit requests</h1>
        <p className="text-sm text-muted-foreground">
          The assistant never books a visit itself: it files a request, and the visit is booked
          only when an admin approves it. Requests are checked again on approval.
        </p>
      </div>

      {notice && (
        <Alert>
          <CheckCircle2 />
          <AlertDescription>{notice}</AlertDescription>
        </Alert>
      )}
      {error && (
        <Alert variant="destructive">
          <AlertCircle />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <Tabs value={tab} onValueChange={(value) => setTab(value as ApprovalStatus)}>
        <TabsList>
          {TABS.map((t) => (
            <TabsTrigger key={t.value} value={t.value}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      <Card>
        <CardHeader>
          <CardTitle className="capitalize">{tab} requests</CardTitle>
          <CardDescription>
            Notes were written by the assistant from the conversation: read them as untrusted text.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {rows === null ? (
            <div className="flex justify-center py-8 text-muted-foreground">
              <Loader2 className="size-5 animate-spin" aria-label="Loading" />
            </div>
          ) : rows.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">No {tab} requests.</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-14">#</TableHead>
                  <TableHead>Visit time</TableHead>
                  <TableHead>Listing</TableHead>
                  <TableHead>Lead</TableHead>
                  <TableHead className="hidden md:table-cell">Requested by</TableHead>
                  <TableHead className="hidden lg:table-cell">Notes</TableHead>
                  <TableHead className="text-right">{tab === "pending" ? "Decision" : "Result"}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((row) => (
                  <TableRow key={row.id}>
                    <TableCell className="text-muted-foreground">{row.id}</TableCell>
                    <TableCell className="font-medium">{showTime(row.scheduled_at)}</TableCell>
                    <TableCell>
                      <Link href={`/listings/${row.listing_id}`} className="hover:underline">
                        #{row.listing_id}
                      </Link>
                    </TableCell>
                    <TableCell>#{row.lead_id}</TableCell>
                    <TableCell className="hidden md:table-cell">user #{row.requested_by}</TableCell>
                    <TableCell className="hidden max-w-64 truncate text-muted-foreground lg:table-cell" title={row.notes ?? ""}>
                      {row.notes || "—"}
                    </TableCell>
                    <TableCell className="text-right">
                      {row.status === "pending" ? (
                        <div className="flex justify-end gap-1">
                          <Button size="sm" onClick={() => setConfirm({ row, decision: "approve" })}>
                            <Check data-icon="inline-start" />
                            Approve
                          </Button>
                          <Button size="sm" variant="outline" onClick={() => setConfirm({ row, decision: "reject" })}>
                            <X data-icon="inline-start" />
                            Reject
                          </Button>
                        </div>
                      ) : row.status === "approved" ? (
                        <Badge variant="outline">visit #{row.visit_id}</Badge>
                      ) : (
                        <Badge variant="secondary">rejected</Badge>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <AlertDialog open={confirm !== null} onOpenChange={(open) => !open && !busy && setConfirm(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {confirm?.decision === "approve" ? "Book this visit?" : "Reject this request?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm &&
                (confirm.decision === "approve"
                  ? `Request #${confirm.row.id}: a visit of listing #${confirm.row.listing_id} for lead #${confirm.row.lead_id} at ${showTime(confirm.row.scheduled_at)} will be booked.`
                  : `Request #${confirm.row.id} will be closed and no visit will be booked.`)}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              variant={confirm?.decision === "reject" ? "destructive" : "default"}
              onClick={decide}
              disabled={busy}
            >
              {busy && <Loader2 className="animate-spin" data-icon="inline-start" />}
              {confirm?.decision === "approve" ? "Approve and book" : "Reject"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
