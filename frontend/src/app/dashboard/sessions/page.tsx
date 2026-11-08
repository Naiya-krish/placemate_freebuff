"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { CalendarClock, Video } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { Booking, MentorSlot } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { EmptyState } from "@/components/phase2/common";
import { formatDuration } from "@/lib/utils";

const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

function formatSlot(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  }).format(new Date(value));
}

export default function SessionsPage() {
  const t = useTranslations("phase2.sessions");
  const enabled = useFlag("LIVE_SESSIONS_ENABLED");
  const { user, ready } = useRequireAuth();
  const queryClient = useQueryClient();

  const slotsQuery = useQuery<MentorSlot[]>({
    queryKey: ["slots"],
    queryFn: phase2Api.slots,
    enabled,
  });
  const bookingsQuery = useQuery<Booking[]>({
    queryKey: ["bookings"],
    queryFn: phase2Api.bookings,
    enabled,
  });
  const book = useMutation({
    mutationFn: (slotId: string) => phase2Api.book(slotId, timeZone),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["bookings"] });
      void queryClient.invalidateQueries({ queryKey: ["slots"] });
    },
  });
  const cancel = useMutation({
    mutationFn: (id: string) => phase2Api.cancelBooking(id, "student cancelled"),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["bookings"] });
      void queryClient.invalidateQueries({ queryKey: ["slots"] });
    },
  });

  if (!ready || !user) return <FullPageLoader label="Opening sessions" />;

  return (
    <AppShell user={user}>
      <PageHeading
        eyebrow={`${t("timezone")}: ${timeZone}`}
        title={t("title")}
        subtitle={t("subtitle")}
      />
      {!enabled ? (
        <EmptyState title={t("title")} body="Live sessions are switched off in this environment." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            <Card>
              <CardHeader>
                <CardTitle>{t("slots")}</CardTitle>
                <CalendarClock className="size-4 text-primary" />
              </CardHeader>
              <CardContent className="space-y-2">
                {slotsQuery.isLoading ? <p className="text-xs text-muted">Loading…</p> : null}
                {slotsQuery.isError ? (
                  <ErrorState message={(slotsQuery.error as Error).message} />
                ) : null}
                {(slotsQuery.data ?? []).length === 0 && !slotsQuery.isLoading ? (
                  <EmptyState title="No open slots" body="Mentors publish slots weekly." />
                ) : null}
                {(slotsQuery.data ?? []).map((slot) => (
                  <div
                    key={slot.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border/70 bg-surface/40 p-3"
                  >
                    <div>
                      <p className="text-xs font-semibold">{formatSlot(slot.starts_at)}</p>
                      <p className="text-[10px] text-muted">
                        {formatDuration(
                          (new Date(slot.ends_at).getTime() - new Date(slot.starts_at).getTime()) / 1000,
                        )}{" "}
                        · {slot.languages.join(", ").toUpperCase()}
                      </p>
                    </div>
                    <Button
                      size="sm"
                      loading={book.isPending}
                      onClick={() => book.mutate(slot.id)}
                    >
                      {t("book")}
                    </Button>
                  </div>
                ))}
                {book.isError ? (
                  <p className="text-[11px] text-danger">{(book.error as Error).message}</p>
                ) : null}
              </CardContent>
            </Card>
          </div>

          <div className="space-y-3 lg:col-span-5">
            <Card>
              <CardHeader>
                <CardTitle>My bookings</CardTitle>
                <Video className="size-4 text-accent" />
              </CardHeader>
              <CardContent className="space-y-2">
                {(bookingsQuery.data ?? []).length === 0 ? (
                  <p className="text-[11px] text-muted">{t("recordingOff")}</p>
                ) : null}
                {(bookingsQuery.data ?? []).map((booking) => (
                  <div key={booking.id} className="rounded-xl border border-border/70 p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-semibold">
                        {booking.starts_at ? formatSlot(booking.starts_at) : "—"}
                      </p>
                      <Badge variant={booking.status === "booked" ? "success" : "muted"}>
                        {booking.status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <div className="mt-2 flex items-center gap-2">
                      {booking.meeting_url ? (
                        <Button size="sm" variant="secondary" asChild>
                          <a href={booking.meeting_url} target="_blank" rel="noreferrer noopener">
                            {t("join")}
                          </a>
                        </Button>
                      ) : null}
                      {booking.status === "booked" ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => cancel.mutate(booking.id)}
                        >
                          {t("cancel")}
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))}
                <p className="text-[10px] text-muted">{t("reminder")}</p>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
