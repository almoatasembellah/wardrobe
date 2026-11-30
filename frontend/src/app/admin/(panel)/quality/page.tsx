"use client";

import Link from "next/link";
import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, ErrorNote, PageHeader, Pager, Select, Table, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin, type Page, type QualityIssue } from "@/lib/adminApi";

const TYPES = ["missing_attribute", "invalid_price", "broken_link", "duplicate_candidate", "stale_record", "low_confidence", "manual_review"];

export default function QualityPage() {
  const user = useCurrentUser();
  const [status, setStatus] = useState("open");
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, reload } = useAdmin<Page<QualityIssue>>(
    `/quality?status=${status}&page=${page}${type ? `&issue_type=${type}` : ""}`,
  );

  const resolve = async (id: string, next: "resolved" | "dismissed") => {
    const notes = prompt(next === "resolved" ? "What did you fix? (optional)" : "Why dismiss? (optional)") ?? undefined;
    await adminFetch(`/quality/${id}`, { method: "PATCH", json: { status: next, resolution_notes: notes || null } });
    await reload();
  };

  return (
    <>
      <PageHeader title="Data quality" />
      <p className="mb-4 text-sm text-ink-muted">
        Issues raised by the collection pipeline: missing attributes, invalid prices, broken links, duplicates, stale records.
      </p>
      <div className="mb-4 grid gap-2 md:grid-cols-3">
        <Select aria-label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} options={[["open", "Open"], ["in_progress", "In progress"], ["resolved", "Resolved"], ["dismissed", "Dismissed"]]} />
        <Select aria-label="Issue type" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }} options={[["", "All issue types"], ...TYPES.map((t) => [t, t.replace(/_/g, " ")] as [string, string])]} />
      </div>
      <ErrorNote error={error} />
      {data && data.items.length === 0 && (
        <p className="border border-line p-8 text-center text-sm text-ink-muted">
          No {status.replace("_", " ")} issues. They appear here once the collection pipeline starts writing products.
        </p>
      )}
      {data && data.items.length > 0 && (
        <>
          <Table head={["Product", "Issue", "Severity", "Details", "Raised", ""]}>
            {data.items.map((q) => (
              <tr key={q.id}>
                <td className="px-3 py-2">
                  <Link href={`/admin/products/${q.product_id}`} className="underline">{q.product_name}</Link>
                </td>
                <td className="px-3 py-2">{q.issue_type.replace(/_/g, " ")}</td>
                <td className="px-3 py-2"><Badge value={q.severity} /></td>
                <td className="max-w-64 px-3 py-2 text-xs text-ink-muted">
                  {q.details ? JSON.stringify(q.details) : "—"}
                  {q.resolution_notes && <p className="text-ink">Note: {q.resolution_notes}</p>}
                </td>
                <td className="px-3 py-2 text-xs text-ink-muted">{fmtDate(q.created_at)}</td>
                <td className="px-3 py-2 text-xs whitespace-nowrap">
                  {canEdit(user) && (q.status === "open" || q.status === "in_progress") && (
                    <span className="flex gap-3">
                      <button className="underline" onClick={() => resolve(q.id, "resolved")}>Resolve</button>
                      <button className="underline" onClick={() => resolve(q.id, "dismissed")}>Dismiss</button>
                    </span>
                  )}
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
