import Link from "next/link";

import { getHealth } from "../lib/api";

export async function SiteHeader() {
  const health = await getHealth();
  const isOnline = Boolean(health && health.database);

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-navy-deep/90 text-white shadow-ring backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3.5">
        <Link className="group flex items-center gap-2.5" href="/">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-radar-ping rounded-full bg-glow" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-glow" />
          </span>
          <span className="text-sm font-semibold tracking-wide">
            Austin Civic Radar
          </span>
        </Link>
        <nav className="flex items-center gap-1 text-sm font-medium text-white/70">
          <Link className="rounded-md px-3 py-1.5 transition hover:bg-white/10 hover:text-white" href="/">
            Dashboard
          </Link>
          <Link className="rounded-md px-3 py-1.5 transition hover:bg-white/10 hover:text-white" href="/ask">
            Ask
          </Link>
          <span
            className="ml-2 hidden items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium sm:flex"
            data-testid="api-status"
          >
            <span className={`h-1.5 w-1.5 rounded-full ${isOnline ? "bg-emerald-400" : "bg-amber-400"}`} />
            <span className={isOnline ? "text-emerald-300" : "text-amber-300"}>
              {isOnline ? "Live local data" : "Data connection pending"}
            </span>
          </span>
        </nav>
      </div>
    </header>
  );
}
