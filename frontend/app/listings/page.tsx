"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AlertCircle, MapPin, Search } from "lucide-react";
import { ListingImage } from "@/components/ListingImage";
import { ListingStatusBadge } from "@/components/ListingStatusBadge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type Listing } from "@/lib/api";
import { formatMad } from "@/lib/format";

function matches(listing: Listing, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return [listing.title, listing.city, listing.neighborhood, listing.property_type]
    .some((field) => (field ?? "").toLowerCase().includes(q));
}

export default function ListingsPage() {
  const [listings, setListings] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    api.getListings()
      .then((data) => setListings(data))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load listings"))
      .finally(() => setLoading(false));
  }, []);

  const shown = useMemo(() => listings.filter((l) => matches(l, query)), [listings, query]);

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Listings</h1>
          <p className="text-sm text-muted-foreground">
            {loading ? "Loading properties..." : `${shown.length} of ${listings.length} properties`}
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            aria-label="Filter listings"
            placeholder="Filter by city, area or type"
            className="pl-8"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            maxLength={100}
          />
        </div>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertCircle />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {loading &&
          Array.from({ length: 6 }, (_, i) => (
            <Card key={i} className="pt-0">
              <Skeleton className="aspect-[16/10] w-full rounded-none" />
              <CardHeader className="gap-2">
                <Skeleton className="h-4 w-24" />
                <Skeleton className="h-5 w-3/4" />
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-2/3" />
              </CardContent>
            </Card>
          ))}

        {shown.map((listing) => (
          <Link
            key={listing.id}
            href={`/listings/${listing.id}`}
            className="group rounded-xl focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <Card className="h-full pt-0 transition-colors group-hover:bg-muted/40">
              <div className="aspect-[16/10] overflow-hidden">
                <ListingImage
                  listingId={listing.id}
                  propertyType={listing.property_type}
                  className="transition-transform duration-300 group-hover:scale-105"
                />
              </div>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium tracking-wider text-muted-foreground uppercase">
                    {listing.property_type}
                  </span>
                  <ListingStatusBadge status={listing.status} />
                </div>
                <CardTitle className="group-hover:underline">{listing.title}</CardTitle>
                <CardDescription className="flex items-center gap-1">
                  <MapPin className="size-3.5" aria-hidden />
                  {listing.neighborhood ? `${listing.neighborhood}, ${listing.city}` : listing.city}
                </CardDescription>
              </CardHeader>
              <CardContent className="flex-1">
                <p className="line-clamp-2 text-sm text-muted-foreground">{listing.description}</p>
              </CardContent>
              <CardFooter>
                <span className="text-lg font-semibold">{formatMad(listing.price_mad)}</span>
              </CardFooter>
            </Card>
          </Link>
        ))}
      </div>

      {!loading && !error && shown.length === 0 && (
        <p className="py-12 text-center text-sm text-muted-foreground">
          No listing matches &ldquo;{query}&rdquo;.
        </p>
      )}
    </div>
  );
}
