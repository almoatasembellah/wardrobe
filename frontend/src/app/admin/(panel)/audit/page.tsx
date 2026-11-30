"use client";

import { useState } from "react";

import { ErrorNote, PageHeader, Pager, Table, fmtDate } from "@/components/admin/ui";
import { useAdmin, type AuditEntry, type Page } from "@/lib/adminApi";

export default function AuditPage() {
  const [page, setPage] = useState(1);
  const { data, error } = useAdmin<Page<AuditEntry>>(`/audit?page=${page}`);

  return (
    <>
      <PageHeader title="Audit log" />
      <p className="mb-4 text-sm text-ink-muted">Every change made in the dashboard: who, what, and the before → after values.</p>
      <ErrorNote error={error} />
      {data && (
        <>
          <Table head={["When", "Who", "Action", "Changes"]}>
            {data.items.map((a) => (
              <tr key={a.id} className="align-top">
                <td className="px-3 py-2 text-xs whitespace-nowrap text-ink-muted">{fmtDate(a.created_at)}</td>
                <td className="px-3 py-2 text-xs">{a.user_email ?? "system / deleted user"}</td>
                <td className="px-3 py-2">
                  <code className="text-xs">{a.action}</code>
                </td>
                <td className="px-3 py-2 text-xs">
                  {a.changes
                    ? Object.entries(a.changes).map(([k, v]) => (
                        <div key={k}>
                          <span className="text-ink-muted">{k}:</span>{" "}
                          {Array.isArray(v) ? `${JSON.stringify(v[0])} → ${JSON.stringify(v[1])}` : JSON.stringify(v)}
                        </div>
                      ))
                    : "—"}
                </td>
              </tr>
            ))}
          </Table>
          <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
        </>
      )}
    </>
  );
}
