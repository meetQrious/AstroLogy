import { useEffect, useRef } from "react";

/** Twinkling gold and violet sparkles with the occasional shooting star, fixed behind every page. */
export function Starfield() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0;
    let h = 0;
    let raf = 0;
    type Star = { x: number; y: number; r: number; p: number; s: number; gold: boolean };
    let stars: Star[] = [];
    let shot: { x: number; y: number; life: number } | null = null;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      stars = Array.from({ length: Math.round((w * h) / 6500) }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        r: Math.random() * 1.3 + 0.25,
        p: Math.random() * Math.PI * 2,
        s: Math.random() * 1.4 + 0.4,
        gold: Math.random() < 0.22,
      }));
    };

    const draw = (t: number) => {
      ctx.clearRect(0, 0, w, h);
      for (const s of stars) {
        const a = still ? 0.7 : 0.35 + 0.65 * Math.abs(Math.sin(s.p + (t / 1000) * s.s));
        ctx.fillStyle = s.gold ? `rgba(196,150,52,${a * 0.9})` : `rgba(120,84,200,${a * 0.45})`;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fill();
      }
      if (still) return;
      if (!shot && Math.random() < 0.004) {
        shot = { x: Math.random() * w * 0.8, y: Math.random() * h * 0.4, life: 0 };
      }
      if (shot) {
        shot.life += 1;
        shot.x += 9;
        shot.y += 4;
        const g = ctx.createLinearGradient(shot.x, shot.y, shot.x - 120, shot.y - 53);
        g.addColorStop(0, `rgba(196,150,52,${Math.max(0, 1 - shot.life / 45)})`);
        g.addColorStop(1, "rgba(196,150,52,0)");
        ctx.strokeStyle = g;
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(shot.x, shot.y);
        ctx.lineTo(shot.x - 120, shot.y - 53);
        ctx.stroke();
        if (shot.life > 45) shot = null;
      }
      raf = requestAnimationFrame(draw);
    };

    resize();
    raf = requestAnimationFrame(draw);
    window.addEventListener("resize", resize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return <canvas ref={ref} aria-hidden className="pointer-events-none fixed inset-0 -z-10" />;
}
