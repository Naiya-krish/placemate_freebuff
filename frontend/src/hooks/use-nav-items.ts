"use client";

import { useMemo } from "react";
import {
  BarChart3,
  BookOpen,
  CalendarClock,
  ClipboardCheck,
  FileText,
  FolderKanban,
  GraduationCap,
  LayoutDashboard,
  Map,
  MessagesSquare,
  Settings,
  ShieldCheck,
  Users,
  UsersRound,
  Waypoints,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useFlags } from "@/lib/flags";
import type { Role } from "@/lib/types";

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Shown in the mobile bottom bar (max 5). */
  mobile?: boolean;
  /** Extra words so ⌘K search matches what a student would type. */
  keywords?: string;
}

/**
 * The one place that decides which pages a role can reach.
 *
 * The sidebar, the mobile bottom bar and the ⌘K palette all read this list, so a
 * page cannot be reachable in one and invisible in another — which is exactly
 * what happened before slice A4 (the palette knew 6 of 12 destinations).
 *
 * Every flag-gated entry keeps its gate: a page hidden by a flag is hidden
 * everywhere, and stays reachable only when the flag is on.
 */
export function useNavItems(role: Role): NavItem[] {
  const t = useTranslations("nav");
  const flags = useFlags((state) => state.config?.flags);

  return useMemo<NavItem[]>(() => {
    const on = (name: string) => Boolean(flags?.[name]);
    const student: NavItem[] = [
      {
        label: t("overview"),
        href: "/dashboard",
        icon: LayoutDashboard,
        mobile: true,
        keywords: "home readiness score",
      },
      {
        label: t("resume"),
        href: "/dashboard/resume",
        icon: FileText,
        mobile: true,
        keywords: "upload analysis suggestions",
      },
      {
        label: t("interviews"),
        href: "/dashboard/interviews",
        icon: MessagesSquare,
        mobile: true,
        keywords: "mock practice feedback round",
      },
      ...(on("PROJECT_INTERVIEW_ENABLED")
        ? [
            {
              label: t("projects"),
              href: "/dashboard/projects",
              icon: FolderKanban,
              keywords: "project evidence architecture explain",
            },
          ]
        : []),
      ...(on("HR_DEPTH_ENABLED")
        ? [
            {
              label: t("hr"),
              href: "/dashboard/hr",
              icon: BookOpen,
              keywords: "behavioural star competency story library",
            },
          ]
        : []),
      ...(on("ROADMAP_ENABLED")
        ? [
            {
              label: t("roadmap"),
              href: "/dashboard/roadmap",
              icon: Map,
              keywords: "plan skills tasks",
            },
          ]
        : []),
      ...(on("TRACKS_ENABLED")
        ? [
            {
              label: t("tracks"),
              href: "/dashboard/tracks",
              icon: Waypoints,
              keywords: "branch specialization",
            },
          ]
        : []),
      ...(on("HUMAN_MOCK_ENABLED")
        ? [
            {
              label: t("review"),
              href: "/dashboard/reviews",
              icon: GraduationCap,
              keywords: "mentor human review",
            },
          ]
        : []),
      ...(on("PEER_ROUNDS_ENABLED")
        ? [
            {
              label: t("peer"),
              href: "/dashboard/peer",
              icon: Users,
              keywords: "peer practice partner",
            },
          ]
        : []),
      ...(on("LIVE_SESSIONS_ENABLED")
        ? [
            {
              label: t("sessions"),
              href: "/dashboard/sessions",
              icon: CalendarClock,
              keywords: "live booking slot mentor",
            },
          ]
        : []),
      ...(on("APTITUDE_ENABLED") || on("CODING_TESTS_ENABLED")
        ? [
            {
              label: t("tests"),
              href: "/dashboard/tests",
              icon: ClipboardCheck,
              keywords: "aptitude coding test assessment",
            },
          ]
        : []),
      ...(on("GD_ENABLED")
        ? [
            {
              label: t("discussion"),
              href: "/dashboard/discussion",
              icon: UsersRound,
              keywords: "group discussion gd",
            },
          ]
        : []),
      {
        label: t("privacy"),
        href: "/settings/privacy",
        icon: ShieldCheck,
        keywords: "consent export delete data",
      },
      {
        label: t("settings"),
        href: "/settings",
        icon: Settings,
        mobile: true,
        keywords: "profile language appearance",
      },
    ];

    const mentor: NavItem[] = [
      ...(on("MENTOR_REVIEW_ENABLED")
        ? [
            {
              label: t("mentor"),
              href: "/mentor",
              icon: GraduationCap,
              mobile: true,
              keywords: "queue blind score",
            },
          ]
        : []),
      { label: t("settings"), href: "/settings", icon: Settings, mobile: true },
    ];

    if (role === "student") return student;
    if (role === "mentor" || role === "faculty") return mentor;
    if (role === "officer") {
      return [
        {
          label: t("analytics"),
          href: "/officer",
          icon: BarChart3,
          mobile: true,
          keywords: "cohort report readiness export",
        },
        { label: t("settings"), href: "/settings", icon: Settings, mobile: true },
      ];
    }
    return [
      {
        label: t("admin"),
        href: "/admin",
        icon: ShieldCheck,
        mobile: true,
        keywords: "colleges questions rubrics content gate",
      },
      {
        label: t("analytics"),
        href: "/officer",
        icon: BarChart3,
        mobile: true,
        keywords: "cohort report readiness export",
      },
      { label: t("settings"), href: "/settings", icon: Settings, mobile: true },
    ];
  }, [role, t, flags]);
}

/** The mobile bottom bar shows at most five destinations. */
export function mobileNavItems(items: NavItem[]): NavItem[] {
  return items.filter((item) => item.mobile).slice(0, 5);
}
