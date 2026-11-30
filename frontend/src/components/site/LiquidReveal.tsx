"use client";

import { useEffect, useRef } from "react";

/* eslint-disable @next/next/no-img-element -- static hero picture, LCP */

const BRUSH_RADIUS = 143;
const DECAY = 0.016;
const FADE_FRAMES = 120;
const AUTO_EVERY_MS = 5200; // touch screens: the brush draws a path by itself when idle
const AUTO_MS = 2600;
const IDLE_BEFORE_AUTO_MS = 3500;

/**
 * Full-bleed picture with a "liquid" reveal: the pointer (or a finger) paints a soft brush
 * trail of a second picture over the first, which decays when it rests. On touch screens the
 * brush also traces a slow figure-eight by itself, so people notice there's something there.
 */
export function LiquidReveal({ baseSrc, revealSrc }: { baseSrc: string; revealSrc: string }) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const container = wrap.current!;
    const canvas = canvasRef.current!;
    const ctx = canvas.getContext("2d")!;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const touchScreen = window.matchMedia("(hover: none)").matches;
    const cover = document.createElement("canvas");
    const coverCtx = cover.getContext("2d")!;
    const brush = document.createElement("canvas");
    const brushCtx = brush.getContext("2d")!;
    const img = new Image();
    let radius = BRUSH_RADIUS * dpr;
    let diam = Math.ceil(radius * 2);
    let loaded = false;
    let points: [number, number][] = [];
    let last: [number, number] | null = null;
    let idle = FADE_FRAMES + 1;
    let raf = 0;
    let lastTouch = 0;
    let visible = true;
    let autoRaf = 0;

    const drawCover = () => {
      if (!loaded) return;
      cover.width = canvas.width;
      cover.height = canvas.height;
      const scale = Math.max(canvas.width / img.naturalWidth, canvas.height / img.naturalHeight);
      const w = img.naturalWidth * scale;
      const h = img.naturalHeight * scale;
      coverCtx.drawImage(img, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
    };
    const measure = () => {
      // Layout size (not getBoundingClientRect): the parallax layer is scaled on phones.
      const r = { width: container.clientWidth, height: container.clientHeight };
      canvas.width = Math.max(1, Math.round(r.width * dpr));
      canvas.height = Math.max(1, Math.round(r.height * dpr));
      // Phones get a smaller brush so it doesn't cover the whole picture.
      radius = Math.min(BRUSH_RADIUS, Math.max(70, r.width * 0.22)) * dpr;
      diam = Math.ceil(radius * 2);
      brush.width = brush.height = diam;
      drawCover();
    };
    const stamp = (x: number, y: number) => {
      const c = diam / 2;
      brushCtx.clearRect(0, 0, diam, diam);
      brushCtx.globalCompositeOperation = "source-over";
      const g = brushCtx.createRadialGradient(c, c, 0, c, c, c);
      g.addColorStop(0, "rgba(255,255,255,1)");
      g.addColorStop(0.55, "rgba(255,255,255,0.82)");
      g.addColorStop(1, "rgba(255,255,255,0)");
      brushCtx.fillStyle = g;
      brushCtx.fillRect(0, 0, diam, diam);
      brushCtx.globalCompositeOperation = "source-in";
      brushCtx.drawImage(cover, x - c, y - c, diam, diam, 0, 0, diam, diam);
      ctx.globalCompositeOperation = "source-over";
      ctx.drawImage(brush, x - c, y - c);
    };
    const tick = () => {
      raf = 0;
      const drawing = points.length > 0;
      if (drawing) idle = 0;
      else if (++idle > FADE_FRAMES) return;
      const fade = drawing ? DECAY : Math.min(DECAY + idle * 0.004, 0.5);
      ctx.globalCompositeOperation = "destination-out";
      ctx.fillStyle = `rgba(0,0,0,${fade})`;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      if (drawing) {
        for (const [x, y] of points) stamp(x, y);
        points = [];
      }
      if (idle >= FADE_FRAMES) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    /** Add a point in canvas pixels, interpolating from the previous one. */
    const addPoint = (x: number, y: number) => {
      if (last) {
        const dist = Math.hypot(x - last[0], y - last[1]);
        const step = Math.max(radius * 0.3, 1);
        const n = Math.min(Math.ceil(dist / step), 60);
        for (let i = 1; i <= n; i++) points.push([last[0] + ((x - last[0]) * i) / n, last[1] + ((y - last[1]) * i) / n]);
      } else {
        points.push([x, y]);
      }
      last = [x, y];
      if (!raf) raf = requestAnimationFrame(tick);
    };
    const feed = (clientX: number, clientY: number) => {
      if (!loaded) return;
      const r = canvas.getBoundingClientRect();
      const x = ((clientX - r.left) / r.width) * canvas.width;
      const y = ((clientY - r.top) / r.height) * canvas.height;
      if (x < -radius || y < -radius || x > canvas.width + radius || y > canvas.height + radius) {
        last = null;
        return;
      }
      addPoint(x, y);
    };

    const onPointer = (e: PointerEvent) => {
      if (e.pointerType === "mouse" || e.pointerType === "pen") feed(e.clientX, e.clientY);
    };
    // Touch: touchmove keeps firing while the page scrolls, so a finger paints without
    // blocking the scroll gesture.
    const onTouch = (e: TouchEvent) => {
      const t = e.touches[0];
      if (!t) return;
      lastTouch = performance.now();
      cancelAnimationFrame(autoRaf);
      autoRaf = 0;
      feed(t.clientX, t.clientY);
    };
    const onTouchEnd = () => {
      last = null;
    };

    // Self-drawing figure-eight across the middle of the picture.
    const autoDraw = () => {
      if (!loaded || autoRaf || !visible || document.hidden) return;
      if (performance.now() - lastTouch < IDLE_BEFORE_AUTO_MS) return;
      const start = performance.now();
      last = null;
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / AUTO_MS);
        const a = t * Math.PI * 2;
        const w = canvas.width;
        const h = canvas.height;
        addPoint(w * (0.5 + 0.32 * Math.sin(a)), h * (0.58 + 0.16 * Math.sin(2 * a)));
        if (t < 1) autoRaf = requestAnimationFrame(step);
        else {
          autoRaf = 0;
          last = null;
        }
      };
      autoRaf = requestAnimationFrame(step);
    };

    img.onload = () => {
      loaded = true;
      drawCover();
      if (touchScreen) setTimeout(autoDraw, 1200);
    };
    img.src = revealSrc;
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(container);
    const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
    io.observe(container);
    window.addEventListener("pointermove", onPointer, { passive: true });
    window.addEventListener("touchstart", onTouch, { passive: true });
    window.addEventListener("touchmove", onTouch, { passive: true });
    window.addEventListener("touchend", onTouchEnd, { passive: true });
    const auto = touchScreen ? window.setInterval(autoDraw, AUTO_EVERY_MS) : 0;
    return () => {
      ro.disconnect();
      io.disconnect();
      clearInterval(auto);
      window.removeEventListener("pointermove", onPointer);
      window.removeEventListener("touchstart", onTouch);
      window.removeEventListener("touchmove", onTouch);
      window.removeEventListener("touchend", onTouchEnd);
      if (raf) cancelAnimationFrame(raf);
      if (autoRaf) cancelAnimationFrame(autoRaf);
    };
  }, [revealSrc]);

  return (
    <div ref={wrap} data-parallax="0.35" className="parallax-zoom absolute inset-0 z-0">
      <img src={baseSrc} alt="" fetchPriority="high" className="absolute inset-0 size-full object-cover" />
      <canvas ref={canvasRef} aria-hidden className="pointer-events-none absolute inset-0 size-full" />
    </div>
  );
}
