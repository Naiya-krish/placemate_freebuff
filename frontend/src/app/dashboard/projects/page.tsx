"use client";

/**
 * /dashboard/projects — structured project evidence (slice B2).
 *
 * Every number on this page is computed from the real `GET /projects` response: no
 * chart, streak or score is invented. The page exists to let a student confirm *what
 * they claim* about each project, because only a confirmed claim is ever used as
 * interview material — the resume alone is never treated as proof of ownership
 * (AGENTS.md §15).
 *
 * States: flag off → FeatureOff; loading → skeletons; 404 without a resume → an
 * empty state that points at the resume page; other errors → retryable ErrorState;
 * success → summary + one card per project, both themes, responsive.
 *
 * **Do not wrap this page in `<AppShell>`.** `app/dashboard/layout.tsx` already does,
 * and a second mount renders a duplicate header and nav (guarded by a test).
 */

import { useCallback, useId, useMemo, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import {
  CheckCircle2,
  ChevronDown,
  FolderKanban,
  Info,
  Pencil,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { ErrorState, PageHeading } from "@/components/app-shell";
import {
  EmptyState,
  FeatureOff,
  ScoreDisclaimer,
  SkeletonRows,
  StatTile,
} from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useRequireAuth } from "@/hooks/use-session";
import { ApiError, phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { ProjectArtefact, ProjectClaim, ProjectProfile } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Canonical order, mirrors ARTEFACTS in backend/app/models/project.py. */
const ARTEFACTS: ProjectArtefact[] = [
  "problem",
  "architecture",
  "stack",
  "database",
  "apis",
  "security",
  "error_handling",
  "deployment",
  "testing",
  "performance",
  "limitations",
  "tradeoffs",
  "future_work",
];

type Labels = (key: `artefactLabels.${ProjectArtefact}`) => string;

export default function ProjectsPage() {
  const t = useTranslations("projects");
  const enabled = useFlag("PROJECT_INTERVIEW_ENABLED");
  // The dashboard layout owns the shell and the auth gate (every sibling page does
  // the same), so this page renders its body only - wrapping it here would mount a
  // second header and nav.
  const { user, ready } = useRequireAuth();

  const query = useQuery<ProjectProfile[], ApiError>({
    queryKey: ["projects"],
    queryFn: () => phase2Api.projects(),
    // Wait for the session before firing: without a token the request is a 401 and
    // the error state would flash before the layout finishes restoring auth.
    enabled: enabled && ready && Boolean(user),
    // A missing resume is a normal state, not a transient failure; everything else
    // gets exactly one retry and then surfaces to the student.
    retry: (count, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
      return count < 1;
    },
  });

  const noResume = query.error instanceof ApiError && query.error.status === 404;

  return (
    <>
      <PageHeading eyebrow={t("eyebrow")} title={t("title")} subtitle={t("subtitle")} />
      {!enabled ? (
        <FeatureOff title={t("offTitle")} />
      ) : query.isLoading ? (
        <SkeletonRows rows={3} />
      ) : noResume ? (
        <EmptyState
          title={t("noResumeTitle")}
          body={t("noResumeBody")}
          action={
            <Button asChild variant="secondary" size="sm">
              <Link href="/dashboard/resume">{t("noResumeAction")}</Link>
            </Button>
          }
        />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => void query.refetch()} />
      ) : (query.data ?? []).length === 0 ? (
        <EmptyState
          title={t("empty")}
          body={t("emptyBody")}
          action={
            <Button asChild variant="secondary" size="sm">
              <Link href="/dashboard/resume">{t("noResumeAction")}</Link>
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          <ProjectsSummary profiles={query.data ?? []} />
          <p className="text-[11px] text-muted">
            <Info className="mr-1 inline size-3 align-[-2px] text-accent" aria-hidden />
            {t("practiseHint")}{" "}
            <Link
              href="/dashboard/interviews?focus=project"
              className="font-semibold text-accent underline-offset-4 hover:underline"
            >
              {t("practise")}
            </Link>
          </p>
          {(query.data ?? []).map((profile) => (
            <ProjectCard key={profile.id} profile={profile} />
          ))}
          <ScoreDisclaimer />
        </div>
      )}
    </>
  );
}

function useArtefactLabels(): Labels {
  const t = useTranslations("projects");
  return useCallback(
    (key: `artefactLabels.${ProjectArtefact}`) =>
      // next-intl types the key space loosely here; the keys exist in every locale.
      String(t(key as "artefactLabels.problem")),
    [t],
  );
}

function ProjectsSummary({ profiles }: { profiles: ProjectProfile[] }) {
  const t = useTranslations("projects");
  const confirmed = profiles.filter((p) => p.confirmed).length;
  const average = useMemo(() => {
    if (!profiles.length) return 0;
    return Math.round(
      (profiles.reduce((sum, p) => sum + p.completeness, 0) / profiles.length) * 100,
    );
  }, [profiles]);
  const gaps = profiles.reduce((sum, p) => sum + p.missing.length, 0);

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{t("summaryTitle")}</CardTitle>
          <CardDescription>{t("summaryBody")}</CardDescription>
        </div>
        <FolderKanban className="size-4 text-primary" aria-hidden />
      </CardHeader>
      <CardContent>
        <div className="grid gap-2 sm:grid-cols-3">
          <StatTile label={t("projects")} value={profiles.length} />
          <StatTile
            label={t("confirmed")}
            value={`${confirmed}/${profiles.length}`}
            tone={confirmed === profiles.length ? "success" : "warning"}
            hint={confirmed === profiles.length ? t("allConfirmed") : t("confirmHint")}
          />
          <StatTile
            label={t("coverage")}
            value={`${average}%`}
            tone={average >= 60 ? "success" : "default"}
            hint={t("gapsLeft", { count: gaps })}
          />
        </div>
        <Progress value={average} className="mt-3 h-2" label={t("coverage")} />

        {profiles.length > 1 ? (
          <div className="mt-3 flex flex-wrap items-center gap-1.5" aria-hidden>
            <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">
              {t("projects")}
            </span>
            {profiles.map((profile) => (
              <Badge
                key={profile.id}
                variant={profile.confirmed ? "success" : "muted"}
                className="text-[10px]"
              >
                {profile.name}
              </Badge>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function ProjectCard({ profile }: { profile: ProjectProfile }) {
  const t = useTranslations("projects");
  const labels = useArtefactLabels();
  const queryClient = useQueryClient();
  const editsId = useId();
  const [open, setOpen] = useState(!profile.confirmed);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Partial<Record<ProjectArtefact, string>>>({});

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["projects"] });

  const confirm = useMutation({
    mutationFn: () =>
      phase2Api.confirmProject(
        profile.id,
        Object.fromEntries(Object.entries(draft).map(([key, text]) => [key, { text: text ?? "" }])),
      ),
    onSuccess: () => {
      setEditing(false);
      setDraft({});
      refresh();
    },
  });

  const remove = useMutation({
    mutationFn: () => phase2Api.deleteProject(profile.id),
    onSuccess: refresh,
  });

  const pct = Math.round(profile.completeness * 100);

  return (
    <Card className={cn(profile.confirmed && "border-success/25")}>
      <CardHeader>
        <div className="min-w-0">
          <CardTitle className="flex flex-wrap items-center gap-2">
            <span className="truncate">{profile.name}</span>
            {profile.confirmed ? (
              <Badge variant="success" className="shrink-0 text-[10px]">
                <CheckCircle2 className="mr-1 inline size-3" aria-hidden />
                {t("confirmedBadge")}
              </Badge>
            ) : (
              <Badge variant="warning" className="shrink-0 text-[10px]">
                {t("unconfirmedBadge")}
              </Badge>
            )}
          </CardTitle>
          <CardDescription>
            {t("artefactCount", { count: profile.artefacts.length })}
            {profile.unverified.length
              ? ` · ${t("claimsToProve", { count: profile.unverified.length })}`
              : ""}
          </CardDescription>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-expanded={open}
            aria-controls={editsId}
            onClick={() => setOpen((value) => !value)}
            title={open ? t("hideDetail") : t("showDetail")}
          >
            <ChevronDown
              className={cn("size-4 transition-transform", open && "rotate-180")}
              aria-hidden
            />
            <span className="sr-only">{open ? t("hideDetail") : t("showDetail")}</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => remove.mutate()}
            loading={remove.isPending}
            title={t("delete")}
          >
            <Trash2 className="size-4" aria-hidden />
            <span className="sr-only">{t("delete")}</span>
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        <div>
          <div className="mb-1 flex items-center justify-between text-[11px] text-muted">
            <span>{t("coverage")}</span>
            <span className="font-display font-semibold text-fg">{pct}%</span>
          </div>
          <Progress value={pct} className="h-1.5" label={t("coverage")} />
        </div>

        {profile.unverified.length ? (
          <div className="rounded-xl border border-accent/25 bg-accent/5 p-3">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold text-fg">
              <ShieldCheck className="size-3.5 text-accent" aria-hidden />
              {t("unverifiedTitle")}
            </p>
            <p className="mt-1 text-[11px] text-muted">{t("unverifiedBody")}</p>
            <ul className="mt-1.5 space-y-0.5">
              {profile.unverified.slice(0, 3).map((claim) => (
                <li key={claim} className="truncate text-[11px] text-muted">
                  · {claim}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {open ? (
          <div id={editsId} className="space-y-2">
            {ARTEFACTS.map((artefact) => {
              const claim: ProjectClaim | undefined = profile.claims[artefact];
              const text = claim?.text ?? "";
              const missing = !text;
              const label = labels(`artefactLabels.${artefact}`);
              return (
                <div
                  key={artefact}
                  className={cn(
                    "rounded-xl border p-2.5",
                    missing
                      ? "border-dashed border-border/70 bg-surface/20"
                      : "border-border/70 bg-surface/30",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[11px] font-semibold">{label}</p>
                    <SourceBadge source={claim?.source} />
                  </div>
                  {editing ? (
                    <textarea
                      value={draft[artefact] ?? text}
                      onChange={(event) =>
                        setDraft((current) => ({ ...current, [artefact]: event.target.value }))
                      }
                      rows={2}
                      maxLength={600}
                      className="mt-1.5 w-full rounded-lg border border-border bg-card px-2 py-1.5 text-[11px] text-fg"
                      placeholder={t("claimPlaceholder")}
                      aria-label={label}
                    />
                  ) : (
                    <p className="mt-1 text-[11px] text-muted">
                      {missing ? t("notClaimed") : text}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-2 pt-1">
          {editing ? (
            <>
              <Button size="sm" loading={confirm.isPending} onClick={() => confirm.mutate()}>
                {t("saveAndConfirm")}
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setEditing(false);
                  setDraft({});
                }}
              >
                {t("cancel")}
              </Button>
            </>
          ) : (
            <>
              <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                <Pencil className="size-3.5" aria-hidden /> {t("editClaims")}
              </Button>
              {!profile.confirmed ? (
                <Button size="sm" loading={confirm.isPending} onClick={() => confirm.mutate()}>
                  <CheckCircle2 className="size-3.5" aria-hidden /> {t("confirm")}
                </Button>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
                  <RefreshCw className="size-3.5" aria-hidden /> {t("update")}
                </Button>
              )}
              <Button size="sm" variant="ghost" asChild>
                <Link href={"/dashboard/interviews?focus=project"}>
                  <RefreshCw className="size-3.5" aria-hidden /> {t("practise")}
                </Link>
              </Button>
            </>
          )}
        </div>

        {confirm.isError ? (
          <p className="text-[11px] text-danger" role="alert">
            {(confirm.error as Error).message || t("saveFailed")}
          </p>
        ) : null}
        {remove.isError ? (
          <p className="text-[11px] text-danger" role="alert">
            {(remove.error as Error).message || t("deleteFailed")}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

function SourceBadge({ source }: { source?: string }) {
  const t = useTranslations("projects");
  if (source === "student") {
    return (
      <Badge variant="success" className="shrink-0 text-[9px]" title={t("sourceStudent")}>
        {t("sourceStudent")}
      </Badge>
    );
  }
  if (source === "resume") {
    return (
      <Badge variant="muted" className="shrink-0 text-[9px]" title={t("sourceResume")}>
        {t("sourceResume")}
      </Badge>
    );
  }
  if (source === "inferred") {
    return (
      <Badge variant="warning" className="shrink-0 text-[9px]" title={t("inferredBadge")}>
        {t("inferredBadge")}
      </Badge>
    );
  }
  return null;
}
