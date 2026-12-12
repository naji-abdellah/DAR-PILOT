import Link from "next/link";
import { ArrowLeft, MapPin, MessageSquare } from "lucide-react";
import { ListingImage } from "@/components/ListingImage";
import { ListingStatusBadge } from "@/components/ListingStatusBadge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { api, type Listing } from "@/lib/api";
import { formatMad } from "@/lib/format";
import { cn } from "@/lib/utils";

function BackLink() {
  return (
    <Link href="/listings" className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "-ml-2 w-fit")}>
      <ArrowLeft data-icon="inline-start" />
      Back to listings
    </Link>
  );
}

export default async function ListingDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const listingId = Number(id);

  let listing: Listing | null = null;
  let error: string | null = null;

  try {
    listing = await api.getListing(listingId);
  } catch (err) {
    error = err instanceof Error ? err.message : "Failed to load listing";
  }

  if (error || !listing) {
    return (
      <div className="mx-auto flex max-w-4xl flex-col items-center gap-4 px-4 py-16 text-center sm:px-6">
        <p className="text-muted-foreground">{error || "Listing not found"}</p>
        <BackLink />
      </div>
    );
  }

  const details: [string, React.ReactNode][] = [
    ["City", listing.city],
    ["Neighborhood", listing.neighborhood || "—"],
    ["Type", <span key="type" className="capitalize">{listing.property_type}</span>],
    ["Status", <ListingStatusBadge key="status" status={listing.status} />],
  ];

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8 sm:px-6">
      <BackLink />

      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-3xl font-semibold tracking-tight">{listing.title}</h1>
          <ListingStatusBadge status={listing.status} />
        </div>
        <p className="flex items-center gap-1 text-muted-foreground">
          <MapPin className="size-4" aria-hidden />
          {listing.neighborhood ? `${listing.neighborhood}, ${listing.city}` : listing.city}
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-[1fr_20rem]">
        <section className="flex flex-col gap-3">
          <div className="mb-3 aspect-[16/10] overflow-hidden rounded-xl ring-1 ring-foreground/10">
            <ListingImage listingId={listing.id} propertyType={listing.property_type} />
          </div>
          <h2 className="text-lg font-semibold">Description</h2>
          {/* Plain text: React escapes it; whitespace-pre-line keeps line breaks. */}
          <p className="whitespace-pre-line text-muted-foreground">{listing.description}</p>
        </section>

        <aside className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardDescription>Price</CardDescription>
              <CardTitle className="text-2xl">{formatMad(listing.price_mad)}</CardTitle>
            </CardHeader>
            <CardContent>
              <Separator className="mb-4" />
              <dl className="flex flex-col gap-2 text-sm">
                {details.map(([label, value]) => (
                  <div key={label} className="flex items-center justify-between gap-4">
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd className="font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
            </CardContent>
            <CardFooter>
              <Link
                href={`/leads/new?listing_id=${listing.id}`}
                className={cn(buttonVariants({ size: "lg" }), "w-full")}
              >
                <MessageSquare data-icon="inline-start" />
                Contact an agent
              </Link>
            </CardFooter>
          </Card>
        </aside>
      </div>
    </div>
  );
}
