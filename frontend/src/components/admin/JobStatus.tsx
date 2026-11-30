"use client";

import { useEffect } from "react";

import { Badge, fmtDate } from "@/components/admin/ui";
import type { CrawlJob } from "@/lib/adminApi";

export const isRunning = (j: CrawlJob | null | undefined) => j?.status === "queued" || j?.status === "running";

/** One-line summary of an import job's outcome. */
export function JobSummary({ job }: { job: CrawlJob }) {
  const st = job.stats ?? {};
  const parts = [
    ["created", "new"],
    ["updated", "updated"],
    ["unchanged", "unchanged"],
    ["skipped", "skipped"],
    ["marked_unavailable", "marked unavailable"],
  ]
    .filter(([k]) => typeof st[k] === "number" && (st[k] as number) > 0)
    .map(([k, label]) => `${st[k]} ${label}`);
  return (
    <div className="space-y-1 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <Badge value={job.status} />
        <span className="text-ink-muted">
          {isRunning(job)
            ? `${job.products_discovered} found so far…`
            : `${fmtDate(job.finished_at)} · ${job.products_discovered} found`}
        </span>
      </div>
      {parts.length > 0 && <p>{parts.join(" · ")}</p>}
      {st.truncated === true && (
        <p className="text-xs text-warn">Stopped at the product limit — raise it to import the rest.</p>
      )}
      {job.error_summary && (
        <pre tabIndex={0} className="max-h-32 overflow-auto whitespace-pre-wrap bg-red-50 p-2 text-xs text-sale">{job.error_summary}</pre>
      )}
    </div>
  );
}

/** Re-run `reload` every 2.5 s while `active` is true (an import is running). */
export function usePoll(active: boolean, reload: () => void) {
  useEffect(() => {
    if (!active) return;
    const t = setInterval(reload, 2500);
    return () => clearInterval(t);
  }, [active, reload]);
}
