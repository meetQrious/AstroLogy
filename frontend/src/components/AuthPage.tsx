import { type FormEvent, useState } from "react";
import { toast } from "sonner";

import { loginUser, registerUser } from "../api/client";
import { cn } from "../lib/utils";
import { Logo } from "./astro/AppHeader";
import { OrbitSpinner } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";
import { ZodiacWheel } from "./astro/ZodiacWheel";

interface AuthPageProps {
  onAuthenticated: () => Promise<void>;
}

export function AuthPage({ onAuthenticated }: AuthPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "register") {
        await registerUser(email, password);
        toast.success("Account created — opening your charts");
      } else {
        await loginUser(email, password);
        toast.success("Welcome back");
      }
      await onAuthenticated();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Authentication failed.";
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="relative mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center overflow-hidden px-4 py-12 text-center sm:px-6">
      <div className="pointer-events-none absolute top-1/2 left-1/2 -z-10 w-[min(52rem,170%)] -translate-x-1/2 -translate-y-1/2 opacity-45">
        <ZodiacWheel className="text-sun" />
      </div>

      <p className="eyebrow animate-fade-up">Vedic astrology · Jyotish</p>
      <h1 className="mt-3 animate-fade-up text-5xl leading-[1.05] font-semibold sm:text-6xl">
        Your birth moment, <em className="text-gold">written in the stars.</em>
      </h1>
      <p className="mt-4 max-w-lg animate-fade-up font-light text-muted-foreground">
        Enter your birth details, receive your Kundali, check it against the events of your life and
        ask anything about what comes next.
      </p>

      <GlowCard
        className="mt-8 w-full max-w-md animate-fade-up p-7 text-left sm:p-9"
        style={{ animationDelay: "150ms" }}
      >
        <div className="flex flex-col items-center text-center text-primary">
          <Logo className="size-14 animate-float" />
          <h2 className="mt-3 text-4xl font-semibold text-gold">AstroLogy</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Sign in to manage birth profiles, charts and astrology insights.
          </p>
        </div>

        <div
          className="relative mt-7 grid grid-cols-2 rounded-full border border-border bg-night/60 p-1"
          role="tablist"
        >
          <span
            aria-hidden
            className={cn(
              "absolute inset-y-1 left-1 w-[calc(50%-0.25rem)] rounded-full bg-primary/15 ring-1 ring-primary/60 transition-transform duration-500",
              mode === "register" && "translate-x-full",
            )}
          />
          {(
            [
              ["login", "Sign In"],
              ["register", "Create Account"],
            ] as const
          ).map(([m, label]) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={mode === m}
              onClick={() => {
                setMode(m);
                setError(null);
              }}
              className={cn(
                "relative cursor-pointer rounded-full py-2 text-sm font-medium transition-colors",
                mode === m ? "text-primary" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <label className="block text-sm">
            <span className="mb-1.5 block text-muted-foreground">Email</span>
            <input
              className="field"
              type="email"
              required
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1.5 block text-muted-foreground">Password</span>
            <input
              className="field"
              type="password"
              required
              minLength={8}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              placeholder="Minimum 8 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {error && (
            <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-sm text-destructive">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-gold w-full py-3">
            {submitting ? (
              <>
                <OrbitSpinner /> Opening the heavens…
              </>
            ) : mode === "login" ? (
              "Sign In"
            ) : (
              "Create Account"
            )}
          </button>
        </form>
      </GlowCard>

      <ul className="mt-8 flex flex-wrap justify-center gap-2">
        {["Kundali chart", "Past events", "Dasha periods", "Ask the astrologer"].map((t, i) => (
          <li
            key={t}
            style={{ animationDelay: `${300 + i * 120}ms` }}
            className="animate-fade-up rounded-full border border-border bg-card/70 px-4 py-1.5 text-sm transition-colors hover:border-primary hover:text-primary"
          >
            <span className="text-sun">✦</span> {t}
          </li>
        ))}
      </ul>
    </main>
  );
}
