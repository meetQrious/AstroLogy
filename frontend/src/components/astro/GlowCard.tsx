import type { ComponentProps } from "react";

import { cn } from "../../lib/utils";

/** Card whose soft gold light follows the pointer. */
export function GlowCard({ className, onMouseMove, ...props }: ComponentProps<"div">) {
  return (
    <div
      {...props}
      className={cn("cosmic-card", className)}
      onMouseMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
        e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
        onMouseMove?.(e);
      }}
    />
  );
}
