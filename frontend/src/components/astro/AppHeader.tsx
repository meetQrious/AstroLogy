import { CalendarDays, Heart, LogOut, Sun, Users } from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { cn } from "../../lib/utils";

export function Logo({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden>
      <circle cx="32" cy="32" r="26" fill="none" stroke="currentColor" strokeWidth="2" strokeOpacity="0.6" />
      <path d="M32 9l5 18 18 5-18 5-5 18-5-18-18-5 18-5z" fill="currentColor" />
    </svg>
  );
}

interface AppHeaderProps {
  email: string;
  onLogout: () => void;
  onLogoClick?: () => void;
}

export function AppHeader({ email, onLogout, onLogoClick }: AppHeaderProps) {
  const { pathname } = useLocation();
  const onProfiles = pathname.startsWith("/profiles") || pathname.startsWith("/kundli");
  const onMatch = pathname.startsWith("/match");
  const onHoroscope = pathname.startsWith("/horoscope");
  const onPanchang = pathname.startsWith("/panchang");

  return (
    <header className="sticky top-3 z-30 mx-auto mt-3 max-w-5xl px-4">
      <div className="flex items-center justify-between gap-3 rounded-full border border-border bg-card/85 py-2 pr-2 pl-4 shadow-[var(--shadow-soft)] backdrop-blur-xl">
        <div className="flex min-w-0 items-center gap-4">
          <Link
            to="/profiles"
            onClick={onLogoClick}
            className="group flex min-w-0 items-center gap-2.5 text-primary"
          >
            <Logo className="size-8 shrink-0 transition-transform duration-700 group-hover:rotate-180" />
            <span className="font-display text-2xl leading-none font-semibold text-gold">AstroLogy</span>
          </Link>
          <nav className="hidden items-center gap-1 border-l border-border pl-3 sm:flex" aria-label="Main navigation">
            <Link
              to="/profiles"
              className={cn(
                "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors",
                onProfiles
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:text-primary",
              )}
            >
              <Users className="size-3.5" /> Profiles
            </Link>
            <Link
              to="/match"
              className={cn(
                "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors",
                onMatch
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:text-primary",
              )}
            >
              <Heart className="size-3.5" /> Match Kundali
            </Link>
            <Link
              to="/horoscope"
              className={cn(
                "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors",
                onHoroscope
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:text-primary",
              )}
            >
              <Sun className="size-3.5" /> Horoscope
            </Link>
            <Link
              to="/panchang"
              className={cn(
                "flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors",
                onPanchang
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:text-primary",
              )}
            >
              <CalendarDays className="size-3.5" /> Panchang
            </Link>
          </nav>
        </div>
        <div className="flex min-w-0 items-center gap-2 sm:gap-3">
          <Link
            to="/panchang"
            className={cn(
              "rounded-full border border-border px-2.5 py-1.5 text-xs sm:hidden",
              onPanchang ? "border-primary/50 text-primary" : "text-muted-foreground",
            )}
            aria-label="Panchang"
          >
            <CalendarDays className="size-3.5" />
          </Link>
          <Link
            to="/horoscope"
            className={cn(
              "rounded-full border border-border px-2.5 py-1.5 text-xs sm:hidden",
              onHoroscope ? "border-primary/50 text-primary" : "text-muted-foreground",
            )}
            aria-label="Horoscope"
          >
            <Sun className="size-3.5" />
          </Link>
          <Link
            to="/match"
            className={cn(
              "rounded-full border border-border px-2.5 py-1.5 text-xs sm:hidden",
              onMatch ? "border-primary/50 text-primary" : "text-muted-foreground",
            )}
            aria-label="Match Kundali"
          >
            <Heart className="size-3.5" />
          </Link>
          <span className="hidden truncate text-sm text-muted-foreground md:block">{email}</span>
          <button
            type="button"
            onClick={onLogout}
            className="btn-ghost shrink-0 px-4 py-2 text-sm"
          >
            <LogOut className="size-4" /> Sign Out
          </button>
        </div>
      </div>
    </header>
  );
}
