/** Brand mark and the small icon set from the design (1em, currentColor). */
type P = { className?: string };
const s = { fill: "none", stroke: "currentColor", strokeLinecap: "round", strokeLinejoin: "round" } as const;

export function LogoMark({ className = "" }: P) {
  return (
    <svg viewBox="0 0 48 48" width="1em" height="1em" fill="currentColor" className={className} aria-hidden>
      <path d="M24 2c2.2 13.8 7.9 19.6 22 22-14.1 2.4-19.8 8.2-22 22-2.2-13.8-7.9-19.6-22-22 14.1-2.4 19.8-8.2 22-22Z" />
    </svg>
  );
}

export function ArrowRight({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" strokeWidth={2} {...s} className={className} aria-hidden>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

export function ArrowUpRight({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" strokeWidth={2} {...s} className={className} aria-hidden>
      <path d="M7 17 17 7M8 7h9v9" />
    </svg>
  );
}

export function Globe({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" strokeWidth={1.4} {...s} className={className} aria-hidden>
      <circle cx="12" cy="12" r="9.25" />
      <path d="M12 2.75c2.6 2.3 4 5.8 4 9.25s-1.4 6.95-4 9.25c-2.6-2.3-4-5.8-4-9.25s1.4-6.95 4-9.25zM2.75 12h18.5" />
    </svg>
  );
}

export function XIcon({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" strokeWidth={2} {...s} className={className} aria-hidden>
      <path d="M4 4l16 16M20 4 4 20" />
    </svg>
  );
}

export function CircleDot({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" className={className} aria-hidden>
      <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth={1.6} />
      <circle cx="12" cy="12" r="3.2" fill="currentColor" />
    </svg>
  );
}

export function MenuIcon({ className = "" }: P) {
  return (
    <svg viewBox="0 0 24 24" width="1em" height="1em" strokeWidth={2} {...s} className={className} aria-hidden>
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  );
}
