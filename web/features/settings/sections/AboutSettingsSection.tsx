"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { SettingRow, SettingSection, SettingsPageHeader } from "@/components/settings/shared";
import {
  clientEdition,
  normalizeVersionTag,
  type ClientEdition,
} from "@/lib/version";

export default function AboutSettingsPage() {
  const { t } = useTranslation();
  const currentVersion =
    normalizeVersionTag(process.env.NEXT_PUBLIC_APP_VERSION) ?? "—";
  // The user agent only exists in the browser; start from the server's view.
  const [edition, setEdition] = useState<ClientEdition>(() =>
    clientEdition(""),
  );
  useEffect(() => setEdition(clientEdition()), []);

  return (
    <div data-tour="tour-about" className="pb-8">
      <SettingsPageHeader title={t("About")} />

      <section className="relative mb-10 overflow-hidden border-y border-[var(--border)]/60 py-7">
        <div
          aria-hidden
          className="pointer-events-none absolute -right-12 -top-16 h-40 w-40 rounded-full border-[28px] border-[var(--foreground)]/[0.025]"
        />
        <div className="relative flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="mb-2 flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.16em] text-[var(--muted-foreground)]">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {t("Running version")}
            </div>
            <div className="font-serif text-[38px] font-semibold leading-none tracking-[-0.035em] text-[var(--foreground)]">
              {edition.short} {currentVersion}
            </div>
            <div className="mt-2 text-[13px] text-[var(--muted-foreground)]">
              {edition.full} {currentVersion}
            </div>
          </div>
        </div>
      </section>

      <SettingSection title={t("Software")}>
        <SettingRow
          title={t("Current version")}
          control={<CodeValue value={currentVersion} />}
        />
      </SettingSection>

      <SettingSection title={t("Technology partner")}>
        <p className="mb-3 pt-3.5 text-[13px] leading-relaxed text-[var(--muted-foreground)]">
          {t("Thanks to SiliconFlow for supporting Cuneifox with model inference services.")}
        </p>
        <a
          href="https://www.siliconflow.cn/"
          target="_blank"
          rel="noreferrer noopener"
          className="inline-block max-w-full rounded-md focus-visible:outline-2 focus-visible:outline-offset-2"
        >
          <Image
            src="/partners/powered-by-siliconflow.svg"
            alt={t("Powered by SiliconFlow")}
            width={199}
            height={53}
            className="h-auto max-w-full dark:hidden"
          />
          <Image
            src="/partners/powered-by-siliconflow-dark.svg"
            alt={t("Powered by SiliconFlow")}
            width={199}
            height={53}
            className="hidden h-auto max-w-full dark:block"
          />
        </a>
      </SettingSection>
    </div>
  );
}

function CodeValue({ value }: { value: string }) {
  return (
    <code className="rounded-md bg-[var(--accent)]/60 px-2 py-1 text-[11.5px] tabular-nums text-[var(--foreground)]">
      {value}
    </code>
  );
}
