import { LogOut } from "lucide-react";
import { Link } from "react-router-dom";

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
  return (
    <header className="sticky top-3 z-30 mx-auto mt-3 max-w-5xl px-4">
      <div className="flex items-center justify-between gap-3 rounded-full border border-border bg-card/85 py-2 pr-2 pl-4 shadow-[var(--shadow-soft)] backdrop-blur-xl">
        <Link
          to="/profiles"
          onClick={onLogoClick}
          className="group flex min-w-0 items-center gap-2.5 text-primary"
        >
          <Logo className="size-8 shrink-0 transition-transform duration-700 group-hover:rotate-180" />
          <span className="font-display text-2xl leading-none font-semibold text-gold">AstroLogy</span>
          <span className="eyebrow ml-2 hidden border-l border-border pl-3 md:block">
            Kundali &amp; AI Rectification
          </span>
        </Link>
        <div className="flex min-w-0 items-center gap-3">
          <span className="hidden truncate text-sm text-muted-foreground sm:block">{email}</span>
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
