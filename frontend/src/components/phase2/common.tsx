"use client";

import Link from "next/link";
import { AlertTriangle, Info, Loader2, Sparkles } from "lucide-react";
import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** The disclaimer must appear anywhere a score does (AGENTS.md 14). */
export function ScoreDisclaimer({ className }: { className?: string }) {
  const t = useTranslations("phase2");
  return (
    <p className={cn("text-[11px] text-muted", className)}>
      <Info className="mr-1 inline size-3 align-[-2px] text-accent" aria-hidden />
      {t("disclaimer")}
    </p>
  );
}

/** Calibration banner: shown until CALIBRATION_PASSED is set. */
export function CalibrationBanner({ passed }: { passed: boolean | undefined }) {
  const t = useTranslations("phase2");
  if (passed) return null;
  return (
    <div
      role="status"
      className="mb-4 flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] text-warning"
    >
      <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
      <span>{t("calibrating")}</span>
    </div>
  );
}

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string;
  body?: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="flex flex-col items-center gap-2 py-12 text-center">
      <Sparkles className="size-5 text-primary" aria-hidden />
      <p className="text-sm font-semibold">{title}</p>
      {body ? <p className="max-w-md text-xs text-muted">{body}</p> : null}
      {action}
    </Card>
  );
}

export function SkeletonRows({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-live="polite">
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="skeleton h-16 w-full" />
      ))}
    </div>
  );
}

export function LoadingLine({ label }: { label: string }) {
  return (
    <p className="flex items-center gap-2 py-6 text-xs text-muted" role="status">
      <Loader2 className="size-3.5 animate-spin" aria-hidden /> {label}
    </p>
  );
}

export function FeatureOff({ title }: { title: string }) {
  const t = useTranslations("phase2");
  return (
    <EmptyState
      title={title}
      body="This feature is switched off in the current configuration. An administrator can enable it from the environment flags."
    />
  );
}

export function ScorePill({ score, band }: { score: number; band?: string }) {
  const tone =
    score >= 70 ? "success" : score >= 50 ? "accent" : score >= 30 ? "warning" : "danger";
  return (
    <Badge variant={tone as "success" | "accent" | "warning" | "danger"} className="font-display">
      {score}
      {band ? <span className="ml-1 text-[10px] opacity-80">{band}</span> : null}
    </Badge>
  );
}

export function SectionLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="text-xs font-semibold text-accent underline-offset-4 hover:underline"
    >
      {children}
    </Link>
  );
}

export function StatTile({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  tone?: "default" | "success" | "warning" | "danger";
}) {
  const toneClass = {
    default: "text-fg",
    success: "text-success",
    warning: "text-warning",
    danger: "text-danger",
  }[tone];
  return (
    <div className="rounded-xl border border-border/80 bg-surface/40 p-3">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">{label}</p>
      <p className={cn("mt-1 font-display text-xl font-semibold", toneClass)}>{value}</p>
      {hint ? <p className="mt-1 text-[11px] text-muted">{hint}</p> : null}
    </div>
  );
}
