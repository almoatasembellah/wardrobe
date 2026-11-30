import type Lenis from "lenis";

/** One Lenis instance for the public site, plus a counted scroll lock for overlays. */
let lenis: Lenis | null = null;
let locks = 0;

export function setLenis(instance: Lenis | null) {
  lenis = instance;
}

export function stopScroll() {
  locks += 1;
  lenis?.stop();
  document.documentElement.style.overflow = "hidden";
}

export function startScroll() {
  locks = Math.max(0, locks - 1);
  if (locks > 0) return;
  lenis?.start();
  document.documentElement.style.removeProperty("overflow");
}

/** Smooth-scroll to an element id on this page. Returns false when it is not on this page. */
export function scrollToId(id: string): boolean {
  const el = document.getElementById(id);
  if (!el) return false;
  if (lenis) lenis.scrollTo(el, { duration: 1.2 });
  else window.scrollTo({ top: el.getBoundingClientRect().top + window.pageYOffset, behavior: "smooth" });
  return true;
}

export type RequestTopic = "brand_listing" | "correction" | "other";

export function openRequest(topic: RequestTopic = "other") {
  window.dispatchEvent(new CustomEvent("dolaba:request", { detail: { topic } }));
}

export function openMenu() {
  window.dispatchEvent(new Event("dolaba:menu"));
}
