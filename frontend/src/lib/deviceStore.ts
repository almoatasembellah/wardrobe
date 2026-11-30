"use client";

import { useSyncExternalStore } from "react";

/**
 * Small per-device stores (cart, Fit ID) kept in the browser's localStorage.
 * Every read/write is guarded: private mode or blocked storage falls back to memory, so the
 * page keeps working (the data just isn't remembered after closing the tab).
 */
function createStore<T>(key: string, initial: T) {
  let memory: T = initial;
  let loaded = false;
  const listeners = new Set<() => void>();

  const read = (): T => {
    if (loaded) return memory;
    loaded = true;
    try {
      const raw = window.localStorage.getItem(key);
      if (raw) memory = JSON.parse(raw) as T;
    } catch {
      /* storage blocked or bad JSON: keep the default */
    }
    return memory;
  };

  const write = (value: T) => {
    memory = value;
    loaded = true;
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* memory only */
    }
    listeners.forEach((l) => l());
  };

  if (typeof window !== "undefined") {
    window.addEventListener("storage", (e) => {
      if (e.key === key) {
        loaded = false;
        listeners.forEach((l) => l());
      }
    });
  }

  const subscribe = (l: () => void) => {
    listeners.add(l);
    return () => listeners.delete(l);
  };

  return {
    get: read,
    set: write,
    update: (fn: (v: T) => T) => write(fn(read())),
    use: (): T => useSyncExternalStore(subscribe, read, () => initial),
  };
}

// ---------- cart (One Order) ----------

export interface CartLine {
  slug: string;
  variantId: string | null;
  quantity: number;
  name: string;
  brand: string;
  brandSlug?: string;
  size: string | null;
  color: string | null;
  price: string | null;
  image: string | null;
}

const EMPTY_CART: CartLine[] = [];
export const cart = createStore<CartLine[]>("dolaba-cart", EMPTY_CART);

export function addToCart(line: CartLine) {
  cart.update((lines) => {
    const i = lines.findIndex((l) => l.slug === line.slug && l.variantId === line.variantId);
    if (i >= 0) {
      const next = [...lines];
      next[i] = { ...next[i], quantity: Math.min(20, next[i].quantity + line.quantity) };
      return next;
    }
    return [...lines, line];
  });
}

export function cartCount(lines: CartLine[]) {
  return lines.reduce((n, l) => n + l.quantity, 0);
}

// ---------- Fit ID ----------

export interface FitId {
  chest?: number;
  waist?: number;
  hip?: number;
  shoulder?: number;
  inseam?: number;
  foot_length?: number;
  height?: number;
  fit: "slim" | "regular" | "loose";
  gender?: "men" | "women";
  savedAt?: string;
}

export const fitId = createStore<FitId | null>("dolaba-fit-id", null);

export function fitBody(f: FitId) {
  const { chest, waist, hip, shoulder, inseam, foot_length } = f;
  return { chest, waist, hip, shoulder, inseam, foot_length };
}
