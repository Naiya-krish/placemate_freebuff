"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Play } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";

type Problem = {
  id: string;
  slug: string;
  title: string;
  statement: string;
  topic: string;
  difficulty: string;
  languages: string[];
  starter_code: Record<string, string>;
};

/**
 * Coding playground. User code is sent to the sandbox service, never executed
 * in the API process. Hidden test cases are never returned by any endpoint.
 */
export function CodingPlayground() {
  const t = useTranslations("phase2.tests");
  const enabled = useFlag("CODING_TESTS_ENABLED");
  const problemsQuery = useQuery<Problem[]>({
    queryKey: ["coding-problems"],
    queryFn: () => phase2Api.codeProblems() as Promise<Problem[]>,
    enabled,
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
  const problems = problemsQuery.data ?? [];
  const problem = problems.find((item) => item.id === problemId);

  if (!enabled) return null;

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{t("coding")}</CardTitle>
          <CardDescription>{t("hiddenNote")}</CardDescription>
        </div>
      </CardHeader>
      <CardContent className="space-y-2">
        <select
          className="w-full rounded-xl border border-border bg-surface px-3 py-2 text-sm"
          value={problemId}
          onChange={(event) => {
            setProblemId(event.target.value);
            const chosen = problems.find((item) => item.id === event.target.value);
            const starter = chosen?.starter_code?.[language];
            if (starter) setSource(starter);
          }}
        >
          <option value="">Choose a problem</option>
          {problems.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title}
            </option>
          ))}
        </select>
        {problem ? <p className="text-[11px] text-muted">{problem.statement}</p> : null}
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
          <Button
            size="sm"
            variant="secondary"
            loading={run.isPending}
            disabled={!problemId}
            onClick={() => run.mutate()}
          >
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
              {run.data.verdict.replace(/_/g, " ")}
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
