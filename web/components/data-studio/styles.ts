/** Shared Tailwind class strings for Data Studio. They lean on the same
 *  semantic theme tokens as the rest of the app so every palette follows. */

export const CARD_CLASS =
  "overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--card)]";

export const CARD_HEADER_CLASS =
  "flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] px-5 py-4";

export const CARD_TITLE_CLASS =
  "text-[14px] font-semibold leading-snug tracking-[-0.01em] text-[var(--foreground)]";

export const CARD_SUBTITLE_CLASS =
  "mt-0.5 text-[12px] leading-relaxed text-[var(--muted-foreground)]";

export const FIELD_LABEL_CLASS =
  "block text-[11px] font-medium uppercase tracking-[0.06em] text-[var(--muted-foreground)]";

export const FIELD_CONTROL_CLASS =
  "mt-1.5 w-full rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-2 text-[12.5px] text-[var(--foreground)] placeholder:text-[var(--muted-foreground)]/70 focus:border-[var(--primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-55";

export const FIELD_HINT_CLASS =
  "mt-1 text-[11px] leading-relaxed text-[var(--muted-foreground)]";

const BUTTON_BASE =
  "inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-50";

const BUTTON_SIZES = {
  sm: "px-2.5 py-1.5 text-[11.5px] leading-[16px]",
  md: "px-3.5 py-2 text-[12.5px] leading-[18px]",
};

const BUTTON_VARIANTS = {
  primary:
    "bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90",
  secondary:
    "border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] hover:bg-[var(--muted)]",
  ghost:
    "text-[var(--muted-foreground)] hover:bg-[var(--muted)] hover:text-[var(--foreground)]",
};

export function buttonClass(
  variant: keyof typeof BUTTON_VARIANTS = "secondary",
  size: keyof typeof BUTTON_SIZES = "md",
): string {
  return `${BUTTON_BASE} ${BUTTON_SIZES[size]} ${BUTTON_VARIANTS[variant]}`;
}
