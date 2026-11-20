"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Mic, Square, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { phase2Api } from "@/lib/api";
import { useFlag } from "@/lib/flags";
import type { DeliveryMetrics, Language, VoiceTranscript } from "@/lib/types";
import { cn, formatDuration } from "@/lib/utils";

interface VoiceRecorderProps {
  language: Language;
  onTranscript: (transcript: VoiceTranscript, editedText: string) => void;
  onFallback: () => void;
}

/**
 * MediaRecorder with chunked upload. The audio blob goes straight to the API,
 * which transcribes it in memory and deletes it. Nothing is written to storage
 * and the component keeps no audio after the upload resolves.
 */
export function VoiceRecorder({ language, onTranscript, onFallback }: VoiceRecorderProps) {
  const t = useTranslations("phase2.voice");
  const enabled = useFlag("VOICE_ENABLED");
  const [state, setState] = useState<"idle" | "recording" | "uploading" | "done" | "denied">(
    "idle",
  );
  const [seconds, setSeconds] = useState(0);
  const [transcript, setTranscript] = useState<VoiceTranscript | null>(null);
  const [text, setText] = useState("");
  const [delivery, setDelivery] = useState<DeliveryMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startedAt = useRef(0);

  useEffect(
    () => () => {
      if (timerRef.current) clearInterval(timerRef.current);
      recorderRef.current?.stream.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  const start = useCallback(async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setState("denied");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        chunksRef.current = [];
        setState("uploading");
        try {
          const result = await phase2Api.transcribe(
            blob,
            language,
            (Date.now() - startedAt.current) / 1000,
          );
          setTranscript(result);
          setText(result.text);
          setState("done");
          // Audio is gone from memory here; the API never persisted it.
        } catch (err) {
          setError((err as Error).message);
          setState("idle");
        }
      };
      recorder.start(1000);
      recorderRef.current = recorder;
      startedAt.current = Date.now();
      setSeconds(0);
      setState("recording");
      timerRef.current = setInterval(() => {
        setSeconds((value) => {
          if (value >= 179) {
            recorder.stop();
            return 180;
          }
          return value + 1;
        });
      }, 1000);
    } catch {
      setState("denied");
    }
  }, [language]);

  const stop = useCallback(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    recorderRef.current?.stop();
  }, []);

  const reset = useCallback(() => {
    setTranscript(null);
    setText("");
    setDelivery(null);
    setState("idle");
    setSeconds(0);
  }, []);

  const checkDelivery = useCallback(async () => {
    if (!text.trim()) return;
    try {
      setDelivery(await phase2Api.delivery(text, language));
    } catch {
      /* delivery tips are optional */
    }
  }, [language, text]);

  if (!enabled) return null;

  return (
    <div className="space-y-2 rounded-xl border border-border/70 bg-surface/40 p-3">
      <div className="flex items-center gap-2">
        {state === "idle" || state === "denied" ? (
          <Button size="sm" type="button" onClick={start}>
            <Mic /> {t("record")}
          </Button>
        ) : null}
        {state === "recording" ? (
          <Button size="sm" type="button" variant="danger" onClick={stop}>
            <Square /> {t("stop")}
          </Button>
        ) : null}
        {state === "recording" ? (
          <span className="flex items-center gap-2 text-xs text-danger" aria-live="polite">
            <span className="size-2 animate-pulse rounded-full bg-danger" aria-hidden />
            {formatDuration(seconds)}
          </span>
        ) : null}
        {state === "uploading" ? (
          <span className="text-xs text-muted">{t("transcribing")}</span>
        ) : null}
        {state === "done" ? (
          <Button size="sm" variant="ghost" type="button" onClick={reset}>
            <Trash2 /> {t("rerecord")}
          </Button>
        ) : null}
        <button
          type="button"
          onClick={onFallback}
          className="ml-auto text-[11px] text-accent underline-offset-2 hover:underline"
        >
          {t("fallback")}
        </button>
      </div>

      {state === "denied" ? (
        <p className="text-[11px] text-warning">{t("permissionDenied")}</p>
      ) : null}
      {error ? <p className="text-[11px] text-danger">{error}</p> : null}

      {state === "done" && transcript ? (
        <div className="space-y-2">
          <p className="text-[10px] text-muted">
            {t("deleted")} · confidence {Math.round(transcript.confidence * 100)}%
          </p>
          {transcript.low_confidence_spans.length ? (
            <p className="text-[11px] text-warning">
              {t("lowConfidence")}: {transcript.low_confidence_spans.join(", ")}
            </p>
          ) : null}
          <label className="block text-[11px] font-semibold" htmlFor="voice-edit">
            {t("edit")}
          </label>
          <textarea
            id="voice-edit"
            value={text}
            rows={5}
            onChange={(event) => setText(event.target.value)}
            onBlur={() => void checkDelivery()}
            className="w-full rounded-xl border border-border bg-bg/60 p-2 text-sm"
          />
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              type="button"
              onClick={() => transcript && onTranscript(transcript, text)}
            >
              Use this answer
            </Button>
          </div>
          {delivery ? (
            <div
              className={cn(
                "rounded-xl border border-border/70 bg-card/50 p-2 text-[11px] text-muted",
              )}
            >
              <p className="font-semibold text-fg">{t("delivery")}</p>
              <p>
                {t("wpm", { count: delivery.words_per_minute })} ·{" "}
                {t("fillers", { count: delivery.filler_count })}
              </p>
              <p className="mt-1">{delivery.note}</p>
              <p className="mt-1">{t("deliveryNote")}</p>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
