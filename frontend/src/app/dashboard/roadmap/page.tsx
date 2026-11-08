"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CalendarDays, Check, Clock, Map as MapIcon, RefreshCw, SkipForward, Timer } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, ScoreDisclaimer, SkeletonRows, StatTile } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { phase2Api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useFlag } from "@/lib/flags";
import type { Roadmap, RoadmapRole, RoadmapTask } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { cn, formatDate } from "@/lib/utils";

const PHASE_ORDER = ["foundations", "core", "projects", "practice", "polish"] as const;

export default function RoadmapPage() {
  const t = useTranslations("phase2.roadmap");
  const tc = useTranslations("common");
  const enabled = useFlag("ROADMAP_ENABLED");
  const { user, ready } = useRequireAuth();
  const queryClient = useQueryClient();
  const [role, setRole] = useState<string>("");
  const [minutes, setMinutes] = useState(45);
  const [deadline, setDeadline] = useState("");

  const rolesQuery = useQuery<RoadmapRole[]>({
    queryKey: ["roadmap-roles"],
    queryFn: phase2Api.roadmapRoles,
    enabled,
  });
  const planQuery = useQuery<Roadmap | null>({
    queryKey: ["roadmap"],
    queryFn: phase2Api.roadmap,
    enabled,
  });

  const generate = useMutation({
    mutationFn: () =>
      phase2Api.generateRoadmap({
        role_slug: role || rolesQuery.data?.[0]?.slug || null,
        daily_minutes: minutes,
        deadline: deadline || null,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["roadmap"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const replan = useMutation({
    mutationFn: phase2Api.replan,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["roadmap"] }),
  });

  const updateTask = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      phase2Api.updateTask(id, status),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["roadmap"] }),
  });

  const plan = planQuery.data;
  const grouped = useMemo(() => {
    const groups: Record<string, RoadmapTask[]> = {};
    for (const task of plan?.tasks ?? []) {
      groups[task.phase] = groups[task.phase] ?? [];
      groups[task.phase].push(task);
    }
    return groups;
  }, [plan]);

  if (!ready || !user) return <FullPageLoader label="Opening roadmap" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Roadmap" title={t("title")} subtitle={t("subtitle")} />

      {!enabled ? (
        <EmptyState title={t("empty")} body="The roadmap engine is switched off." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-4">
            <CardHeader>
              <div>
                <CardTitle>{t("generate")}</CardTitle>
                <CardDescription>{t("roleHint")}</CardDescription>
              </div>
              <MapIcon className="size-4 text-primary" />
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="role">{t("role")}</Label>
                <select
                  id="role"
                  value={role}
                  onChange={(event) => setRole(event.target.value)}
                  className="mt-1 w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
                >
                  {(rolesQuery.data ?? []).map((item) => (
                    <option key={item.slug} value={item.slug}>
                      {item.name}
                      {item.reviewed ? "" : " (unreviewed)"}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label htmlFor="minutes">{t("dailyMinutes")}</Label>
                <Input
                  id="minutes"
                  type="number"
                  min={15}
                  max={240}
                  step={15}
                  value={minutes}
                  onChange={(event) => setMinutes(Number(event.target.value) || 45)}
                />
              </div>
              <div>
                <Label htmlFor="deadline">{t("deadline")}</Label>
                <Input
                  id="deadline"
                  type="date"
                  value={deadline}
                  onChange={(event) => setDeadline(event.target.value)}
                />
              </div>
              <Button
                className="w-full"
                loading={generate.isPending}
                onClick={() => generate.mutate()}
              >
                <MapIcon /> {plan ? t("regenerate") : t("generate")}
              </Button>
              {generate.isError ? (
                <p className="text-[11px] text-danger">{(generate.error as Error).message}</p>
              ) : null}
            </CardContent>
          </Card>

          <div className="space-y-4 lg:col-span-8">
            {planQuery.isLoading ? <SkeletonRows rows={4} /> : null}
            {planQuery.isError ? (
              <ErrorState
                message={(planQuery.error as Error).message}
                onRetry={() => void planQuery.refetch()}
              />
            ) : null}

            {!planQuery.isLoading && !plan ? (
              <EmptyState title={t("empty")} body={t("emptyBody")} />
            ) : null}

            {plan ? (
              <>
                <Card>
                  <CardHeader>
                    <div>
                      <CardTitle>
                        {plan.role_slug.replace(/-/g, " ")} · {plan.planner_version}
                      </CardTitle>
                      <CardDescription>
                        {plan.deadline ? `${t("deadline")}: ${formatDate(plan.deadline)}` : null}
                      </CardDescription>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={replan.isPending}
                      onClick={() => replan.mutate()}
                    >
                      <RefreshCw /> {t("regenerate")}
                    </Button>
                  </CardHeader>
                  <CardContent>
                    <div className="grid gap-2 sm:grid-cols-3">
                      <StatTile
                        label={t("readiness")}
                        value={`${plan.readiness}%`}
                        tone={plan.readiness >= 70 ? "success" : "default"}
                      />
                      <StatTile
                        label={t("confidence")}
                        value={`${Math.round(plan.confidence * 100)}%`}
                        hint={plan.confidence < 0.4 ? t("confidenceLow") : undefined}
                        tone={plan.confidence < 0.4 ? "warning" : "default"}
                      />
                      <StatTile label="Tasks" value={plan.tasks.length} />
                    </div>
                    <Progress value={plan.readiness} className="mt-3 h-2" label={t("readiness")} />
                    <ScoreDisclaimer className="mt-2" />
                    {plan.plan.summary ? (
                      <p className="mt-3 rounded-xl border border-border/70 bg-surface/40 p-3 text-xs text-muted">
                        {plan.plan.summary}
                      </p>
                    ) : null}
                  </CardContent>
                </Card>

                {plan.plan.notes?.length ? (
                  <Card className="border-warning/25">
                    <CardHeader>
                      <div>
                        <CardTitle className="text-warning">{t("dropped")}</CardTitle>
                        <CardDescription>{t("droppedBody")}</CardDescription>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-1 text-xs text-muted">
                      {plan.plan.notes.map((note, index) => (
                        <p key={index}>{note}</p>
                      ))}
                    </CardContent>
                  </Card>
                ) : null}

                {PHASE_ORDER.filter((phase) => grouped[phase]?.length).map((phase) => (
                  <Card key={phase}>
                    <CardHeader>
                      <div>
                        <CardTitle>{t(`phases.${phase}`)}</CardTitle>
                        <CardDescription>{grouped[phase].length} tasks</CardDescription>
                      </div>
                      <Badge variant="muted">{phase}</Badge>
                    </CardHeader>
                    <CardContent className="space-y-2">
                      {grouped[phase].map((task) => (
                        <TaskRow
                          key={task.id}
                          task={task}
                          onDone={() => updateTask.mutate({ id: task.id, status: "done" })}
                          onSnooze={() => updateTask.mutate({ id: task.id, status: "snoozed" })}
                          onSkip={() => updateTask.mutate({ id: task.id, status: "skipped" })}
                        />
                      ))}
                    </CardContent>
                  </Card>
                ))}

                <Card>
                  <CardHeader>
                    <CardTitle>{t("skills")}</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {plan.skills.length === 0 ? (
                      <p className="text-xs text-muted">{tc("loading")}</p>
                    ) : null}
                    {plan.skills.map((skill) => (
                      <div key={skill.slug} className="flex items-center gap-3">
                        <span className="w-40 shrink-0 truncate text-xs">{skill.slug}</span>
                        <Progress
                          value={Math.round(skill.proficiency * 100)}
                          className="h-1.5 flex-1"
                          label={skill.slug}
                        />
                        {skill.claimed_only ? (
                          <Badge variant="warning" className="shrink-0 text-[10px]">
                            {t("claimedOnly")}
                          </Badge>
                        ) : (
                          <span className="shrink-0 text-[10px] text-muted">
                            {Math.round(skill.confidence * 100)}%
                          </span>
                        )}
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </>
            ) : null}
          </div>
        </div>
      )}
    </AppShell>
  );
}

function TaskRow({
  task,
  onDone,
  onSnooze,
  onSkip,
}: {
  task: RoadmapTask;
  onDone: () => void;
  onSnooze: () => void;
  onSkip: () => void;
}) {
  const t = useTranslations("phase2.roadmap");
  const [open, setOpen] = useState(false);
  const done = task.status === "done";
  return (
    <div
      className={cn(
        "rounded-xl border border-border/70 bg-surface/30 p-3 transition-opacity",
        done && "opacity-60",
      )}
    >
      <div className="flex items-start gap-3">
        <span
          className={cn(
            "mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg border text-[10px] font-semibold uppercase",
            done
              ? "border-success/40 bg-success/10 text-success"
              : "border-border bg-card text-muted",
          )}
          aria-hidden
        >
          {task.kind.slice(0, 2)}
        </span>
        <div className="min-w-0 flex-1">
          <p className={cn("text-sm font-medium", done && "line-through")}>{task.title}</p>
          <p className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-muted">
            <span className="flex items-center gap-1">
              <Timer className="size-3" aria-hidden /> {t("minutes", { count: task.minutes })}
            </span>
            {task.due_date ? (
              <span className="flex items-center gap-1">
                <CalendarDays className="size-3" aria-hidden /> {formatDate(task.due_date)}
              </span>
            ) : null}
            <Badge variant="muted" className="text-[10px]">
              {t(`kinds.${task.kind}` as never)}
            </Badge>
          </p>
          {open && task.why ? (
            <p className="mt-2 rounded-lg border border-border/60 bg-card/60 p-2 text-[11px] text-muted">
              {task.why}
            </p>
          ) : null}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="rounded-lg p-1.5 text-[10px] text-muted hover:bg-card hover:text-accent"
            aria-expanded={open}
          >
            <Clock className="size-3.5" aria-hidden />
            <span className="sr-only">{t("why")}</span>
          </button>
          {!done ? (
            <>
              <button
                type="button"
                onClick={onDone}
                className="rounded-lg border border-success/30 p-1.5 text-success hover:bg-success/10"
                title={t("markDone")}
              >
                <Check className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={onSnooze}
                className="rounded-lg border border-border p-1.5 text-muted hover:bg-card"
                title={t("snooze")}
              >
                <Clock className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={onSkip}
                className="rounded-lg border border-border p-1.5 text-muted hover:bg-card"
                title={t("skip")}
              >
                <SkipForward className="size-3.5" />
              </button>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
