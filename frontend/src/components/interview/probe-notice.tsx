"use client";

import { useTranslations } from "next-intl";

import type { ProbeIntent } from "@/lib/types";

/**
 * Slice B3 — why a follow-up was asked.
 *
 * Two obligations, both about honesty rather than decoration:
 *
 * * the student is told **why** the interviewer probed (`probe.reason`), which turns an
 *   apparently random follow-up into coaching;
 * * if the interviewer invented a scenario, it is labelled **Hypothetical scenario**
 *   so the student never believes something was said to have happened in their project.
 *
 * It renders nothing when there is no probe intent, so a pre-B3 server (or the flag
 * being off) leaves the room exactly as it was. It never shows a classification label
 * or a score — probing is not evaluation.
 */
export function ProbeNotice({ probe }: { probe?: ProbeIntent }) {
  const t = useTranslations("interviews");
  if (!probe) return null;
  if (!probe.reason && !probe.hypothetical) return null;

  return (
    <div className="mt-2 space-y-1.5 border-t border-border/40 pt-2">
      {probe.hypothetical ? (
        <span
          data-testid="hypothetical-badge"
          className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold text-amber-600 dark:text-amber-400"
        >
          {t("hypotheticalBadge")}
        </span>
      ) : null}
      {probe.reason ? (
        <p data-testid="probe-reason" className="text-[11px] italic leading-snug text-muted">
          {t("whyThisFollowUp")}: {probe.reason}
        </p>
      ) : null}
    </div>
  );
}
