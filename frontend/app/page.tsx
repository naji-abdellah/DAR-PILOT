import Link from "next/link";
import { ArrowRight, Bot, Building2, LayoutDashboard, MessageSquare, ShieldCheck } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

const SECTIONS = [
  {
    href: "/listings",
    icon: Building2,
    title: "Browse listings",
    text: "Villas, riads and apartments in Casablanca and Marrakech.",
  },
  {
    href: "/chat",
    icon: Bot,
    title: "Ask the assistant",
    text: "Search in French or English; the assistant cites the listings it uses.",
  },
  {
    href: "/leads/new",
    icon: MessageSquare,
    title: "Contact an agent",
    text: "Send a message about a listing and an agent will get back to you.",
  },
  {
    href: "/dashboard",
    icon: LayoutDashboard,
    title: "Staff dashboard",
    text: "Agents see their listings; admins also review visit requests.",
  },
];

export default function Home() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-12 px-4 py-16 sm:px-6">
      <section className="flex flex-col items-center gap-5 text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs text-muted-foreground">
          <ShieldCheck className="size-3.5" aria-hidden />
          Fictional agency · synthetic data only
        </span>
        <h1 className="max-w-2xl text-4xl font-semibold tracking-tight sm:text-5xl">
          A secure-by-design AI assistant for real estate in Morocco
        </h1>
        <p className="max-w-xl text-lg text-muted-foreground">
          Browse listings, ask the assistant, or contact an agent. Every action the AI takes is
          checked by the server.
        </p>
        <div className="flex flex-wrap justify-center gap-2">
          <Link href="/chat" className={buttonVariants({ size: "lg" })}>
            Ask the assistant
            <ArrowRight data-icon="inline-end" />
          </Link>
          <Link href="/listings" className={buttonVariants({ size: "lg", variant: "outline" })}>
            Browse listings
          </Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {SECTIONS.map(({ href, icon: Icon, title, text }) => (
          <Link
            key={href}
            href={href}
            className="group rounded-xl focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            <Card className={cn("h-full transition-colors group-hover:bg-muted/40")}>
              <CardHeader>
                <Icon className="mb-2 size-5 text-muted-foreground" aria-hidden />
                <CardTitle className="group-hover:underline">{title}</CardTitle>
                <CardDescription>{text}</CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </section>
    </div>
  );
}
