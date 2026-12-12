"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Building2, LogIn, LogOut, Menu, X } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { clearToken } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import { cn } from "@/lib/utils";

const PUBLIC_LINKS = [
  { href: "/", label: "Home" },
  { href: "/listings", label: "Listings" },
  { href: "/leads/new", label: "Contact Us" },
  { href: "/chat", label: "Assistant" },
];

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

export function Navbar() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  // localStorage does not exist during server rendering; useToken handles
  // that and re-renders when the user logs in or out.
  const token = useToken();
  const links = token ? [...PUBLIC_LINKS, { href: "/dashboard", label: "Dashboard" }] : PUBLIC_LINKS;

  const navLink = (href: string, label: string, mobile = false) => (
    <Link
      key={href}
      href={href}
      onClick={() => setOpen(false)}
      aria-current={isActive(pathname, href) ? "page" : undefined}
      className={cn(
        buttonVariants({ variant: "ghost", size: mobile ? "lg" : "sm" }),
        mobile && "w-full justify-start",
        isActive(pathname, href) ? "bg-muted text-foreground" : "text-muted-foreground",
      )}
    >
      {label}
    </Link>
  );

  const authButton = (mobile = false) =>
    token ? (
      <Button
        variant="outline"
        size={mobile ? "lg" : "sm"}
        className={cn(mobile && "w-full justify-start")}
        onClick={() => {
          clearToken();
          setOpen(false);
        }}
      >
        <LogOut data-icon="inline-start" />
        Log out
      </Button>
    ) : (
      <Link
        href="/login"
        onClick={() => setOpen(false)}
        className={cn(buttonVariants({ size: mobile ? "lg" : "sm" }), mobile && "w-full justify-start")}
      >
        <LogIn data-icon="inline-start" />
        Log in
      </Link>
    );

  return (
    <nav className="sticky top-0 z-40 border-b bg-background/90 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2" onClick={() => setOpen(false)}>
          <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <Building2 className="size-4" aria-hidden />
          </span>
          <span className="font-semibold tracking-tight">DarPilot</span>
          <span className="hidden font-mono text-xs text-muted-foreground sm:inline">
            secure-by-design
          </span>
        </Link>

        <div className="hidden items-center gap-1 md:flex">
          {links.map((l) => navLink(l.href, l.label))}
          <div className="ml-2">{authButton()}</div>
        </div>

        <Button
          variant="ghost"
          size="icon"
          className="md:hidden"
          onClick={() => setOpen(!open)}
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
        >
          {open ? <X /> : <Menu />}
        </Button>
      </div>

      {open && (
        <div className="flex flex-col gap-1 border-t bg-background p-3 md:hidden">
          {links.map((l) => navLink(l.href, l.label, true))}
          <div className="mt-2">{authButton(true)}</div>
        </div>
      )}
    </nav>
  );
}
