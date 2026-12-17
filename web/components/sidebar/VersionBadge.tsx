"use client";

import Link from "next/link";
import type { MouseEventHandler } from "react";
import { useTranslation } from "react-i18next";
import Tooltip from "@/shared/ui/Tooltip";
import { normalizeVersionTag } from "@/lib/version";

interface VersionBadgeProps {
  onNavigate?: MouseEventHandler<HTMLAnchorElement>;
}

export function VersionBadge({ onNavigate }: VersionBadgeProps) {
  const { t } = useTranslation();
  const version = normalizeVersionTag(process.env.NEXT_PUBLIC_APP_VERSION);
  const label = version ? `Cuneifox ${version}` : t("Current version");
  const dot = "bg-[color-mix(in_srgb,var(--muted-foreground)_35%,transparent)]";

  return (
    <Tooltip label={label} side="right">
      <Link
        href="/settings/about"
        prefetch={false}
        onClick={onNavigate}
        aria-label={label}
        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-[var(--muted-foreground)] transition-colors hover:bg-background/50 hover:text-[var(--foreground)]"
      >
        <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      </Link>
    </Tooltip>
  );
}
