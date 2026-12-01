"use client";

import { useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { NextIntlClientProvider, type AbstractIntlMessages } from "next-intl";
import { ThemeProvider } from "@/components/theme-provider";
import { useSessionBootstrap } from "@/hooks/use-session";
import { PwaRegister } from "@/components/pwa-register";
import { PointerEffects } from "@/components/pointer-effects";
import { useFlags } from "@/lib/flags";

function SessionBootstrap() {
  useSessionBootstrap();
  return null;
}

/**
 * Feature flags come from `GET /config` so the backend stays the single source
 * of truth. Until it loads, every flag reads as off (safer default).
 */
function ConfigBootstrap() {
  const load = useFlags((state) => state.load);
  useEffect(() => {
    void load();
  }, [load]);
  return null;
}

export function Providers({
  children,
  locale,
  messages,
}: {
  children: React.ReactNode;
  locale: string;
  messages: AbstractIntlMessages;
}) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <NextIntlClientProvider locale={locale} messages={messages} timeZone="Asia/Kolkata">
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <ConfigBootstrap />
          <SessionBootstrap />
          {children}
          <PwaRegister />
          <PointerEffects />
        </QueryClientProvider>
      </ThemeProvider>
    </NextIntlClientProvider>
  );
}
