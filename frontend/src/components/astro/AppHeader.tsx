import { useEffect, useRef, useState } from "react";
import {
  CalendarDays,
  ChevronDown,
  Compass,
  Hash,
  Heart,
  LogOut,
  Menu,
  Orbit,
  ShieldAlert,
  Sun,
  Users,
  X,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { cn } from "../../lib/utils";

export function Logo({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden>
      <circle
        cx="32"
        cy="32"
        r="26"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeOpacity="0.6"
      />
      <path d="M32 9l5 18 18 5-18 5-5 18-5-18-18-5 18-5z" fill="currentColor" />
    </svg>
  );
}

interface AppHeaderProps {
  email: string;
  onLogout: () => void;
  onLogoClick?: () => void;
}

const EXPLORE_GROUPS = [
  {
    heading: "Daily Calendar",
    items: [
      {
        to: "/panchang",
        label: "Panchang",
        desc: "Tithi, Choghadiya & Festivals",
        icon: CalendarDays,
      },
    ],
  },
  {
    heading: "Astro Tools",
    items: [
      {
        to: "/tools/sade-sati",
        label: "Sade Sati & Transits",
        desc: "Saturn phase & live planet transits",
        icon: Orbit,
      },
      {
        to: "/tools/dosha-yoga",
        label: "Dosha & Yoga Scanner",
        desc: "Chart strengths & balance check",
        icon: ShieldAlert,
      },
      {
        to: "/tools/numerology",
        label: "Numerology & Lo Shu",
        desc: "Moolank, Bhagyank & name harmony",
        icon: Hash,
      },
    ],
  },
] as const;

export function AppHeader({ email, onLogout, onLogoClick }: AppHeaderProps) {
  const { pathname } = useLocation();
  const headerRef = useRef<HTMLElement>(null);

  const [exploreOpen, setExploreOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const onProfiles = pathname.startsWith("/profiles") || pathname.startsWith("/kundli");
  const onMatch = pathname.startsWith("/match");
  const onHoroscope = pathname.startsWith("/horoscope");
  const onPanchang = pathname.startsWith("/panchang");
  const onTools = pathname.startsWith("/tools");
  const onExplore = onPanchang || onTools;

  const initial = (email.trim()[0] ?? "U").toUpperCase();
  const shortName = email.split("@")[0] || "Account";

  // Close menus on route change
  useEffect(() => {
    setExploreOpen(false);
    setAccountOpen(false);
    setMobileOpen(false);
  }, [pathname]);

  // Close menus on outside click or Escape
  useEffect(() => {
    function handlePointer(e: MouseEvent) {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
        setExploreOpen(false);
        setAccountOpen(false);
        setMobileOpen(false);
      }
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setExploreOpen(false);
        setAccountOpen(false);
        setMobileOpen(false);
      }
    }
    document.addEventListener("mousedown", handlePointer);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handlePointer);
      document.removeEventListener("keydown", handleKey);
    };
  }, []);

  const isExploreItemActive = (to: string) => {
    if (to === "/panchang") return onPanchang;
    if (to === "/tools/sade-sati") return pathname === "/tools" || pathname.startsWith(to);
    return pathname.startsWith(to);
  };

  return (
    <header ref={headerRef} className="sticky top-3 z-30 mx-auto mt-3 max-w-5xl px-4">
      <div className="relative flex items-center justify-between gap-3 rounded-full border border-border bg-card/90 py-2 pr-2 pl-4 shadow-[var(--shadow-soft)] backdrop-blur-xl">
        {/* Left: Brand + Primary Single-Line Nav */}
        <div className="flex min-w-0 items-center gap-4">
          <Link
            to="/profiles"
            onClick={onLogoClick}
            className="group flex shrink-0 items-center gap-2.5 text-primary"
          >
            <Logo className="size-8 shrink-0 transition-transform duration-700 group-hover:rotate-180" />
            <span className="font-display text-2xl leading-none font-semibold text-gold whitespace-nowrap">
              AstroLogy
            </span>
          </Link>

          <nav
            className="hidden items-center gap-1 border-l border-border pl-4 md:flex"
            aria-label="Main navigation"
          >
            <Link
              to="/profiles"
              className={cn(
                "flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-colors",
                onProfiles
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:bg-secondary/60 hover:text-primary",
              )}
            >
              <Users className="size-3.5 shrink-0" /> Profiles
            </Link>
            <Link
              to="/match"
              className={cn(
                "flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-colors",
                onMatch
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:bg-secondary/60 hover:text-primary",
              )}
            >
              <Heart className="size-3.5 shrink-0" /> Match
            </Link>
            <Link
              to="/horoscope"
              className={cn(
                "flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-colors",
                onHoroscope
                  ? "bg-primary/15 font-medium text-primary"
                  : "text-muted-foreground hover:bg-secondary/60 hover:text-primary",
              )}
            >
              <Sun className="size-3.5 shrink-0" /> Horoscope
            </Link>

            {/* Explore Dropdown (Panchang + Astro Tools) */}
            <div className="relative">
              <button
                type="button"
                aria-expanded={exploreOpen}
                onClick={() => {
                  setExploreOpen((v) => !v);
                  setAccountOpen(false);
                }}
                className={cn(
                  "flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-colors",
                  onExplore || exploreOpen
                    ? "bg-primary/15 font-medium text-primary"
                    : "text-muted-foreground hover:bg-secondary/60 hover:text-primary",
                )}
              >
                <Compass className="size-3.5 shrink-0" />
                Explore
                <ChevronDown
                  className={cn(
                    "size-3.5 shrink-0 transition-transform duration-200",
                    exploreOpen && "rotate-180",
                  )}
                />
              </button>

              {exploreOpen && (
                <div className="absolute top-full left-0 z-40 mt-3 w-72 rounded-2xl border border-border bg-card p-2 shadow-xl">
                  {EXPLORE_GROUPS.map((group, gIdx) => (
                    <div
                      key={group.heading}
                      className={cn(gIdx > 0 && "mt-2 border-t border-border pt-2")}
                    >
                      <p className="px-3 py-1 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
                        {group.heading}
                      </p>
                      <div className="space-y-0.5">
                        {group.items.map((item) => {
                          const Icon = item.icon;
                          const active = isExploreItemActive(item.to);
                          return (
                            <Link
                              key={item.to}
                              to={item.to}
                              className={cn(
                                "flex items-start gap-3 rounded-xl px-3 py-2 transition-colors",
                                active
                                  ? "bg-primary/10 text-primary"
                                  : "text-foreground hover:bg-secondary/60",
                              )}
                            >
                              <span
                                className={cn(
                                  "mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg border",
                                  active
                                    ? "border-primary/30 bg-card text-primary"
                                    : "border-border bg-secondary/40 text-muted-foreground",
                                )}
                              >
                                <Icon className="size-3.5" />
                              </span>
                              <span className="min-w-0">
                                <span className="block text-sm font-medium leading-tight">
                                  {item.label}
                                </span>
                                <span className="mt-0.5 block text-[11px] text-muted-foreground">
                                  {item.desc}
                                </span>
                              </span>
                            </Link>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </nav>
        </div>

        {/* Right: Clean Account Dropdown (Desktop) + Single Menu Toggle (Mobile) */}
        <div className="flex shrink-0 items-center gap-2">
          <div className="relative hidden md:block">
            <button
              type="button"
              aria-expanded={accountOpen}
              onClick={() => {
                setAccountOpen((v) => !v);
                setExploreOpen(false);
              }}
              className="flex cursor-pointer items-center gap-2 rounded-full border border-border bg-secondary/40 py-1 pr-3 pl-1 text-sm text-foreground transition-colors hover:border-primary/40 hover:bg-secondary/70"
            >
              <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary/15 text-xs font-semibold text-primary">
                {initial}
              </span>
              <span className="hidden max-w-28 truncate text-xs font-medium lg:inline">
                {shortName}
              </span>
              <ChevronDown
                className={cn(
                  "size-3.5 shrink-0 text-muted-foreground transition-transform duration-200",
                  accountOpen && "rotate-180",
                )}
              />
            </button>

            {accountOpen && (
              <div className="absolute top-full right-0 z-40 mt-3 w-64 rounded-2xl border border-border bg-card p-2 shadow-xl">
                <div className="border-b border-border px-3 py-2.5">
                  <p className="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
                    Signed in as
                  </p>
                  <p className="mt-0.5 truncate text-xs font-medium text-foreground">{email}</p>
                </div>
                <button
                  type="button"
                  onClick={onLogout}
                  className="mt-1 flex w-full cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-sm text-rose-700 transition-colors hover:bg-rose-50"
                >
                  <LogOut className="size-4" /> Sign Out
                </button>
              </div>
            )}
          </div>

          {/* Mobile Menu Button */}
          <button
            type="button"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((v) => !v)}
            className="flex size-9 cursor-pointer items-center justify-center rounded-full border border-border bg-secondary/40 text-foreground md:hidden"
          >
            {mobileOpen ? <X className="size-4" /> : <Menu className="size-4" />}
          </button>
        </div>
      </div>

      {/* Mobile Dropdown Drawer */}
      {mobileOpen && (
        <div className="mt-2 rounded-2xl border border-border bg-card p-3 shadow-xl md:hidden">
          <div className="space-y-1">
            <Link
              to="/profiles"
              className={cn(
                "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm",
                onProfiles ? "bg-primary/10 font-medium text-primary" : "text-foreground",
              )}
            >
              <Users className="size-4" /> Profiles
            </Link>
            <Link
              to="/match"
              className={cn(
                "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm",
                onMatch ? "bg-primary/10 font-medium text-primary" : "text-foreground",
              )}
            >
              <Heart className="size-4" /> Match Kundali
            </Link>
            <Link
              to="/horoscope"
              className={cn(
                "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm",
                onHoroscope ? "bg-primary/10 font-medium text-primary" : "text-foreground",
              )}
            >
              <Sun className="size-4" /> Horoscope
            </Link>
          </div>

          {EXPLORE_GROUPS.map((group) => (
            <div key={group.heading} className="mt-3 border-t border-border pt-2">
              <p className="px-3 py-1 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
                {group.heading}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = isExploreItemActive(item.to);
                  return (
                    <Link
                      key={item.to}
                      to={item.to}
                      className={cn(
                        "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm",
                        active ? "bg-primary/10 font-medium text-primary" : "text-foreground",
                      )}
                    >
                      <Icon className="size-4" /> {item.label}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}

          <div className="mt-3 border-t border-border pt-2">
            <p className="truncate px-3 py-1 text-xs text-muted-foreground">{email}</p>
            <button
              type="button"
              onClick={onLogout}
              className="mt-1 flex w-full cursor-pointer items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-rose-700 hover:bg-rose-50"
            >
              <LogOut className="size-4" /> Sign Out
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
