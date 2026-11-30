"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, ErrorNote, Field, Input } from "@/components/admin/ui";
import { adminFetch } from "@/lib/adminApi";

export default function AdminLogin() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface px-4">
      <form
        className="w-full max-w-sm space-y-5 border border-line bg-bg p-8"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          setBusy(true);
          setError(null);
          try {
            await adminFetch("/auth/login", {
              json: { email: f.get("email"), password: f.get("password") },
            });
            router.replace("/admin");
          } catch (err) {
            setError(err instanceof Error ? err.message : "Sign-in failed");
          } finally {
            setBusy(false);
          }
        }}
      >
        <div>
          <p className="text-xl font-semibold tracking-[0.35em]">WARDROBE</p>
          <p className="text-sm text-ink-muted">Admin dashboard</p>
        </div>
        <Field label="Email">
          <Input name="email" type="email" autoComplete="username" required autoFocus />
        </Field>
        <Field label="Password">
          <Input name="password" type="password" autoComplete="current-password" required />
        </Field>
        <ErrorNote error={error} />
        <Button type="submit" disabled={busy} className="w-full py-2.5">
          {busy ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </main>
  );
}
