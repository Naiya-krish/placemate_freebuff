"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { AlertTriangle, CheckCircle2, ClipboardCheck, Code2, Play, Send } from "lucide-react";
import { AppShell, ErrorState, FullPageLoader, PageHeading } from "@/components/app-shell";
import { EmptyState, ScoreDisclaimer } from "@/components/phase2/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { Assessment, Attempt, AttemptResult } from "@/lib/types";
import { useRequireAuth } from "@/hooks/use-session";
import { cn, formatDuration } from "@/lib/utils";

/**
 * Integrity signals are collected as METADATA only: counts, durations and
 * lengths. We never read `clipboardData`, never record keys and never capture
 * the screen. The helper below is intentionally the only place that listens.
 */
function useIntegritySignals(active: boolean) {
  const ref = useRef({
    tab_hidden_count: 0,
    tab_hidden_seconds: 0,
    paste_count: 0,
    paste_chars: 0,
    chars_typed: 0,
    final_length: 0,
    time_to_first_key: 0,
    hidden_at: 0,
    first_key_at: 0,
  });

  useEffect(() => {
    if (!active) return;
    const onVisibility = () => {
      if (document.hidden) {
        ref.current.hidden_at = Date.now();
        ref.current.tab_hidden_count += 1;
      } else if (ref.current.hidden_at) {
        ref.current.tab_hidden_seconds += Math.round((Date.now() - ref.current.hidden_at) / 1000);
        ref.current.hidden_at = 0;
      }
    };
    const onPaste = (event: ClipboardEvent) => {
      ref.current.paste_count += 1;
      // Only the LENGTH of pasted text is recorded, never its contents.
      const text = event.clipboardData?.getData("text") ?? "";
      ref.current.paste_chars += text.length;
    };
    const onKeyDown = () => {
      if (!ref.current.first_key_at) ref.current.first_key_at = Date.now();
      ref.current.chars_typed += 1;
    };
    document.addEventListener("visibilitychange", onVisibility);
    document.addEventListener("paste", onPaste);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      document.removeEventListener("paste", onPaste);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [active]);

  const snapshot = useCallback((finalLength: number) => {
    const current = ref.current;
    current.final_length = finalLength;
    return {
      ...current,
      is_mobile: /Mobi|Android/i.test(navigator.userAgent),
    };
  }, []);

  return snapshot;
}

export default function TestsPage() {
  const t = useTranslations("phase2.tests");
  const aptitude = useFlag("APTITUDE_ENABLED");
  const coding = useFlag("CODING_TESTS_ENABLED");
  const { user, ready } = useRequireAuth(["student"]);
  const enabled = aptitude || coding;

  const testsQuery = useQuery<Assessment[]>({
    queryKey: ["assessments"],
    queryFn: phase2Api.assessments,
    enabled,
  });

  if (!ready || !user) return <FullPageLoader label="Opening tests" />;

  return (
    <AppShell user={user}>
      <PageHeading eyebrow="Tests" title={t("title")} subtitle={t("subtitle")} />
      {!enabled ? (
        <EmptyState title={t("title")} body="Tests are switched off in this environment." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-5">
            {testsQuery.isLoading ? <p className="text-xs text-muted">Loading…</p> : null}
            {testsQuery.isError ? (
              <ErrorState message={(testsQuery.error as Error).message} />
            ) : null}
            {(testsQuery.data ?? []).length === 0 && !testsQuery.isLoading ? (
              <EmptyState title="No tests published" body="Your college has not published a set yet." />
            ) : null}
            {(testsQuery.data ?? []).map((assessment) => (
              <Card key={assessment.id}>
                <CardHeader>
                  <div>
                    <CardTitle className="flex items-center gap-2 text-sm">
                      {assessment.kind === "coding" ? (
                        <Code2 className="size-4 text-accent" />
                      ) : (
                        <ClipboardCheck className="size-4 text-primary" />
                      )}
                      {assessment.title}
                    </CardTitle>
                    <CardDescription>
                      {assessment.duration_minutes} min · {assessment.mode}
                    </CardDescription>
                  </div>
                  <Badge variant={assessment.mode === "assessment" ? "warning" : "muted"}>
                    {assessment.mode === "assessment" ? t("assessment") : t("practice")}
                  </Badge>
                </CardHeader>
                {assessment.integrity_enabled ? (
                  <CardContent>
                    <p className="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] text-warning">
                      <AlertTriangle className="mr-1 inline size-3" aria-hidden />
                      {assessment.integrity_disclosure}
                    </p>
                  </CardContent>
                ) : null}
              </Card>
            ))}
          </div>
          <div className="lg:col-span-7">
            <TestRunner assessments={testsQuery.data ?? []} />
          </div>
        </div>
      )}
    </AppShell>
  );
}

function TestRunner({ assessments }: { assessments: Assessment[] }) {
  const t = useTranslations("phase2.tests");
  const queryClient = useQueryClient();
  const [assessmentId, setAssessmentId] = useState("");
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [remaining, setRemaining] = useState<number>(0);
  const signals = useIntegritySignals(Boolean(attempt));

  const selected = assessments.find((item) => item.id === assessmentId);

  const start = useMutation({
    mutationFn: () => phase2Api.startAttempt(assessmentId),
    onSuccess: (data) => {
      setAttempt(data);
      setResult(null);
      setIndex(0);
      queryClient.invalidateQueries({ queryKey: ["attempt"] });
    },
  });

  useEffect(() => {
    if (!attempt?.deadline_at) return;
    const deadline = new Date(attempt.deadline_at).getTime();
    const tick = () => setRemaining(Math.max(0, Math.round((deadline - Date.now()) / 1000)));
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [attempt]);

  const answer = useMutation({
    mutationFn: async ({ questionId, value }: { questionId: string; value: number }) => {
      if (!attempt) return;
      return phase2Api.answerAttempt(
        attempt.attempt_id,
        questionId,
        value,
        selected?.integrity_enabled ? signals(0) : undefined,
      );
    },
    onSuccess: () => {
      if (!attempt) return;
      setAttempt((current) =>
        current ? { ...current, answers: { ...current.answers } } : current,
      );
    },
  });

  const submit = useMutation({
    mutationFn: () => phase2Api.submitAttempt(attempt!.attempt_id),
    onSuccess: (data) => {
      setResult(data);
      setAttempt(null);
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const question = attempt?.questions[index];
  const answeredCount = useMemo(
    () => (attempt ? Object.keys(attempt.answers ?? {}).length : 0),
    [attempt],
  );

  if (!selected) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Start a test</CardTitle>
          <CardDescription>{t("subtitle")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <select
            className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
            value={assessmentId}
            onChange={(event) => {
              setAssessmentId(event.target.value);
              setAccepted(false);
            }}
          >
            <option value="">Choose a test</option>
            {assessments.map((assessment) => (
              <option key={assessment.id} value={assessment.id}>
                {assessment.title}
              </option>
            ))}
          </select>
          {assessments.find((item) => item.id === assessmentId)?.integrity_enabled ? (
            <label className="flex items-start gap-2 rounded-xl border border-border bg-surface/40 p-3 text-[11px]">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={accepted}
                onChange={(event) => setAccepted(event.target.checked)}
              />
              <span>
                <strong className="block">{t("integrityDisclosure")}</strong>
                {assessments.find((item) => item.id === assessmentId)?.integrity_disclosure}
              </span>
            </label>
          ) : null}
          <Button
            disabled={
              !assessmentId ||
              (Boolean(assessments.find((item) => item.id === assessmentId)?.integrity_enabled) &&
                !accepted)
            }
            loading={start.isPending}
            onClick={async () => {
              if (
                assessmentId &&
                assessments.find((item) => item.id === assessmentId)?.integrity_enabled
              ) {
                await phase2Api.acceptIntegrity(assessmentId).catch(() => undefined);
              }
              start.mutate();
            }}
          >
            {t("start")}
          </Button>
          {start.isError ? (
            <p className="text-[11px] text-danger">{(start.error as Error).message}</p>
          ) : null}
          {result ? <Result result={result} /> : null}
        </CardContent>
      </Card>
    );
  }

  if (attempt && question) {
    return (
      <Card>
        <CardHeader>
          <div>
            <CardTitle className="text-sm">{t("question", { current: index + 1, total: attempt.questions.length })}</CardTitle>
            <CardDescription>
              {answeredCount}/{attempt.questions.length} answered · {t("timeLeft")} {formatDuration(remaining)}
            </CardDescription>
          </div>
          {selected.integrity_enabled ? <Badge variant="warning">{t("signals")}</Badge> : null}
        </CardHeader>
        <CardContent className="space-y-3">
          <Progress value={((index + 1) / attempt.questions.length) * 100} className="h-1.5" />
          <p className="text-sm font-medium">{question.stem}</p>
          <div className="space-y-1.5">
            {question.options.map((option, optionIndex) => {
              const chosen = attempt.answers?.[question.id] === optionIndex;
              return (
                <button
                  key={optionIndex}
                  type="button"
                  onClick={() => {
                    answer.mutate({ questionId: question.id, value: optionIndex });
                    if (index < attempt.questions.length - 1) {
                      setTimeout(() => setIndex((value) => value + 1), 120);
                    }
                  }}
                  className={cn(
                    "flex w-full items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-colors",
                    chosen
                      ? "border-primary/50 bg-primary/10 text-fg"
                      : "border-border bg-surface/40 text-muted hover:border-primary/30 hover:text-fg",
                  )}
                >
                  <span className="font-display text-[11px] font-semibold">
                    {String.fromCharCode(65 + optionIndex)}
                  </span>
                  {option}
                </button>
              );
            })}
          </div>
          <div className="flex items-center justify-between gap-2">
            <Button
              size="sm"
              variant="ghost"
              disabled={index === 0 || !selected.allow_back}
              onClick={() => setIndex((value) => Math.max(0, value - 1))}
            >
              {t("prev")}
            </Button>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={index >= attempt.questions.length - 1}
                onClick={() => setIndex((value) => value + 1)}
              >
                {t("next")}
              </Button>
              <Button size="sm" loading={submit.isPending} onClick={() => submit.mutate()}>
                <Send /> {t("submit")}
              </Button>
            </div>
          </div>
          <p className="text-[10px] text-muted">{t("signalsNote")}</p>
        </CardContent>
      </Card>
    );
  }

  return <EmptyState title={t("title")} body={t("subtitle")} />;
}

function Result({ result }: { result: AttemptResult }) {
  const t = useTranslations("phase2.tests");
  return (
    <div className="space-y-3 rounded-xl border border-border/70 bg-surface/40 p-3">
      <p className="flex items-center gap-2 text-sm font-semibold">
        <CheckCircle2 className="size-4 text-success" />
        {t("score", { score: result.score, max: result.max_score })} ·{" "}
        {t("percent", { percent: result.percent })}
      </p>
      <div className="space-y-1">
        {Object.entries(result.per_topic).map(([topic, value]) => (
          <div key={topic} className="flex items-center gap-2">
            <span className="w-32 truncate text-[11px]">{topic}</span>
            <Progress value={value.percent} className="h-1 flex-1" label={topic} />
            <span className="text-[10px] text-muted">{value.percent}%</span>
          </div>
        ))}
      </div>
      {result.integrity_level !== "clean" ? (
        <p className="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] text-warning">
          {result.integrity_level} · {t("signalsNote")}
        </p>
      ) : null}
      <ScoreDisclaimer />
    </div>
  );
}

/** Small coding playground (flag-gated) with the same sandbox limits as the API. */
export function CodingPlayground() {
  const t = useTranslations("phase2.tests");
  const problemsQuery = useQuery<Array<Record<string, unknown>>>({
    queryKey: ["coding-problems"],
    queryFn: phase2Api.codeProblems,
    enabled: useFlag("CODING_TESTS_ENABLED"),
  });
  const [problemId, setProblemId] = useState("");
  const [source, setSource] = useState("def solve():\n    pass\n");
  const [language, setLanguage] = useState<"python" | "java" | "cpp">("python");
  const run = useMutation({
    mutationFn: () =>
      phase2Api.runCode({
        problem_id: problemId,
        language,
        source,
        is_submission: true,
      }),
  });
  const problem = (problemsQuery.data ?? []).find((item) => item.id === problemId);

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("coding")}</CardTitle>
        <CardDescription>{t("hiddenNote")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        <select
          className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
          value={problemId}
          onChange={(event) => {
            setProblemId(event.target.value);
            const chosen = (problemsQuery.data ?? []).find((item) => item.id === event.target.value);
            const starter = (chosen?.starter_code as Record<string, string> | undefined)?.[language];
            if (starter) setSource(starter);
          }}
        >
          <option value="">Choose a problem</option>
          {(problemsQuery.data ?? []).map((item) => (
            <option key={String(item.id)} value={String(item.id)}>
              {String(item.title)}
            </option>
          ))}
        </select>
        {problem ? <p className="text-[11px] text-muted">{String(problem.statement)}</p> : null}
        <select
          className="rounded-xl border border-border bg-surface px-3 py-2 text-sm"
          value={language}
          onChange={(event) => setLanguage(event.target.value as "python" | "java" | "cpp")}
        >
          <option value="python">Python</option>
          <option value="java">Java</option>
          <option value="cpp">C++</option>
        </select>
        <textarea
          value={source}
          onChange={(event) => setSource(event.target.value)}
          rows={10}
          spellCheck={false}
          className="w-full rounded-xl border border-border bg-bg/60 p-3 font-mono text-[12px]"
          aria-label="Code editor"
        />
        <div className="flex items-center gap-2">
          <Button size="sm" variant="secondary" loading={run.isPending} onClick={() => run.mutate()}>
            <Play /> {t("runSubmit")}
          </Button>
          {run.data ? (
            <Badge
              variant={
                run.data.verdict === "accepted" || run.data.verdict === "mock_accepted"
                  ? "success"
                  : "danger"
              }
            >
              {t(`verdicts.${run.data.verdict}` as never) ?? run.data.verdict}
            </Badge>
          ) : null}
        </div>
        {run.data?.error ? (
          <pre className="max-h-40 overflow-auto rounded-xl border border-danger/30 bg-danger/5 p-2 text-[11px] text-danger">
            {run.data.error}
          </pre>
        ) : null}
        {run.data?.output ? (
          <pre className="max-h-40 overflow-auto rounded-xl border border-border p-2 text-[11px]">
            {run.data.output}
          </pre>
        ) : null}
      </CardContent>
    </Card>
  );
}
