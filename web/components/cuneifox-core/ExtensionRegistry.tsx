"use client";

import {
  BarChart3,
  Calculator,
  ChevronRight,
  FileText,
  Palette,
  Puzzle,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { pageGridClass } from "@/components/layout/FeaturePage";
import type { CuneifoxExtension, CuneifoxTool } from "@/lib/cuneifox-api";

const EXTENSION_ICONS: Record<string, LucideIcon> = {
  calculator: Calculator,
  chart: BarChart3,
  "file-text": FileText,
  palette: Palette,
  sparkles: Sparkles,
  puzzle: Puzzle,
};

function statusLabel(extension: CuneifoxExtension): string {
  if (extension.status === "installed") return "Installed locally";
  if (extension.source === "user") return "User manifest";
  return "Link only";
}

export function ExtensionRegistry({
  extensions,
  tools,
}: {
  extensions: CuneifoxExtension[];
  tools: CuneifoxTool[];
}) {
  return (
    <div className={pageGridClass(3)}>
      {extensions.map((extension) => {
        const Icon = EXTENSION_ICONS[extension.icon] ?? Puzzle;
        const installed = extension.status === "installed";
        const wiredTools = tools.filter((tool) => extension.tools.includes(tool.id));
        return (
          <article
            key={extension.id}
            className="flex min-w-0 flex-col gap-3 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5"
          >
            <div className="flex items-start justify-between gap-2">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--foreground)]">
                <Icon size={17} strokeWidth={1.8} aria-hidden />
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10.5px] ${
                  installed
                    ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                    : "border border-[var(--border)] text-[var(--muted-foreground)]"
                }`}
              >
                {statusLabel(extension)}
              </span>
            </div>
            <div className="min-w-0">
              <h3 className="text-[13.5px] font-semibold text-[var(--foreground)]">
                {extension.name}
              </h3>
              <p className="mt-1 text-[12px] leading-relaxed text-[var(--muted-foreground)]">
                {extension.description}
              </p>
            </div>
            {wiredTools.length > 0 && (
              <p className="text-[11px] leading-relaxed text-[var(--muted-foreground)]">
                Wired tools:{" "}
                <span className="text-[var(--foreground)]">
                  {wiredTools.map((tool) => tool.name).join(" · ")}
                </span>
              </p>
            )}
            {extension.href ? (
              <Link
                href={extension.href}
                className="mt-auto inline-flex items-center gap-1 text-[12px] font-medium text-[var(--primary)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
              >
                Open {extension.name}
                <ChevronRight size={13} aria-hidden />
              </Link>
            ) : (
              <span className="mt-auto text-[11px] text-[var(--muted-foreground)]">
                {extension.id === "fox-pet"
                  ? "Lives in the app shell — click the fox to toggle sleep."
                  : "No page link"}
              </span>
            )}
          </article>
        );
      })}
    </div>
  );
}
