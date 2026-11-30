"use client";

import { useState } from "react";

import { useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ErrorNote, Field, Input, PageHeader, Select, Table, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin, type AdminUser } from "@/lib/adminApi";

const ROLES: [string, string][] = [
  ["admin", "Admin — everything, incl. users"],
  ["editor", "Editor — edit catalog"],
  ["viewer", "Viewer — read only"],
];

export default function UsersPage() {
  const me = useCurrentUser();
  const { data, error, reload } = useAdmin<AdminUser[]>("/users");
  const [err, setErr] = useState<string | null>(null);

  const update = async (id: string, json: Record<string, unknown>) => {
    setErr(null);
    try {
      await adminFetch(`/users/${id}`, { method: "PATCH", json });
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  if (me?.role !== "admin") return <ErrorNote error="Only admins can manage users." />;

  return (
    <>
      <PageHeader title="Users" />
      <ErrorNote error={error ?? err} />
      <form
        className="mb-8 grid gap-3 border border-line p-4 md:grid-cols-4"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          const target = e.currentTarget;
          setErr(null);
          try {
            await adminFetch("/users", {
              json: { email: f.get("email"), full_name: f.get("full_name") || null, role: f.get("role"), password: f.get("password") },
            });
            target.reset();
            await reload();
          } catch (e2) {
            setErr(e2 instanceof Error ? e2.message : String(e2));
          }
        }}
      >
        <Field label="Email"><Input name="email" type="email" required /></Field>
        <Field label="Name"><Input name="full_name" /></Field>
        <Field label="Role"><Select name="role" defaultValue="editor" options={ROLES} /></Field>
        <Field label="Initial password" hint="At least 12 characters. Share it privately.">
          <Input name="password" type="password" minLength={12} required autoComplete="new-password" />
        </Field>
        <Button type="submit" className="md:col-span-4 md:justify-self-start">Add user</Button>
      </form>
      {data && (
        <Table head={["User", "Role", "Status", "Last sign-in", ""]}>
          {data.map((u) => (
            <tr key={u.id}>
              <td className="px-3 py-2">{u.email}{u.full_name && <span className="ms-2 text-ink-muted">{u.full_name}</span>}</td>
              <td className="px-3 py-2">
                <Select aria-label={`Role of ${u.email}`} value={u.role} disabled={u.id === me.id} onChange={(e) => update(u.id, { role: e.target.value })} options={ROLES.map(([r]) => r)} className="w-28" />
              </td>
              <td className="px-3 py-2"><Badge value={u.is_active ? "active" : "inactive"} /></td>
              <td className="px-3 py-2 text-xs text-ink-muted">{fmtDate(u.last_login_at)}</td>
              <td className="px-3 py-2 text-xs">
                {u.id !== me.id && (
                  <button className="underline" onClick={() => update(u.id, { is_active: !u.is_active })}>
                    {u.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}
