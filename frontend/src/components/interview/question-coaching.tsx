"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ChevronDown, Quote, Target } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { QuestionScore } from "@/lib/types";
import { cn, roundLabel, scoreTone } from "@/lib/utils";

/**
 * Slice B4 — per-question coaching.
 *
 * Three rules, all about not misleading the student:
 *
 * * this is **not** the interview score. The heading says so, every row carries a
 *   "coaching only" badge, and no value here is summed into the number above it;
 * * every criterion shows the **quote** it is based on, so a claim about the answer
 *   can be checked against what the student actually wrote;
 * * a model answer is labelled **reviewed** or **guidance** — the student must never
 *   be told that generated text came from the question bank.
 *
 * Renders nothing when there is no coaching, so a pre-B4 server or the flag being off
 * leaves the report exactly as it was.
 */
export function QuestionCoaching({ items }: { items?: QuestionScore[] }) {
  const t = useTranslations("feedback");
  const [openId, setOpenId] = useState<string | null>(null);
  if (!items || items.length === 0) return null;

  return (
    <section data-testid="question-coaching" className="mb-4">
      <div className="mb-2 flex flex-col gap-0.5">
        <h2 className="font-display text-sm font-semibold">{t("coachingTitle")}</h2>
        <p className="text-[10px] leading-snug text-muted">{t("coachingHint")}</p>
      </div>
      <div className="space-y-2">
        {items.map((item) => {
          const open = openId === item.answer_turn_id;
          const failed = item.status === "failed";
          return (
            <div
              key={item.answer_turn_id}
              data-testid="coaching-item"
              className="rounded-xl border border-border bg-surface/35"
            >
              <button
                type="button"
                aria-expanded={open}
                aria-controls={`coaching-panel-${item.answer_turn_id}`}
                onClick={() => setOpenId(open ? null : item.answer_turn_id)}
                className="flex w-full items-start justify-between gap-3 p-3 text-left"
              >
                <div className="min-w-0">
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <span className="text-[9px] font-semibold uppercase tracking-wider text-muted">
                      Q{item.position} · {roundLabel(item.round)}
                    </span>
                    <Badge variant="muted" className="px-1.5 py-0 text-[8px]">
                      {t("coachingOnly")}
                    </Badge>
                  </div>
                  <p className="line-clamp-2 text-xs leading-relaxed">
                    {item.question || t("coachingNoQuestion")}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {failed ? (
                    <Badge variant="warning" className="px-1.5 py-0 text-[8px]">
                      {t("coachingFailed")}
                    </Badge>
                  ) : (
                    <span
                      className={cn(
                        "font-display text-sm font-semibold",
                        scoreTone(item.score),
                      )}
                    >
                      {item.score}
                    </span>
                  )}
                  <ChevronDown
                    className={cn("size-4 text-muted transition-transform", open && "rotate-180")}
                    aria-hidden
                  />
                </div>
              </button>

              {open ? (
                <div
                  id={`coaching-panel-${item.answer_turn_id}`}
                  className="space-y-3 border-t border-border/60 p-3"
                >
                  {item.criteria.map((criterion) => (
                    <div key={criterion.key} className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-[11px] font-semibold">{criterion.key.replace(/_/g, " ")}</p>
                        <span className="font-display text-[11px] text-muted">
                          {criterion.score}/10
                        </span>
                      </div>
                      <blockquote className="flex gap-1.5 rounded-lg border-l-2 border-accent/40 bg-accent/5 px-2 py-1.5 text-[11px] italic leading-relaxed text-muted">
                        <Quote className="mt-0.5 size-3 shrink-0 text-accent" aria-hidden />
                        <span>{criterion.quote}</span>
                      </blockquote>
                      <p className="text-[11px] leading-relaxed text-muted">{criterion.note}</p>
                    </div>
                  ))}

                  {item.missed.length ? (
                    <div>
                      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-muted">
                        {t("coachingMissed")}
                      </p>
                      <ul className="space-y-1">
                        {item.missed.map((point) => (
                          <li key={point} className="flex gap-2 text-[11px] leading-relaxed text-muted">
                            <Target className="mt-0.5 size-3 shrink-0 text-primary" aria-hidden />
                            {point}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {item.model_answer ? (
                    <div>
                      <p className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted">
                        {t("coachingModelAnswer")}
                        <Badge variant="muted" className="px-1.5 py-0 text-[8px]">
                          {item.model_answer_source === "bank"
                            ? t("coachingFromBank")
                            : t("coachingGuidance")}
                        </Badge>
                      </p>
                      <p className="rounded-lg border border-border/60 bg-card/50 px-2.5 py-1.5 text-[11px] leading-relaxed text-muted">
                        {item.model_answer}
                      </p>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
    </section>
  );
}
