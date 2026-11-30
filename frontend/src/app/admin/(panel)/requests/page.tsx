"use client";

import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, ErrorNote, PageHeader, Pager, Select, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin, type ContactRequest, type Page } from "@/lib/adminApi";

const TOPICS: Record<ContactRequest["topic"], string> = {
  brand_listing: "Brand listing",
  correction: "Correction / removal",
  other: "Other",
};

export default function RequestsPage() {
  const user = useCurrentUser();
  const [status, setStatus] = useState("new");
  const [page, setPage] = useState(1);
  const { data, error, reload } = useAdmin<Page<ContactRequest>>(
    `/requests?page=${page}${status ? `&status=${status}` : ""}`,
  );

  const mark = async (id: string, next: ContactRequest["status"]) => {
    await adminFetch(`/requests/${id}`, { method: "PATCH", json: { status: next } });
    await reload();
  };

  return (
    <>
      <PageHeader title="Requests" />
      <p className="mb-4 text-sm text-ink-muted">
        Messages sent from the site&apos;s Contact / &quot;List your brand&quot; form. Reply by email, then mark them handled.
      </p>
      <div className="mb-4 grid gap-2 md:grid-cols-3">
        <Select
          aria-label="Status"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          options={[["new", "New"], ["handled", "Handled"], ["spam", "Spam"], ["", "All"]]}
        />
      </div>
      <ErrorNote error={error} />
      {data && data.items.length === 0 && (
        <p className="border border-line p-8 text-center text-sm text-ink-muted">No {status || ""} requests.</p>
      )}
      {data && data.items.length > 0 && (
        <>
          <ul className="space-y-3">
            {data.items.map((r) => (
              <li key={r.id} className="border border-line p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="font-medium">
                      {r.name}{" "}
                      <a href={`mailto:${r.email}`} className="text-sm font-normal underline">
                        {r.email}
                      </a>
                    </p>
                    <p className="text-xs text-ink-muted">
                      {TOPICS[r.topic]}
                      {r.brand_name ? ` · ${r.brand_name}` : ""} · {r.locale.toUpperCase()} · {fmtDate(r.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    <Badge value={r.status} />
                    {canEdit(user) && r.status !== "handled" && (
                      <button className="underline" onClick={() => mark(r.id, "handled")}>
                        Mark handled
                      </button>
                    )}
                    {canEdit(user) && r.status !== "spam" && (
                      <button className="underline" onClick={() => mark(r.id, "spam")}>
                        Spam
                      </button>
                    )}
                    {canEdit(user) && r.status !== "new" && (
                      <button className="underline" onClick={() => mark(r.id, "new")}>
                        Reopen
                      </button>
                    )}
                  </div>
                </div>
                <p className="mt-3 whitespace-pre-wrap text-sm" dir="auto">
                  {r.message}
                </p>
              </li>
            ))}
          </ul>
          <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
        </>
      )}
    </>
  );
}
