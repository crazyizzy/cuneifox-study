"use client";

import { usePathname } from "next/navigation";
import { useTranslation } from "react-i18next";

import { AsleepFoxArt, AwakeFoxArt } from "./PetFoxArt";
import { usePetSleep } from "./usePetSleep";
import styles from "./PetFox.module.css";

export { PET_FOX_SLEEP_STORAGE_KEY } from "./usePetSleep";

const BRAND_NAME = "Cuneifox";

/** Public/identity routes where a floating pet would get in the way. */
const HIDDEN_PREFIXES = ["/login", "/register", "/handoff"];

function isHiddenRoute(pathname: string | null): boolean {
  if (!pathname) return false;
  return HIDDEN_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

/**
 * A small, sleepable pet fox that lives in the app frame.
 *
 * Awake it sits on its clay mat, tail swaying and blinking; click it (or use
 * the keyboard) and it curls up with closed eyes and drifting Zzz. The state
 * paints immediately from localStorage, then syncs through the account's pet
 * endpoint so another device or tab sees the same nap. If the server is
 * unreachable the local choice still works and is pushed on the next sync.
 * No AI calls are involved: the widget is local art, CSS, and one boolean.
 */
export default function PetFox() {
  const pathname = usePathname();
  const { t } = useTranslation();
  const hidden = isHiddenRoute(pathname);
  const { asleep, toggle } = usePetSleep(!hidden);

  if (hidden) return null;

  const label = asleep ? t("Wake Cuneifox") : t("Put Cuneifox to sleep");
  const hint = asleep
    ? t("Cuneifox is asleep. Click to wake.")
    : t("Cuneifox is awake. Click to tuck in.");
  const status = asleep
    ? t("Cuneifox is asleep")
    : t("Cuneifox is awake");

  return (
    <aside
      className={styles.dock}
      data-pet-fox="cuneifox"
      data-asleep={asleep ? "true" : "false"}
      aria-label={t("Pet fox")}
    >
      <button
        type="button"
        className={styles.button}
        onClick={toggle}
        aria-label={label}
        title={hint}
      >
        <span className={styles.bubble} aria-hidden="true">
          {asleep ? "Zzz" : "Hi!"}
        </span>
        <span className={styles.art} aria-hidden="true">
          {asleep ? (
            <AsleepFoxArt className={styles.svg} />
          ) : (
            <AwakeFoxArt className={styles.svg} />
          )}
        </span>
        <span className={styles.name} aria-hidden="true">
          {BRAND_NAME}
        </span>
      </button>
      <span className={styles.tip} aria-hidden="true">
        {hint}
      </span>
      <span className={styles.status} role="status">
        {status}
      </span>
    </aside>
  );
}
