import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

/** Listing status ("available", "pending", "sold") as a small colored badge. */
export function ListingStatusBadge({ status, className }: { status: string; className?: string }) {
  if (status === "available") {
    return (
      <Badge
        variant="outline"
        className={cn(
          "border-emerald-600/30 bg-emerald-600/10 text-emerald-700 dark:text-emerald-400",
          className,
        )}
      >
        Available
      </Badge>
    );
  }
  return (
    <Badge variant={status === "sold" ? "secondary" : "outline"} className={cn("capitalize", className)}>
      {status}
    </Badge>
  );
}
