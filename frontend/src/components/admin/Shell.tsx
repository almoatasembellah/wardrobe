"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import { adminFetch, useAdmin, type AdminUser } from "@/lib/adminApi";

const UserContext = createContext<AdminUser | null>(null);
export const useCurrentUser = () => useContext(UserContext);
export const canEdit = (u: AdminUser | null) => u?.role === "admin" || u?.role === "editor";

type IconName =
  | "home" | "box" | "tag" | "grid" | "cart" | "card" | "mail" | "camera" | "check" | "sync" | "users" | "list" | "menu" | "x" | "out" | "ext" | "layout" | "sort" | "chart";

const PATHS: Record<IconName, string> = {
  home: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  box: "M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8",
  tag: "M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9zM7.5 7.5h.01",
  grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  cart: "M3 4h2l2.4 11.2a1 1 0 0 0 1 .8h9.3a1 1 0 0 0 1-.8L21 8H6.2M9 20.5h.01M17 20.5h.01",
  card: "M3 6h18v12H3zM3 10h18M7 15h3",
  mail: "M3 6h18v12H3zM3 7l9 6 9-6",
  camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  check: "M20 6 9 17l-5-5",
  sync: "M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4",
  users: "M16 19v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM22 19v-1a4 4 0 0 0-3-3.9M16 3.1a3.5 3.5 0 0 1 0 6.8",
  list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
  menu: "M4 6h16M4 12h16M4 18h16",
  x: "M5 5l14 14M19 5 5 19",
  out: "M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4M10 17l5-5-5-5M15 12H3",
  sort: "M7 4v16M3 8l4-4 4 4M17 20V4M13 16l4 4 4-4",
  layout: "M4 4h16v5H4zM4 13h7v7H4zM15 13h5v7h-5z",
  chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-8",
  ext: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
};

export function Icon({ name, className = "size-[18px]" }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={PATHS[name]} />
    </svg>
  );
}

const GROUPS: { title: string; items: { href: string; label: string; icon: IconName; adminOnly?: boolean }[] }[] = [
  {
    title: "Store",
    items: [
      { href: "/admin", label: "Overview", icon: "home" },
      { href: "/admin/orders", label: "Orders", icon: "cart" },
      { href: "/admin/home-page", label: "Home page", icon: "layout" },
      { href: "/admin/products", label: "Products", icon: "box" },
      { href: "/admin/product-order", label: "Product order", icon: "sort" },
      { href: "/admin/prices", label: "Prices & stock", icon: "sync" },
      { href: "/admin/brands", label: "Brands", icon: "tag" },
      { href: "/admin/reports", label: "Brand reports", icon: "chart" },
      { href: "/admin/categories", label: "Categories", icon: "grid" },
    ],
  },
  {
    title: "Operations",
    items: [
      { href: "/admin/requests", label: "Requests", icon: "mail" },
      { href: "/admin/photo-search", label: "Photo search", icon: "camera" },
      { href: "/admin/quality", label: "Data quality", icon: "check" },
      { href: "/admin/crawl-jobs", label: "Collection jobs", icon: "list" },
    ],
  },
  {
    title: "Settings",
    items: [
      { href: "/admin/payments", label: "Payments", icon: "card", adminOnly: true },
      { href: "/admin/users", label: "Users", icon: "users", adminOnly: true },
      { href: "/admin/audit", label: "Audit log", icon: "list", adminOnly: true },
    ],
  },
];

function Nav({ user, active, onPick }: { user: AdminUser; active: (href: string) => boolean; onPick?: () => void }) {
  return (
    <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-2">
      {GROUPS.map((g) => {
        const items = g.items.filter((n) => !n.adminOnly || user.role === "admin");
        if (!items.length) return null;
        return (
          <div key={g.title}>
            <p className="px-3 pb-2 text-[11px] font-medium uppercase tracking-[0.14em] text-white/60">{g.title}</p>
            <ul className="space-y-0.5">
              {items.map((n) => {
                const on = active(n.href);
                return (
                  <li key={n.href}>
                    <Link
                      href={n.href}
                      onClick={onPick}
                      aria-current={on ? "page" : undefined}
                      className={`flex min-h-11 items-center gap-3 rounded-xl px-3 text-[14.5px] transition-colors ${
                        on ? "bg-white text-ink shadow-sm" : "text-white/70 hover:bg-white/10 hover:text-white"
                      }`}
                    >
                      <Icon name={n.icon} className={`size-[18px] ${on ? "text-[var(--accent)]" : ""}`} />
                      {n.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}

function Brand() {
  return (
    <Link href="/admin" className="flex items-center gap-2.5 px-6 py-6 text-white">
      <svg viewBox="0 0 48 48" className="size-6 text-[var(--accent)]" fill="currentColor" aria-hidden>
        <path d="M24 2c2.2 13.8 7.9 19.6 22 22-14.1 2.4-19.8 8.2-22 22-2.2-13.8-7.9-19.6-22-22 14.1-2.4 19.8-8.2 22-22Z" />
      </svg>
      <span className="text-lg font-semibold tracking-tight">Wardrobe</span>
      <span className="rounded-full bg-white/10 px-2 py-0.5 text-[11px] text-white/60">admin</span>
    </Link>
  );
}

function UserCard({ user }: { user: AdminUser }) {
  return (
    <div className="m-3 rounded-2xl bg-white/5 p-3 text-sm text-white/80">
      <div className="flex items-center gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-[var(--accent)] font-semibold text-white">
          {(user.full_name || user.email).slice(0, 1).toUpperCase()}
        </span>
        <div className="min-w-0">
          <p className="truncate font-medium text-white" title={user.email}>
            {user.full_name || user.email}
          </p>
          <p className="text-xs capitalize text-white/50">{user.role}</p>
        </div>
      </div>
      <div className="mt-3 flex gap-2">
        <a href="/ar" target="_blank" rel="noopener" className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-white/10 py-2 text-xs hover:bg-white/15">
          <Icon name="ext" className="size-3.5" /> View site
        </a>
        <button
          className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-white/10 py-2 text-xs hover:bg-white/15"
          onClick={async () => {
            await adminFetch("/auth/logout", { method: "POST" });
            // Full reload on purpose: clears all signed-in client state.
            // eslint-disable-next-line @next/next/no-location-assign-relative-destination
            window.location.href = "/admin/login";
          }}
        >
          <Icon name="out" className="size-3.5" /> Sign out
        </button>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  // A 401 here redirects to /admin/login (handled in adminFetch).
  const { data: user } = useAdmin<AdminUser>("/auth/me");
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer]);

  if (!user) {
    return (
      <div className="flex min-h-dvh items-center justify-center gap-3 text-ink-muted">
        <span className="size-4 animate-spin rounded-full border-2 border-line border-t-[var(--accent)]" /> Loading…
      </div>
    );
  }

  const active = (href: string) => (href === "/admin" ? pathname === href : pathname.startsWith(href));
  const current = GROUPS.flatMap((g) => g.items).find((n) => active(n.href));

  return (
    <UserContext.Provider value={user}>
      <div className="flex min-h-dvh">
        <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col bg-[#111110] lg:flex">
          <Brand />
          <Nav user={user} active={active} />
          <UserCard user={user} />
        </aside>

        {drawer && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
            <button className="absolute inset-0 bg-ink/50" aria-label="Close menu" onClick={() => setDrawer(false)} />
            <aside className="admin-pop absolute inset-y-0 start-0 flex w-72 max-w-[85vw] flex-col bg-[#111110]">
              <div className="flex items-center justify-between pe-3">
                <Brand />
                <button className="grid size-11 place-items-center text-white/70" aria-label="Close menu" onClick={() => setDrawer(false)}>
                  <Icon name="x" />
                </button>
              </div>
              <Nav user={user} active={active} onPick={() => setDrawer(false)} />
              <UserCard user={user} />
            </aside>
          </div>
        )}

        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-line bg-bg/85 px-4 backdrop-blur lg:hidden">
            <button className="grid size-11 place-items-center rounded-xl border border-line bg-card" aria-label="Open menu" onClick={() => setDrawer(true)}>
              <Icon name="menu" />
            </button>
            <span className="font-semibold">{current?.label ?? "Wardrobe admin"}</span>
          </header>
          <main key={pathname} className="admin-enter mx-auto max-w-6xl px-4 py-8 md:px-8 lg:py-10">
            {children}
          </main>
        </div>
      </div>
    </UserContext.Provider>
  );
}
