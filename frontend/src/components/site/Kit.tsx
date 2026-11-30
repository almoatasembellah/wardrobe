import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";

import { ArrowRight, ArrowUpRight } from "./Marks";

type Variant = "dark" | "light" | "outline";

function PillInner({ children, variant, arrow }: { children: ReactNode; variant: Variant; arrow?: "right" | "up-right" }) {
  return (
    <span className={`pill pill-${variant} ${arrow ? "has-arrow" : ""}`}>
      {children}
      {arrow && (
        <span className="pill-badge">
          {arrow === "right" ? <ArrowRight className="go-right flip" /> : <ArrowUpRight className="go-up flip" />}
        </span>
      )}
    </span>
  );
}

/** Pill link: springs to 1.04 on hover; the arrow badge nudges. */
export function PillLink({
  href,
  children,
  variant = "dark",
  arrow,
}: {
  href: string;
  children: ReactNode;
  variant?: Variant;
  arrow?: "right" | "up-right";
}) {
  return (
    <Link href={href} className="pill-root">
      <PillInner variant={variant} arrow={arrow}>
        {children}
      </PillInner>
    </Link>
  );
}

export { PillInner };

export function Eyebrow({ children, light = false, className = "" }: { children: ReactNode; light?: boolean; className?: string }) {
  return <p className={`eyebrow ${light ? "is-light" : ""} ${className}`}>{children}</p>;
}

type Tag = "h1" | "h2" | "h3" | "p";

/** Heading that reveals line by line from a clip. Pass lines, or one string (wraps naturally). */
export function SplitLines({
  as: As = "h2",
  lines,
  className = "",
  delay = 0,
  stagger = 0,
  gate = false,
}: {
  as?: Tag;
  lines: string[];
  className?: string;
  delay?: number;
  stagger?: number;
  gate?: boolean;
}) {
  return (
    <As
      data-split=""
      data-gate={gate ? "" : undefined}
      className={className}
      style={{ "--d": `${delay}ms`, "--stagger": `${stagger}ms` } as CSSProperties}
    >
      {lines.map((line, i) => (
        <span key={i} className="split-line" style={{ "--li": i } as CSSProperties}>
          <span>{line}</span>
        </span>
      ))}
    </As>
  );
}

/** Statement that reveals word by word (35ms stagger). `muted` words follow in grey. */
export function SplitWords({ text, muted = "", className = "" }: { text: string; muted?: string; className?: string }) {
  const words = text.split(" ").filter(Boolean);
  const mutedWords = muted.split(" ").filter(Boolean);
  return (
    <h2 data-split="" className={className}>
      {words.map((w, i) => (
        <span key={`a${i}`} className="split-word" style={{ "--wi": i } as CSSProperties}>
          {w}{" "}
        </span>
      ))}
      {mutedWords.map((w, i) => (
        <span
          key={`b${i}`}
          className="split-word text-[var(--muted-display)]"
          style={{ "--wi": words.length + i } as CSSProperties}
        >
          {w}{" "}
        </span>
      ))}
    </h2>
  );
}

/** Wrapper that fades/slides in once on view. */
export function Reveal({
  children,
  as: As = "div",
  kind = "up",
  y = 16,
  delay = 0,
  gate = false,
  className = "",
  style,
}: {
  children: ReactNode;
  as?: "div" | "li" | "p" | "section";
  kind?: "up" | "fade" | "scale";
  y?: number;
  delay?: number;
  gate?: boolean;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <As
      data-reveal={kind}
      data-gate={gate ? "" : undefined}
      className={className}
      style={{ "--d": `${delay}ms`, ...(kind === "up" ? { "--from": `translateY(${y}px)` } : {}), ...style } as CSSProperties}
    >
      {children}
    </As>
  );
}
