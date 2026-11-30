"use client";

import Link from "next/link";
import { useState } from "react";

import { JobSummary, isRunning, usePoll } from "@/components/admin/JobStatus";
import { ErrorNote, PageHeader, Pager, Select, Table, fmtDate } from "@/components/admin/ui";
import { useAdmin, type CrawlJob, type Page } from "@/lib/adminApi";

export default function CrawlJobsPage() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, reload } = useAdmin<Page<CrawlJob>>(`/crawl-jobs?page=${page}${status ? `&status=${status}` : ""}`);
  usePoll(!!data?.items.some(isRunning), reload);

  return (
    <>
      <PageHeader title="Collection jobs" />
      <p className="mb-4 text-sm text-ink-muted">
        Every product import from a brand&apos;s website. Start imports from a brand&apos;s page (Brands → brand → Sources &amp;
        product import). This page refreshes itself while a job is running.
      </p>
      <div className="mb-4 max-w-xs">
        <Select
          aria-label="Status"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          options={[["", "Any status"], "queued", "running", "succeeded", "partial", "failed"]}
        />
      </div>
      <ErrorNote error={error} />
      {data && data.items.length === 0 && (
        <p className="border border-line p-8 text-center text-sm text-ink-muted">No imports have run yet.</p>
      )}
      {data && data.items.length > 0 && (
        <>
          <Table head={["Brand / source", "Started", "Result"]}>
            {data.items.map((j) => (
              <tr key={j.id} className="align-top">
                <td className="px-3 py-2">
                  {j.brand_id ? (
                    <Link href={`/admin/brands/${j.brand_id}`} className="font-medium underline">
                      {j.brand_name}
                    </Link>
                  ) : (
                    "—"
                  )}
                  <p className="text-xs text-ink-muted">{j.source_url}</p>
                </td>
                <td className="px-3 py-2 text-xs whitespace-nowrap text-ink-muted">{fmtDate(j.started_at ?? j.created_at)}</td>
                <td className="px-3 py-2">
                  <JobSummary job={j} />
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
