"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { BookOpen, CheckCircle2, CircleDashed, Plus, Trash2, TriangleAlert } from "lucide-react";

import { ErrorState, PageHeading } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Label, Textarea } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { useRequireAuth } from "@/hooks/use-session";
import type { AnswerStory, HrCompetencies, StoryInput, StoryLibrary } from "@/lib/types";
import { cn } from "@/lib/utils";

const STAR_FIELDS = ["situation", "task", "action", "result"] as const;
type StarField = (typeof STAR_FIELDS)[number];

/**
 * Slice B5 — the behavioural answer library.
 *
 * The student writes up their own STAR stories, one per competency, and the page shows
 * which competencies are still uncovered so an HR round never finds them unprepared.
 *
 * Two honesty rules:
 *
 * * the STAR check is **advisory**. It uses the same deterministic detector the interview
 *   uses, so the page and the live round agree about what a complete story is. A draft can
 *   be saved with a part missing — it is shown as missing, not silently accepted;
 * * nothing here is generated. Every word is the student's, and nothing is ever used as
 *   evidence in an interview.
 */
export default function HrDepthPage() {
  const t = useTranslations("hr");
  const { ready } = useRequireAuth(["student"]);
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [draft, setDraft] = useState<Record<StarField, string> & { title: string }>({
    title: "",
    situation: "",
    task: "",
    action: "",
    result: "",
  });

  const competenciesQuery = useQuery<HrCompetencies>({
    queryKey: ["hr", "competencies"],
    queryFn: () => api.get<HrCompetencies>("/hr/competencies"),
    retry: false,
  });
  const libraryQuery = useQuery<StoryLibrary>({
    queryKey: ["hr", "stories"],
    queryFn: () => api.get<StoryLibrary>("/hr/stories"),
    retry: false,
  });

  const save = useMutation({
    mutationFn: (payload: StoryInput) => api.post<AnswerStory>("/hr/stories", payload),
    onSuccess: () => {
      setDraft({ title: "", situation: "", task: "", action: "", result: "" });
      void queryClient.invalidateQueries({ queryKey: ["hr", "stories"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete<void>(`/hr/stories/${id}`),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["hr", "stories"] }),
  });

  const competencies = competenciesQuery.data?.competencies ?? [];
  const library = libraryQuery.data;
  const covered = useMemo(() => new Set(library?.covered ?? []), [library]);
  const draftsFor = (key: string) => (library?.stories ?? []).filter((s) => s.competency === key);

  if (!ready) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-muted">
        {t("loading")}
      </div>
    );
  }

  if (competenciesQuery.isError || libraryQuery.isError) {
    return (
      <ErrorState
        message={t("unavailable")}
        onRetry={() => {
          void competenciesQuery.refetch();
          void libraryQuery.refetch();
        }}
      />
    );
  }

  return (
    <div className="space-y-5">
      <PageHeading title={t("title")} subtitle={t("subtitle")} />

      <p className="rounded-xl border border-border/70 bg-surface/40 px-3 py-2 text-[11px] text-muted">
        {t("privacyNote")}
      </p>

      <div className="grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>{t("competencies")}</CardTitle>
              <CardDescription>{t("competenciesHint")}</CardDescription>
            </div>
            <Badge variant="muted">
              {covered.size}/{competencies.length || "…"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2">
            {competenciesQuery.isLoading ? (
              <Skeleton className="h-40 w-full" />
            ) : (
              competencies.map((competency) => {
                const stories = draftsFor(competency.key);
                const isCovered = covered.has(competency.key);
                return (
                  <button
                    key={competency.key}
                    type="button"
                    onClick={() => setSelected(competency.key)}
                    className={cn(
                      "w-full rounded-xl border p-3 text-left transition-colors",
                      selected === competency.key
                        ? "border-primary/40 bg-primary/5"
                        : "border-border bg-surface/35 hover:border-border/80",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        {isCovered ? (
                          <CheckCircle2 className="size-3.5 text-success" aria-hidden />
                        ) : (
                          <CircleDashed className="size-3.5 text-muted" aria-hidden />
                        )}
                        <p className="text-xs font-semibold">{competency.label}</p>
                      </div>
                      <span className="text-[10px] text-muted">
                        {t("storyCount", { count: stories.length })}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-muted">{competency.goal}</p>
                  </button>
                );
              })
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>{t("builder")}</CardTitle>
              <CardDescription>
                {selected
                  ? competencies.find((c) => c.key === selected)?.label
                  : t("chooseCompetency")}
              </CardDescription>
            </div>
            <Plus className="size-4 text-primary" />
          </CardHeader>
          <CardContent className="space-y-3">
            {!selected ? (
              <p className="rounded-xl border border-dashed border-border px-3 py-6 text-center text-[11px] text-muted">
                {t("chooseCompetency")}
              </p>
            ) : (
              <>
                <div>
                  <Label>{t("titleLabel")}</Label>
                  <input
                    value={draft.title}
                    onChange={(event) => setDraft({ ...draft, title: event.target.value })}
                    placeholder={t("titlePlaceholder")}
                    className="mt-1 w-full rounded-xl border border-border bg-card px-3 py-2 text-xs"
                  />
                </div>
                {STAR_FIELDS.map((field) => (
                  <div key={field}>
                    <Label>{t(`star.${field}`)}</Label>
                    <Textarea
                      value={draft[field]}
                      onChange={(event) =>
                        setDraft({ ...draft, [field]: event.target.value })
                      }
                      rows={2}
                      placeholder={t(`starPlaceholder.${field}`)}
                      className="mt-1"
                    />
                  </div>
                ))}
                <p className="text-[10px] text-muted">{t("starAdvisory")}</p>
                <Button
                  size="sm"
                  loading={save.isPending}
                  disabled={!draft.situation.trim() && !draft.action.trim()}
                  onClick={() =>
                    save.mutate({
                      competency: selected,
                      title: draft.title,
                      situation: draft.situation,
                      task: draft.task,
                      action: draft.action,
                      result: draft.result,
                    })
                  }
                >
                  {t("save")}
                </Button>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>{t("library")}</CardTitle>
            <CardDescription>{t("libraryHint")}</CardDescription>
          </div>
          <Badge variant="muted">{library?.stories.length ?? 0}</Badge>
        </CardHeader>
        <CardContent className="space-y-2">
          {libraryQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : !library?.stories.length ? (
            <EmptyState icon={BookOpen} title={t("emptyTitle")} body={t("emptyBody")} />
          ) : (
            library.stories.map((story) => (
              <div
                key={story.id}
                data-testid="story-item"
                className="rounded-xl border border-border bg-surface/35 p-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold">{story.title || story.competency_label}</p>
                    <p className="text-[10px] uppercase tracking-wide text-muted">
                      {story.competency_label}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={t("delete")}
                    onClick={() => remove.mutate(story.id)}
                  >
                    <Trash2 className="size-3.5" />
                  </Button>
                </div>
                <p className="mt-2 text-[11px] leading-relaxed text-muted">
                  {[story.situation, story.action, story.result].filter(Boolean).join(" · ")}
                </p>
                {story.missing.length ? (
                  <p className="mt-2 flex items-center gap-1.5 text-[10px] text-warning">
                    <TriangleAlert className="size-3" aria-hidden />
                    {t("missing")}: {story.missing.join(", ")}
                  </p>
                ) : (
                  <p className="mt-2 flex items-center gap-1.5 text-[10px] text-success">
                    <CheckCircle2 className="size-3" aria-hidden />
                    {t("complete")}
                  </p>
                )}
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
