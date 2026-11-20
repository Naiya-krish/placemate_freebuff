"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { MessageCircle, Send, UsersRound } from "lucide-react";
import { AppShell, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, ScoreDisclaimer } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { GDSession, GDTopic } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { cn } from "@/lib/utils";

export default function DiscussionPage() {
  const t = useTranslations("phase2.gd");
  const enabled = useFlag("GD_ENABLED");
  const { user, ready } = useRequireAuth(["student"]);
  const [topicId, setTopicId] = useState("");
  const [session, setSession] = useState<GDSession | null>(null);
  const [message, setMessage] = useState("");

  const topicsQuery = useQuery<GDTopic[]>({
    queryKey: ["gd-topics"],
    queryFn: phase2Api.gdTopics,
    enabled,
  });

  const start = useMutation({
    mutationFn: () => phase2Api.gdStart(topicId || undefined),
    onSuccess: (data) => setSession(data),
  });
  const send = useMutation({
    mutationFn: () => phase2Api.gdTurn(session!.id, message),
    onSuccess: (data) => {
      setSession(data);
      setMessage("");
    },
  });
  const end = useMutation({
    mutationFn: () => phase2Api.gdEnd(session!.id),
    onSuccess: (data) => setSession(data),
  });

  const transcript = useMemo(() => session?.transcript ?? [], [session]);

  if (!ready || !user) return <FullPageLoader label="Opening group discussion" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Group discussion" title={t("title")} subtitle={t("subtitle")} />
      {!enabled ? (
        <EmptyState title={t("title")} body="Group discussion practice is switched off." />
      ) : !session ? (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <div>
                <CardTitle>{t("pickTopic")}</CardTitle>
                <CardDescription>{t("subtitle")}</CardDescription>
              </div>
              <UsersRound className="size-4 text-primary" />
            </CardHeader>
            <CardContent className="space-y-3">
              <select
                className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
                value={topicId}
                onChange={(event) => setTopicId(event.target.value)}
              >
                <option value="">First available topic</option>
                {(topicsQuery.data ?? []).map((topic) => (
                  <option key={topic.id} value={topic.id}>
                    {topic.title}
                  </option>
                ))}
              </select>
              <Button className="w-full" loading={start.isPending} onClick={() => start.mutate()}>
                {t("start")}
              </Button>
              {start.isError ? (
                <p className="text-[11px] text-danger">{(start.error as Error).message}</p>
              ) : null}
            </CardContent>
          </Card>
          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>{t("participants")}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-[11px] text-muted">
              {(topicsQuery.data ?? []).slice(0, 4).map((topic) => (
                <div key={topic.id} className="rounded-xl border border-border/70 p-2">
                  <p className="text-xs font-medium text-fg">{topic.title}</p>
                  <p className="mt-0.5">{topic.prompt}</p>
                  <p className="mt-1">
                    {t("participants")}: {topic.participants.join(", ")}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-8">
            <CardHeader>
              <div>
                <CardTitle className="text-sm">
                  {t("turn", { current: session.turn_count, max: session.max_turns })}
                </CardTitle>
                <CardDescription>{session.status}</CardDescription>
              </div>
              <Badge variant={session.status === "completed" ? "success" : "accent"}>
                {session.language.toUpperCase()}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="max-h-[26rem] space-y-2 overflow-auto pr-1">
                {transcript.map((turn, index) => {
                  const mine = turn.speaker === "candidate" || turn.speaker === "you";
                  return (
                    <div
                      key={index}
                      className={cn(
                        "max-w-[85%] rounded-xl border px-3 py-2 text-xs",
                        mine
                          ? "ml-auto border-primary/30 bg-primary/10"
                          : "border-border bg-surface/40",
                      )}
                    >
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                        {turn.speaker === "moderator"
                          ? t("moderator")
                          : mine
                            ? t("you")
                            : turn.speaker}
                      </p>
                      <p className="mt-0.5">{turn.content}</p>
                      {turn.flags?.length ? (
                        <p className="mt-1 text-[10px] text-warning">
                          <MessageCircle className="mr-1 inline size-3" aria-hidden />
                          flagged content: {turn.flags.join(", ")}
                        </p>
                      ) : null}
                    </div>
                  );
                })}
              </div>
              {session.status === "active" ? (
                <form
                  className="flex items-end gap-2"
                  onSubmit={(event) => {
                    event.preventDefault();
                    if (message.trim()) send.mutate();
                  }}
                >
                  <textarea
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    rows={2}
                    placeholder={t("placeholder")}
                    className="flex-1 rounded-xl border border-border bg-surface px-3 py-2 text-sm"
                  />
                  <Button size="sm" loading={send.isPending} type="submit">
                    <Send /> {t("send")}
                  </Button>
                </form>
              ) : null}
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  loading={end.isPending}
                  disabled={session.status === "completed"}
                  onClick={() => end.mutate()}
                >
                  {t("end")}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle>{t("report")}</CardTitle>
              {session.overall_score != null ? (
                <Badge variant="success">{Math.round(session.overall_score)}/100</Badge>
              ) : null}
            </CardHeader>
            <CardContent className="space-y-2">
              {session.rubric_scores.length === 0 ? (
                <p className="text-[11px] text-muted">{t("subtitle")}</p>
              ) : null}
              {session.rubric_scores.map((criterion) => (
                <div key={criterion.key}>
                  <p className="flex justify-between text-[11px]">
                    <span>{criterion.label}</span>
                    <span>{criterion.score}/10</span>
                  </p>
                  <Progress value={criterion.score * 10} className="h-1" label={criterion.label} />
                  {criterion.note ? (
                    <p className="mt-0.5 text-[10px] text-muted">{criterion.note}</p>
                  ) : null}
                </div>
              ))}
              {session.feedback.summary ? (
                <p className="mt-2 rounded-xl border border-border/70 bg-surface/40 p-2 text-[11px] text-muted">
                  {session.feedback.summary}
                </p>
              ) : null}
              <ScoreDisclaimer />
            </CardContent>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
