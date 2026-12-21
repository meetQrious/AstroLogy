import { useEffect, useState } from "react";

import { cn } from "../../lib/utils";
import { ZodiacWheel } from "./ZodiacWheel";

const STEPS = [
  "Reading the positions of the nine grahas…",
  "Finding your rising sign…",
  "Casting the Navamsa chart…",
  "Tracing your Dasha periods…",
];

/** Small orbiting-planet spinner for buttons and inline waits. */
export function OrbitSpinner({ className }: { className?: string }) {
  return (
    <span className={cn("relative inline-block size-5", className)} role="status" aria-label="Loading">
      <span className="absolute inset-[35%] rounded-full bg-current" />
      <span className="absolute inset-0 animate-spin rounded-full border border-current/30">
        <span className="absolute -top-[3px] left-1/2 size-1.5 -translate-x-1/2 rounded-full bg-current" />
      </span>
    </span>
  );
}

/** Three twinkling stars, used while the astrologer is "typing". */
export function StarDots() {
  return (
    <span className="inline-flex items-center gap-1.5 text-primary" role="status" aria-label="Thinking">
      {[0, 1, 2].map((i) => (
        <span key={i} className="animate-twinkle text-sm" style={{ animationDelay: `${i * 0.22}s` }}>
          ✦
        </span>
      ))}
    </span>
  );
}

const ORBITS = [
  { inset: "34%", dur: "2.2s", dot: "bg-ember" },
  { inset: "26%", dur: "3.6s", dot: "bg-nebula" },
  { inset: "18%", dur: "5.4s", dot: "bg-primary" },
];

/** Planets circling a glowing sun inside the turning zodiac ring. */
function Orbits({ className }: { className?: string }) {
  return (
    <div className={cn("relative", className)}>
      <ZodiacWheel className="absolute inset-0 text-sun" />
      {ORBITS.map((o) => (
        <span
          key={o.inset}
          className="absolute animate-spin rounded-full border border-primary/25"
          style={{ inset: o.inset, animationDuration: o.dur }}
        >
          <span className={cn("absolute -top-1 left-1/2 size-2.5 -translate-x-1/2 rounded-full", o.dot)} />
        </span>
      ))}
      <span className="absolute inset-[44%] animate-glow rounded-full bg-sun" />
    </div>
  );
}

/** Solar-system loader inside a turning zodiac ring, with the step being worked on. */
export function CosmicLoader({ compact = false, label }: { compact?: boolean; label?: string }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => setStep((s) => (s + 1) % STEPS.length), 900);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div className="flex flex-col items-center gap-6 text-center" role="status" aria-live="polite">
      <Orbits className={compact ? "size-40" : "size-64 sm:size-72"} />
      <div>
        <p className={cn("font-display text-gold", compact ? "text-xl" : "text-3xl")}>
          {label ?? "Preparing your Kundali"}
        </p>
        <p key={step} className="mt-1 animate-fade-up text-sm text-muted-foreground">
          {STEPS[step]}
        </p>
      </div>
    </div>
  );
}

const GENERATING = [
  "Placing the nine grahas",
  "Finding the rising sign",
  "Casting the Navamsa chart",
  "Tracing Dasha periods and past events",
];

/** Full loader shown while a Kundali is being calculated: orbiting planets, progress bar, and checklist. */
export function KundliGenerating({ name, duration = 3200 }: { name: string; duration?: number }) {
  const [progress, setProgress] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const id = window.setInterval(
      () => setProgress(Math.min(0.95, (Date.now() - started) / duration)),
      80,
    );
    return () => window.clearInterval(id);
  }, [duration]);
  const done = Math.floor(progress * GENERATING.length);

  return (
    <div className="mx-auto flex max-w-md animate-fade-up flex-col items-center py-12 text-center" role="status">
      <Orbits className="size-60 sm:size-72" />
      <p className="eyebrow mt-8">Generating Kundali</p>
      <p className="mt-1 font-display text-4xl font-semibold text-gold">Reading the sky for {name}</p>
      <div
        className="mt-6 h-1.5 w-full overflow-hidden rounded-full bg-secondary"
        role="progressbar"
        aria-label="Kundali progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(progress * 100)}
      >
        <div
          className="h-full rounded-full bg-primary transition-[width] duration-150"
          style={{ width: `${progress * 100}%` }}
        />
      </div>
      <ul className="mt-6 w-full space-y-2 text-left text-sm">
        {GENERATING.map((text, i) => (
          <li
            key={text}
            className={cn(
              "flex items-center gap-3 rounded-xl border px-4 py-2.5 transition-all duration-500",
              i < done
                ? "border-primary/30 bg-primary/5 text-foreground"
                : i === done
                  ? "border-sun bg-card text-foreground shadow-sm"
                  : "border-transparent text-muted-foreground/60",
            )}
          >
            <span className="grid size-5 shrink-0 place-items-center text-primary">
              {i < done ? "✓" : i === done ? <OrbitSpinner className="size-4" /> : "·"}
            </span>
            {text}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CosmicOverlay({ label }: { label?: string }) {
  return (
    <div className="fixed inset-0 z-50 flex animate-in items-center justify-center bg-night/85 backdrop-blur-md fade-in">
      <CosmicLoader {...(label ? { label } : {})} />
    </div>
  );
}
