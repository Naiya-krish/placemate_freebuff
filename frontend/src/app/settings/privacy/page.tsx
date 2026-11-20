"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Download, FileText, ShieldCheck } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, SkeletonRows } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { phase2Api } from "@/lib/api";
import type { ConsentState, LegalDocument } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { formatDate } from "@/lib/utils";

const ORDER = [
  "service",
  "college_visibility",
  "analytics_sharing",
  "research_use",
  "integrity_monitoring",
  "mentor_sharing",
  "voice_processing",
];

const LABELS: Record<string, { title: string; body?: string }> = {
  college_visibility: { title: "collegeVisibility", body: "collegeVisibilityBody" },
  analytics_sharing: { title: "analyticsSharing" },
  research_use: { title: "researchUse" },
  integrity_monitoring: {
    title: "integrityMonitoring",
    body: "integrityMonitoringBody",
  },
  mentor_sharing: { title: "mentorSharing" },
  voice_processing: { title: "voiceProcessing", body: "voiceProcessingBody" },
};

export default function PrivacyPage() {
  const t = useTranslations("phase2.privacy");
  const { user, ready } = useRequireAuth();
  const queryClient = useQueryClient();
  const [dob, setDob] = useState("");
  const [guardian, setGuardian] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const consentQuery = useQuery<ConsentState>({
    queryKey: ["consent"],
    queryFn: phase2Api.consent,
  });
  const legalQuery = useQuery<LegalDocument[]>({
    queryKey: ["legal"],
    queryFn: phase2Api.legal,
  });
  const historyQuery = useQuery<Array<Record<string, unknown>>>({
    queryKey: ["consent-history"],
    queryFn: phase2Api.consentHistory,
  });

  const toggle = useMutation({
    mutationFn: ({ purpose, granted }: { purpose: string; granted: boolean }) =>
      phase2Api.setConsent(purpose, granted),
    onSuccess: (data) => {
      queryClient.setQueryData(["consent"], data);
      void queryClient.invalidateQueries({ queryKey: ["consent-history"] });
      void queryClient.invalidateQueries({ queryKey: ["auth"] });
    },
    onError: (error) => setMessage((error as Error).message),
  });

  const exportData = useMutation({
    mutationFn: phase2Api.exportData,
    onSuccess: (data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "placemate-export.json";
      anchor.click();
      URL.revokeObjectURL(url);
    },
  });

  const declareAge = useMutation({
    mutationFn: () => phase2Api.declareAge(dob, guardian),
    onSuccess: () => {
      setMessage("Saved.");
      void queryClient.invalidateQueries({ queryKey: ["consent"] });
    },
    onError: (error) => setMessage((error as Error).message),
  });

  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(null), 4000);
    return () => clearTimeout(timer);
  }, [message]);

  if (!ready || !user) return <FullPageLoader label="Opening privacy settings" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Privacy" title={t("title")} subtitle={t("subtitle")} />

      {message ? (
        <p
          role="status"
          className="mb-3 rounded-xl border border-border bg-surface px-3 py-2 text-xs"
        >
          {message}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <CardTitle>{t("consent")}</CardTitle>
              <CardDescription>{t("subtitle")}</CardDescription>
            </div>
            <ShieldCheck className="size-4 text-success" />
          </CardHeader>
          <CardContent className="space-y-2">
            {consentQuery.isLoading ? <SkeletonRows rows={3} /> : null}
            {consentQuery.isError ? (
              <ErrorState message={(consentQuery.error as Error).message} />
            ) : null}
            {ORDER.map((purpose) => {
              const entry = consentQuery.data?.purposes?.[purpose];
              if (!entry) return null;
              const label = LABELS[purpose];
              return (
                <div
                  key={purpose}
                  className="flex items-start justify-between gap-3 rounded-xl border border-border/70 bg-surface/40 p-3"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold">
                      {label ? t(label.title as never) : entry.title}
                    </p>
                    <p className="mt-0.5 text-[11px] leading-relaxed text-muted">
                      {label?.body ? t(label.body as never) : entry.description}
                    </p>
                    <p className="mt-1 text-[10px] text-muted">
                      v{entry.version}
                      {entry.updated_at ? ` · ${formatDate(entry.updated_at)}` : ""}
                    </p>
                  </div>
                  <Switch
                    checked={entry.granted}
                    disabled={entry.required}
                    onCheckedChange={(value) => toggle.mutate({ purpose, granted: value })}
                    label={entry.title}
                  />
                </div>
              );
            })}
          </CardContent>
        </Card>

        <div className="space-y-4 lg:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle>{t("age")}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Label htmlFor="dob">{t("age")}</Label>
              <Input
                id="dob"
                type="date"
                value={dob}
                onChange={(event) => setDob(event.target.value)}
              />
              <label className="flex items-start gap-2 text-[11px] text-muted">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={guardian}
                  onChange={(event) => setGuardian(event.target.checked)}
                />
                {t("guardian")}
              </label>
              <Button
                size="sm"
                disabled={!dob}
                loading={declareAge.isPending}
                onClick={() => declareAge.mutate()}
              >
                {t("ageHint")}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t("export")}</CardTitle>
              <CardDescription>{t("exportNote")}</CardDescription>
            </CardHeader>
            <CardContent>
              <Button
                size="sm"
                variant="secondary"
                loading={exportData.isPending}
                onClick={() => exportData.mutate()}
              >
                <Download /> {t("export")}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>{t("history")}</CardTitle>
            </CardHeader>
            <CardContent className="max-h-56 space-y-1 overflow-auto">
              {(historyQuery.data ?? []).length === 0 ? <EmptyState title={t("history")} /> : null}
              {(historyQuery.data ?? []).map((row, index) => (
                <p key={index} className="flex justify-between text-[11px]">
                  <span>
                    {String(row.purpose)} · {row.granted ? "granted" : "revoked"}
                  </span>
                  <span className="text-muted">
                    {row.granted_at
                      ? formatDate(String(row.granted_at))
                      : formatDate(String(row.revoked_at))}
                  </span>
                </p>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card className="lg:col-span-12">
          <CardHeader>
            <div>
              <CardTitle>{t("legal")}</CardTitle>
              <CardDescription>{t("draft")}</CardDescription>
            </div>
            <FileText className="size-4 text-muted" />
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-2">
            {(legalQuery.data ?? []).map((document) => (
              <details
                key={document.slug}
                className="rounded-xl border border-border/70 bg-surface/40 p-3"
              >
                <summary className="flex cursor-pointer items-center justify-between gap-2 text-xs font-semibold">
                  {document.title}
                  {document.draft ? (
                    <Badge variant="warning" className="text-[10px]">
                      {t("draft")}
                    </Badge>
                  ) : null}
                </summary>
                <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap text-[11px] leading-relaxed text-muted">
                  {document.body_markdown}
                </pre>
              </details>
            ))}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
