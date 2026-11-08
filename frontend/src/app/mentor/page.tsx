"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { EyeOff, GraduationCap, ShieldCheck } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, SkeletonRows } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { MentorReviewView, ReviewRequest } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { formatDate } from "@/lib/utils";

export default function MentorConsole() {
  const t = useTranslations("phase2.mentor");
  const enabled = useFlag("MENTOR_REVIEW_ENABLED");
  const { user, ready } = useRequireAuth(["mentor", "faculty", "admin"]);

  if (!ready || !user) return <FullPageLoader label="Opening mentor console" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Mentor" title={t("title")} subtitle={t("subtitle")} />
      {!enabled ? (
        <EmptyState title={t("title")} body="Mentor review is switched off in this environment." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <Onboarding />
            <Conflicts />
          </div>
          <div className="lg:col-span-7">
            <Queue />
          </div>
        </div>
      )}
    </AppShell>
  );
}

function Onboarding() {
  const t = useTranslations("phase2.mentor");
  const queryClient = useQueryClient();
  const profileQuery = useQuery<Record<string, unknown> | null>({
    queryKey: ["mentor-profile"],
    queryFn: phase2Api.mentorProfile,
  });
  const [headline, setHeadline] = useState("");
  const [cap, setCap] = useState(5);
  const [scores, setScores] = useState<string[]>(["", "", "", "", ""]);

  const apply = useMutation({
    mutationFn: () =>
      phase2Api.applyMentor({
        headline,
        kind: "faculty",
        languages: ["en", "hi"],
        branches: ["CSE", "IT"],
        topics: ["technical", "hr"],
        weekly_cap: cap,
        timezone: "Asia/Kolkata",
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["mentor-profile"] }),
  });
  const conduct = useMutation({
    mutationFn: () => phase2Api.acceptConduct(),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["mentor-profile"] }),
  });
  const calibration = useMutation({
    mutationFn: () =>
      phase2Api.calibrate(
        scores.map((value) => ({ overall: Number(value) || 0 })),
      ),
  });

  const profile = profileQuery.data;
  const status = String(profile?.verification_status ?? "pending");
  const acceptedConduct = Boolean(profile?.code_of_conduct_accepted_at);

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{t("apply")}</CardTitle>
          <CardDescription>
            {t("status.pending")} · {t("status.approved")}
          </CardDescription>
        </div>
        <GraduationCap className="size-4 text-primary" />
      </CardHeader>
      <CardContent className="space-y-3">
        <Badge variant={status === "approved" ? "success" : "warning"}>
          {t(`status.${status}` as never)}
        </Badge>
        <div>
          <Label htmlFor="headline">Headline</Label>
          <Input
            id="headline"
            value={headline}
            onChange={(event) => setHeadline(event.target.value)}
            placeholder="Backend systems and interview coaching"
          />
        </div>
        <div>
          <Label htmlFor="cap">{t("weeklyCap")}</Label>
          <Input
            id="cap"
            type="number"
            min={1}
            max={20}
            value={cap}
            onChange={(event) => setCap(Number(event.target.value) || 5)}
          />
        </div>
        <Button size="sm" loading={apply.isPending} onClick={() => apply.mutate()}>
          {t("apply")}
        </Button>

        <div className="rounded-xl border border-border bg-surface/40 p-3">
          <p className="flex items-center gap-2 text-xs font-semibold">
            <ShieldCheck className="size-3.5 text-success" /> {t("conduct")}
          </p>
          <p className="mt-1 text-[11px] text-muted">{t("conductBody")}</p>
          <Button
            size="sm"
            variant={acceptedConduct ? "secondary" : "default"}
            className="mt-2"
            disabled={acceptedConduct}
            loading={conduct.isPending}
            onClick={() => conduct.mutate()}
          >
            {acceptedConduct ? "Accepted" : t("acceptConduct")}
          </Button>
        </div>

        <div className="rounded-xl border border-border bg-surface/40 p-3">
          <p className="text-xs font-semibold">{t("calibration")}</p>
          <p className="mt-1 text-[11px] text-muted">{t("calibrationBody")}</p>
          <div className="mt-2 grid grid-cols-5 gap-1">
            {scores.map((value, index) => (
              <Input
                key={index}
                aria-label={`${t("calibrationScore")} ${index + 1}`}
                type="number"
                min={0}
                max={100}
                value={value}
                onChange={(event) => {
                  const next = [...scores];
                  next[index] = event.target.value;
                  setScores(next);
                }}
              />
            ))}
          </div>
          <Button
            size="sm"
            className="mt-2"
            loading={calibration.isPending}
            onClick={() => calibration.mutate()}
          >
            {t("runCalibration")}
          </Button>
          {calibration.data ? (
            <p
              className={
                calibration.data.passed ? "mt-2 text-[11px] text-success" : "mt-2 text-[11px] text-warning"
              }
            >
              {calibration.data.message}
            </p>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}

function Conflicts() {
  const t = useTranslations("phase2.mentor");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("conflicts")}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-[11px] text-muted">{t("conflictHint")}</p>
      </CardContent>
    </Card>
  );
}

function Queue() {
  const t = useTranslations("phase2.mentor");
  const queueQuery = useQuery<ReviewRequest[]>({
    queryKey: ["mentor-queue"],
    queryFn: phase2Api.mentorQueue,
  });
  const [openId, setOpenId] = useState<string | null>(null);

  if (queueQuery.isLoading) return <SkeletonRows rows={3} />;
  if (queueQuery.isError) {
    return (
      <ErrorState
        message={(queueQuery.error as Error).message}
        onRetry={() => void queueQuery.refetch()}
      />
    );
  }
  const rows = queueQuery.data ?? [];
  if (rows.length === 0) return <EmptyState title={t("none")} />;

  return (
    <div className="space-y-3">
      <CardTitle className="text-sm">{t("queue")}</CardTitle>
      {rows.map((row) => (
        <Card key={row.id}>
          <CardHeader>
            <div>
              <CardTitle className="text-sm">
                {row.reason.replace(/_/g, " ")} · {row.language.toUpperCase()}
              </CardTitle>
              <CardDescription>
                {row.branch ?? "—"} · {row.expires_at ? formatDate(row.expires_at) : "—"}
              </CardDescription>
            </div>
            <Badge variant={row.status === "submitted" ? "success" : "accent"}>{row.status}</Badge>
          </CardHeader>
          <CardContent>
            {row.status === "assigned" ? (
              <Button size="sm" onClick={() => setOpenId(openId === row.id ? null : row.id)}>
                <EyeOff /> {openId === row.id ? "Close" : "Open blind review"}
              </Button>
            ) : null}
            {openId === row.id ? <BlindReview requestId={row.id} /> : null}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function BlindReview({ requestId }: { requestId: string }) {
  const t = useTranslations("phase2.reviews");
  const queryClient = useQueryClient();
  const viewQuery = useQuery<MentorReviewView>({
    queryKey: ["mentor-review", requestId],
    queryFn: () => phase2Api.mentorReview(requestId),
  });
  const [scores, setScores] = useState<Record<string, number>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [comments, setComments] = useState("");

  const submit = useMutation({
    mutationFn: () =>
      phase2Api.submitBlindScore(
        requestId,
        Object.entries(scores).map(([key, score]) => ({
          key,
          score,
          note: notes[key] || "Scored from the transcript.",
        })),
        comments,
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["mentor-queue"] });
      void queryClient.invalidateQueries({ queryKey: ["mentor-review", requestId] });
    },
  });

  useEffect(() => {
    if (viewQuery.data) {
      setScores((current) => {
        if (Object.keys(current).length) return current;
        return Object.fromEntries(viewQuery.data!.rubric.criteria.map((item) => [item.key, 6]));
      });
    }
  }, [viewQuery.data]);

  if (viewQuery.isLoading) return <SkeletonRows rows={2} />;
  if (viewQuery.isError) return <ErrorState message={(viewQuery.error as Error).message} />;
  const view = viewQuery.data;
  if (!view) return null;

  return (
    <div className="mt-3 space-y-3">
      <p className="flex items-center gap-2 rounded-xl border border-accent/30 bg-accent/5 px-3 py-2 text-[11px] text-accent">
        <EyeOff className="size-3.5" aria-hidden /> {t("blindNote")}
      </p>
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          {t("resume")}
        </p>
        <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded-xl border border-border/70 bg-surface/40 p-2 text-[11px] text-muted">
          {view.resume_excerpt || "—"}
        </pre>
      </div>
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          {t("transcript")}
        </p>
        <div className="mt-1 max-h-72 space-y-2 overflow-auto rounded-xl border border-border/70 bg-surface/40 p-2">
          {view.transcript.map((turn) => (
            <p key={turn.idx} className="text-[11px]">
              <span className="font-semibold capitalize text-accent">{turn.speaker}: </span>
              {turn.content}
            </p>
          ))}
        </div>
      </div>
      <div>
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
          {t("rubric")}
        </p>
        <div className="mt-1 space-y-2">
          {view.rubric.criteria.map((criterion) => (
            <div key={criterion.key} className="rounded-xl border border-border/70 p-2">
              <p className="flex items-center justify-between text-[11px] font-medium">
                {criterion.label}
                <span className="text-muted">{Math.round(criterion.weight * 100)}%</span>
              </p>
              <div className="mt-1 flex items-center gap-2">
                <input
                  type="range"
                  min={0}
                  max={10}
                  value={scores[criterion.key] ?? 6}
                  onChange={(event) =>
                    setScores((current) => ({
                      ...current,
                      [criterion.key]: Number(event.target.value),
                    }))
                  }
                  className="flex-1 accent-[hsl(var(--primary))]"
                  aria-label={criterion.label}
                />
                <span className="w-6 text-right font-display text-sm font-semibold">
                  {scores[criterion.key] ?? 6}
                </span>
              </div>
              <Input
                className="mt-1"
                placeholder={t("note")}
                value={notes[criterion.key] ?? ""}
                onChange={(event) =>
                  setNotes((current) => ({ ...current, [criterion.key]: event.target.value }))
                }
              />
            </div>
          ))}
        </div>
      </div>
      <div>
        <Label htmlFor="mentor-comments">Overall comment</Label>
        <textarea
          id="mentor-comments"
          value={comments}
          onChange={(event) => setComments(event.target.value)}
          rows={3}
          className="mt-1 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
        />
      </div>
      <Button size="sm" loading={submit.isPending} onClick={() => submit.mutate()}>
        {t("submit")}
      </Button>
      {submit.isSuccess ? (
        <p className="text-[11px] text-success">{t("submitted")}</p>
      ) : null}
    </div>
  );
}
