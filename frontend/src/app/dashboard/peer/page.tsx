"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Flag, Send, Users } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { PeerRound } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { EmptyState } from "@/components/phase2/common";

export default function PeerPage() {
  const t = useTranslations("phase2.peer");
  const enabled = useFlag("PEER_ROUNDS_ENABLED");
  const { user, ready } = useRequireAuth(["student"]);
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [feedback, setFeedback] = useState<
    Record<string, { scores: Record<string, number>; comment: string }>
  >({});

  const roundsQuery = useQuery<PeerRound[]>({
    queryKey: ["peer-rounds"],
    queryFn: phase2Api.peerMine,
    enabled,
  });
  const invite = useMutation({
    mutationFn: () => phase2Api.peerInvite(email),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["peer-rounds"] }),
  });
  const match = useMutation({
    mutationFn: () => phase2Api.peerMatch(),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["peer-rounds"] }),
  });
  const sendFeedback = useMutation({
    mutationFn: ({ roundId, keys }: { roundId: string; keys: string[] }) =>
      phase2Api.peerFeedback(
        roundId,
        keys.map((key) => ({
          key,
          score: feedback[roundId]?.scores[key] ?? 6,
          note: feedback[roundId]?.comment || "Peer practice feedback",
        })),
        feedback[roundId]?.comment ?? "",
      ),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["peer-rounds"] }),
  });
  const report = useMutation({
    mutationFn: (partnerId: string) =>
      phase2Api.reportUser(partnerId, "uncomfortable", "Reported from the peer rounds page"),
  });

  if (!ready || !user) return <FullPageLoader label="Opening peer rounds" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Peer practice" title={t("title")} subtitle={t("subtitle")} />
      {!enabled ? (
        <EmptyState title={t("title")} body="Peer rounds are switched off in this environment." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <Card className="lg:col-span-4">
            <CardHeader>
              <div>
                <CardTitle>{t("invite")}</CardTitle>
                <CardDescription>{t("collegeOnly")}</CardDescription>
              </div>
              <Users className="size-4 text-primary" />
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="partner-email">{t("email")}</Label>
                <Input
                  id="partner-email"
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </div>
              <Button
                className="w-full"
                disabled={!email}
                loading={invite.isPending}
                onClick={() => invite.mutate()}
              >
                <Send /> {t("invite")}
              </Button>
              <Button
                variant="secondary"
                className="w-full"
                loading={match.isPending}
                onClick={() => match.mutate()}
              >
                {t("match")}
              </Button>
              {invite.isError ? (
                <p className="text-[11px] text-danger">{(invite.error as Error).message}</p>
              ) : null}
              <p className="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] text-warning">
                {t("practice")}
              </p>
            </CardContent>
          </Card>

          <div className="space-y-3 lg:col-span-8">
            {roundsQuery.isLoading ? <p className="text-xs text-muted">Loading…</p> : null}
            {roundsQuery.isError ? (
              <ErrorState
                message={(roundsQuery.error as Error).message}
                onRetry={() => void roundsQuery.refetch()}
              />
            ) : null}
            {(roundsQuery.data ?? []).length === 0 && !roundsQuery.isLoading ? (
              <EmptyState
                title="No peer rounds yet"
                body="Invite a classmate or join the matching pool."
              />
            ) : null}
            {(roundsQuery.data ?? []).map((round) => {
              const partner = round.host_id === user.id ? round.partner_id : round.host_id;
              const statusLabel =
                round.status === "invited"
                  ? t("waiting")
                  : round.status === "completed"
                    ? t("completed")
                    : round.status.replace(/_/g, " ");
              return (
                <Card key={round.id}>
                  <CardHeader>
                    <div>
                      <CardTitle className="text-sm">{t("cards")}</CardTitle>
                      <CardDescription>
                        {round.track_slug} · {round.language.toUpperCase()}
                      </CardDescription>
                    </div>
                    <Badge variant={round.status === "completed" ? "success" : "accent"}>
                      {statusLabel}
                    </Badge>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <ol className="space-y-1 text-xs">
                      {round.cards.map((card, index) => (
                        <li
                          key={index}
                          className="rounded-xl border border-border/70 bg-surface/40 p-2"
                        >
                          {index + 1}. {card.question}
                          {card.intent ? (
                            <span className="ml-1 text-[10px] text-muted">({card.intent})</span>
                          ) : null}
                        </li>
                      ))}
                    </ol>
                    {round.rubric_sheet.length ? (
                      <details className="rounded-xl border border-border/70 p-2">
                        <summary className="cursor-pointer text-[11px] font-semibold">
                          {t("rubricSheet")}
                        </summary>
                        <ul className="mt-1 space-y-1 text-[11px] text-muted">
                          {round.rubric_sheet.map((item) => (
                            <li key={item.key}>
                              {item.label} · {Math.round(item.weight * 100)}%
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                    {partner ? (
                      <div className="space-y-2">
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                          {t("feedback")}
                        </p>
                        <div className="grid gap-2 sm:grid-cols-3">
                          {round.rubric_sheet.map((item) => (
                            <div key={item.key}>
                              <Label htmlFor={`${round.id}-${item.key}`} className="text-[10px]">
                                {item.label}
                              </Label>
                              <Input
                                id={`${round.id}-${item.key}`}
                                type="number"
                                min={0}
                                max={10}
                                value={feedback[round.id]?.scores[item.key] ?? 6}
                                onChange={(event) =>
                                  setFeedback((current) => ({
                                    ...current,
                                    [round.id]: {
                                      scores: {
                                        ...(current[round.id]?.scores ?? {}),
                                        [item.key]: Number(event.target.value),
                                      },
                                      comment: current[round.id]?.comment ?? "",
                                    },
                                  }))
                                }
                              />
                            </div>
                          ))}
                        </div>
                        <Input
                          placeholder={t("comment")}
                          value={feedback[round.id]?.comment ?? ""}
                          onChange={(event) =>
                            setFeedback((current) => ({
                              ...current,
                              [round.id]: {
                                scores: current[round.id]?.scores ?? {},
                                comment: event.target.value,
                              },
                            }))
                          }
                        />
                        <div className="flex items-center gap-2">
                          <Button
                            size="sm"
                            loading={sendFeedback.isPending}
                            onClick={() =>
                              sendFeedback.mutate({
                                roundId: round.id,
                                keys: round.rubric_sheet.map((item) => item.key),
                              })
                            }
                          >
                            <Send /> {t("send")}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => report.mutate(partner)}
                            title="Report"
                          >
                            <Flag /> Report
                          </Button>
                        </div>
                      </div>
                    ) : null}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      )}
    </AppShell>
  );
}
