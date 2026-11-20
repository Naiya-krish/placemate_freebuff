"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, GitBranch, Sparkles, Waypoints } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, SkeletonRows } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { Resume, Track } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

export default function TracksPage() {
  const t = useTranslations("phase2.tracks");
  const enabled = useFlag("TRACKS_ENABLED");
  const { user, ready } = useRequireAuth();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);

  const tracksQuery = useQuery<Track[]>({
    queryKey: ["tracks"],
    queryFn: phase2Api.tracks,
    enabled,
  });
  const recommendedQuery = useQuery<Track | null>({
    queryKey: ["tracks-recommended"],
    queryFn: phase2Api.recommendedTrack,
    enabled,
  });

  const choose = useMutation({
    mutationFn: (slug: string) => phase2Api.selectTrack(slug),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tracks-recommended"] });
      void queryClient.invalidateQueries({ queryKey: ["auth"] });
      void queryClient.invalidateQueries({ queryKey: ["roadmap"] });
    },
  });

  if (!ready || !user) return <FullPageLoader label="Opening tracks" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Tracks" title={t("title")} subtitle={t("subtitle")} />

      {!enabled ? (
        <EmptyState title={t("title")} body="Tracks are switched off in this environment." />
      ) : (
        <div className="space-y-4">
          {recommendedQuery.data ? (
            <Card className="brand-border">
              <CardHeader>
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-primary">
                    {t("recommended")}
                  </p>
                  <CardTitle className="mt-1">{recommendedQuery.data.name}</CardTitle>
                  <CardDescription>{recommendedQuery.data.description}</CardDescription>
                </div>
                <Sparkles className="size-4 text-primary" />
              </CardHeader>
              <CardContent className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  loading={choose.isPending}
                  onClick={() => choose.mutate(recommendedQuery.data!.slug)}
                >
                  <Check /> {t("choose")}
                </Button>
                <span className="text-[11px] text-muted">
                  {recommendedQuery.data.roadmap_role_slug}
                </span>
              </CardContent>
            </Card>
          ) : null}

          {tracksQuery.isLoading ? <SkeletonRows rows={4} /> : null}
          {tracksQuery.isError ? (
            <ErrorState
              message={(tracksQuery.error as Error).message}
              onRetry={() => void tracksQuery.refetch()}
            />
          ) : null}

          <div className="grid gap-4 md:grid-cols-2">
            {(tracksQuery.data ?? []).map((track) => {
              const current = user.branch_track === track.slug;
              const active = selected === track.slug;
              return (
                <Card
                  key={track.slug}
                  className={cn("transition-colors", current && "border-primary/50")}
                >
                  <CardHeader>
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <Waypoints className="size-4 text-accent" aria-hidden />
                        {track.name}
                      </CardTitle>
                      <CardDescription>{track.description}</CardDescription>
                    </div>
                    {current ? (
                      <Badge variant="success">{t("chosen")}</Badge>
                    ) : track.dual_track ? (
                      <Badge variant="accent">{t("dual")}</Badge>
                    ) : null}
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="flex flex-wrap gap-1">
                      {track.branches.slice(0, 6).map((branch) => (
                        <Badge key={branch} variant="muted" className="text-[10px]">
                          {branch}
                        </Badge>
                      ))}
                    </div>
                    {track.sub_tracks.length ? (
                      <div className="space-y-1 rounded-xl border border-border/70 bg-surface/40 p-2">
                        {track.sub_tracks.map((sub) => (
                          <p key={sub.slug} className="flex items-center gap-2 text-[11px]">
                            <GitBranch className="size-3 text-primary" aria-hidden />
                            {sub.name}
                          </p>
                        ))}
                      </div>
                    ) : null}
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                        {t("probe")}
                      </p>
                      <p className="text-xs">{t(`probes.${track.project_probe_mode}` as never)}</p>
                    </div>
                    {Object.keys(track.rubric_weights).length ? (
                      <div>
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                          {t("weights")}
                        </p>
                        <div className="mt-1 space-y-1">
                          {Object.entries(track.rubric_weights).map(([key, weight]) => (
                            <div key={key} className="flex items-center gap-2">
                              <span className="w-40 truncate text-[11px]">{key}</span>
                              <Progress
                                value={Math.round(weight * 100)}
                                className="h-1 flex-1"
                                label={key}
                              />
                              <span className="w-8 text-right text-[10px] text-muted">
                                {Math.round(weight * 100)}%
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : null}
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant={current ? "secondary" : "default"}
                        onClick={() => {
                          setSelected(track.slug);
                          choose.mutate(track.slug);
                        }}
                        loading={choose.isPending && active}
                      >
                        {current ? <Check /> : null} {current ? t("chosen") : t("choose")}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {user.role === "student" ? <BridgeBuilder /> : null}
        </div>
      )}
    </AppShell>
  );
}

function BridgeBuilder() {
  const t = useTranslations("phase2.tracks.bridge");
  const resumesQuery = useQuery<Resume[]>({
    queryKey: ["resumes"],
    queryFn: () => api.get<Resume[]>("/resumes"),
  });
  const build = useMutation({
    mutationFn: (resumeId: string) => phase2Api.bridgeResume(resumeId, "core-to-it", "IT services"),
  });

  const draft = build.data as
    | {
        sections: Array<{ original: string; rewritten: string; transferable_skill: string }>;
        gaps: Array<{ item: string; reason: string }>;
        guard_report: { accepted: number; rejected: number };
      }
    | undefined;

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("subtitle")}</CardDescription>
        </div>
        <GitBranch className="size-4 text-accent" />
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            className="rounded-xl border border-border bg-surface px-3 py-2 text-sm"
            defaultValue={resumesQuery.data?.[0]?.id ?? ""}
            onChange={(event) => build.mutate(event.target.value)}
          >
            {(resumesQuery.data ?? []).map((resume) => (
              <option key={resume.id} value={resume.id}>
                {resume.filename}
              </option>
            ))}
          </select>
          <Button
            size="sm"
            loading={build.isPending}
            onClick={() => {
              const id = resumesQuery.data?.[0]?.id;
              if (id) build.mutate(id);
            }}
          >
            {t("build")}
          </Button>
        </div>
        {build.isError ? (
          <p className="text-[11px] text-danger">{(build.error as Error).message}</p>
        ) : null}
        {draft ? (
          <div className="space-y-3">
            <p className="text-[11px] text-muted">
              {t("accepted")}: {draft.guard_report.accepted} · {t("blocked")}:{" "}
              {draft.guard_report.rejected}
            </p>
            {draft.sections.map((section, index) => (
              <div
                key={index}
                className="rounded-xl border border-border/70 bg-surface/40 p-3 text-xs"
              >
                <p className="text-muted line-through">{section.original}</p>
                <p className="mt-1 font-medium">{section.rewritten}</p>
                {section.transferable_skill ? (
                  <Badge variant="accent" className="mt-2 text-[10px]">
                    {section.transferable_skill}
                  </Badge>
                ) : null}
              </div>
            ))}
            {draft.gaps.length ? (
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-wider text-warning">
                  {t("gaps")}
                </p>
                <ul className="mt-1 space-y-1 text-[11px] text-muted">
                  {draft.gaps.map((gap, index) => (
                    <li key={index}>
                      <span className="font-medium text-fg">{gap.item}</span> — {gap.reason}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
