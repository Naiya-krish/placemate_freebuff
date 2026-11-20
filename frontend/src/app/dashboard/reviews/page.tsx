"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Eye, GraduationCap, Star } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, ScoreDisclaimer, SectionLink, SkeletonRows } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { Interview, RevealPayload, ReviewRequest } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";

const STATUS_TONE: Record<string, "muted" | "accent" | "success" | "warning" | "danger"> = {
  queued: "warning",
  assigned: "accent",
  submitted: "success",
  expired: "muted",
  cancelled: "muted",
};

export default function ReviewsPage() {
  const t = useTranslations("phase2.reviews");
  const enabled = useFlag("HUMAN_MOCK_ENABLED");
  const { user, ready } = useRequireAuth(["student"]);
  const queryClient = useQueryClient();
  const [consent, setConsent] = useState(false);
  const [interviewId, setInterviewId] = useState("");

  const reviewsQuery = useQuery<ReviewRequest[]>({
    queryKey: ["reviews-mine"],
    queryFn: phase2Api.reviewsMine,
    enabled,
  });
  const queueQuery = useQuery({
    queryKey: ["review-queue"],
    queryFn: phase2Api.reviewQueue,
    enabled,
  });
  const interviewsQuery = useQuery<Interview[]>({
    queryKey: ["interviews"],
    queryFn: () => api.get<Interview[]>("/interviews"),
    enabled,
  });

  const request = useMutation({
    mutationFn: () => phase2Api.requestReview(interviewId, consent),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reviews-mine"] });
      void queryClient.invalidateQueries({ queryKey: ["review-queue"] });
    },
  });

  if (!ready || !user) return <FullPageLoader label="Opening reviews" />;

  const completed = (interviewsQuery.data ?? []).filter(
    (item) => item.status === "completed" && item.scoring_status === "scored",
  );

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Human review" title={t("title")} subtitle={t("subtitle")} />

      {!enabled ? (
        <EmptyState title={t("title")} body="Mentor review is switched off in this environment." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <div>
                <CardTitle>{t("request")}</CardTitle>
                <CardDescription>{t("blindNote")}</CardDescription>
              </div>
              <GraduationCap className="size-4 text-primary" />
            </CardHeader>
            <CardContent className="space-y-3">
              <select
                className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
                value={interviewId}
                onChange={(event) => setInterviewId(event.target.value)}
              >
                <option value="">Choose a scored interview</option>
                {completed.map((interview) => (
                  <option key={interview.id} value={interview.id}>
                    {interview.role.toUpperCase()} · {formatDate(interview.started_at)} ·{" "}
                    {Math.round(interview.overall_score ?? 0)}
                  </option>
                ))}
              </select>
              <label className="flex items-start gap-2 rounded-xl border border-border bg-surface/40 p-3 text-[11px]">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={consent}
                  onChange={(event) => setConsent(event.target.checked)}
                />
                <span>{t("requestConsent")}</span>
              </label>
              <Button
                className="w-full"
                disabled={!interviewId || !consent}
                loading={request.isPending}
                onClick={() => request.mutate()}
              >
                {t("request")}
              </Button>
              {request.isError ? (
                <p className="text-[11px] text-danger">{(request.error as Error).message}</p>
              ) : null}
              {queueQuery.data ? (
                <p className="text-[11px] text-muted">
                  {t("queue", {
                    queued: queueQuery.data.queued,
                    mentors: queueQuery.data.mentors,
                  })}
                  {queueQuery.data.estimated_wait_hours != null
                    ? ` · ${t("waitEstimate", { hours: queueQuery.data.estimated_wait_hours })}`
                    : ` · ${t("noMentor")}`}
                </p>
              ) : null}
            </CardContent>
          </Card>

          <div className="space-y-4 lg:col-span-7">
            {reviewsQuery.isLoading ? <SkeletonRows rows={2} /> : null}
            {reviewsQuery.isError ? (
              <ErrorState
                message={(reviewsQuery.error as Error).message}
                onRetry={() => void reviewsQuery.refetch()}
              />
            ) : null}
            {(reviewsQuery.data ?? []).length === 0 && !reviewsQuery.isLoading ? (
              <EmptyState
                title="No reviews yet"
                body="Request one above once an interview is scored."
              />
            ) : null}
            {(reviewsQuery.data ?? []).map((review) => (
              <Card key={review.id}>
                <CardHeader>
                  <div>
                    <CardTitle className="text-sm">
                      {review.status === "submitted" ? t("submitted") : t(`pending`)}
                    </CardTitle>
                    <CardDescription>
                      Interview {review.interview_id.slice(0, 8)} · {review.reason}
                    </CardDescription>
                  </div>
                  <Badge variant={STATUS_TONE[review.status] ?? "muted"}>{review.status}</Badge>
                </CardHeader>
                <CardContent className="space-y-2">
                  {review.disagreement_flag ? (
                    <p className="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] text-warning">
                      {t("disagreement")}
                    </p>
                  ) : null}
                  {review.status === "submitted" ? <Reveal requestId={review.id} /> : null}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}
    </AppShell>
  );
}

function Reveal({ requestId }: { requestId: string }) {
  const t = useTranslations("phase2.reviews");
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const revealQuery = useQuery<RevealPayload>({
    queryKey: ["reveal", requestId],
    queryFn: () => phase2Api.reveal(requestId),
    enabled: open,
  });
  const rate = useMutation({
    mutationFn: (value: number) => phase2Api.rateReview(requestId, value),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["reviews-mine"] }),
  });

  return (
    <div className="space-y-3">
      <Button size="sm" variant="secondary" onClick={() => setOpen((value) => !value)}>
        <Eye /> {t("reveal")}
      </Button>
      {open && revealQuery.data ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-border/70 bg-surface/40 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              {t("aiScore")}
            </p>
            <p className="font-display text-2xl font-semibold">
              {revealQuery.data.ai.overall ?? "—"}
            </p>
            {revealQuery.data.ai.criteria.map((criterion) => (
              <div key={criterion.key} className="mt-2">
                <p className="flex justify-between text-[11px]">
                  <span>{criterion.label}</span>
                  <span>{criterion.score}/10</span>
                </p>
                <Progress value={criterion.score * 10} className="h-1" label={criterion.label} />
              </div>
            ))}
          </div>
          <div className="rounded-xl border border-accent/30 bg-accent/5 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
              {t("humanScore")}
            </p>
            {revealQuery.data.human.map((entry, index) => (
              <div key={index} className="mt-1">
                <p className="font-display text-2xl font-semibold">{entry.overall ?? "—"}</p>
                <p className="mt-1 text-[11px] text-muted">{entry.comments}</p>
                {entry.criteria.map((criterion) => (
                  <p key={criterion.key} className="mt-1 flex justify-between text-[11px]">
                    <span>{criterion.label}</span>
                    <span>{criterion.score}/10</span>
                  </p>
                ))}
              </div>
            ))}
          </div>
          <div className="sm:col-span-2">
            <p className="text-[11px] font-semibold">{t("rate")}</p>
            <div className="mt-1 flex items-center gap-1">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => rate.mutate(value)}
                  aria-label={`${value} of 5`}
                  className="rounded-lg p-1 text-muted hover:text-warning"
                >
                  <Star className="size-4" />
                </button>
              ))}
              {rate.isSuccess ? (
                <span className="ml-2 text-[11px] text-success">{t("rateThanks")}</span>
              ) : null}
            </div>
          </div>
          <div className="sm:col-span-2">
            <ScoreDisclaimer />
            <SectionLink href={`/dashboard/interviews/${requestId}`}>Full report</SectionLink>
          </div>
        </div>
      ) : null}
    </div>
  );
}
