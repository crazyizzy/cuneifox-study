/**
 * Theme persistence utilities.
 * An explicit palette is stored as itself. "system", and a missing value,
 * follow the OS and must not freeze the first detected palette into storage.
 */

import { browserStorage } from "@/shared/storage";
import {
  NEW_THEME_PALETTE_KEYS,
  NEW_THEME_SPECS,
  getThemeMetadata,
  isExplicitTheme,
  isThemePreference,
  type NewThemeId,
  type Theme,
  type ThemePreference,
} from "./themes";

export type { Theme, ThemePreference } from "./themes";
export {
  NEW_THEME_IDS,
  NEW_THEME_SPECS,
  THEME_IDS,
  isDarkTheme,
  isExplicitTheme,
  isThemePreference,
} from "./themes";

export const THEME_STORAGE_KEY = "cuneifox-theme";
export const THEME_EVENT = "cuneifox:theme";

let themeRevision = 0;

/**
 * Monotonic count of local theme changes. The app shell snapshots this before
 * asking the server for the saved theme so an in-flight response can tell that
 * the user already picked something in this tab.
 */
export function getThemeRevision(): number {
  return themeRevision;
}

let themeEventAttached = false;

function attachThemeEventListener(): void {
  if (themeEventAttached || typeof window === "undefined") return;
  themeEventAttached = true;
  window.addEventListener(THEME_EVENT, (event: Event) => {
    const next = (event as CustomEvent<{ theme?: unknown }>).detail?.theme;
    if (isThemePreference(next)) {
      setTheme(next);
    }
  });
}

type ThemeChangeListener = (theme: Theme) => void;
const themeListeners = new Set<ThemeChangeListener>();

let systemMedia: MediaQueryList | null = null;
let systemMediaHandler: ((event: MediaQueryListEvent) => void) | null = null;

function followsSystem(preference: ThemePreference | null): boolean {
  return preference === null || preference === "system";
}

/**
 * Subscribe to resolved theme changes (explicit choices and live OS updates).
 */
export function subscribeToThemeChanges(listener: ThemeChangeListener): () => void {
  themeListeners.add(listener);
  return () => themeListeners.delete(listener);
}

/**
 * Notify all listeners of a resolved theme change.
 */
function notifyThemeChange(theme: Theme): void {
  themeListeners.forEach((listener) => listener(theme));
}

function readStoredPreferenceRaw(): string | null {
  if (typeof window === "undefined") return null;

  try {
    return browserStorage.readRaw("local", THEME_STORAGE_KEY);
  } catch (e) {
    // Silently fail - localStorage may be disabled
    return null;
  }
}

/**
 * Stored choice, including "system". Missing or unrecognized values are null,
 * which means "follow the OS" without writing anything.
 */
export function getStoredThemePreference(): ThemePreference | null {
  const stored = readStoredPreferenceRaw();
  if (stored === "system" || isExplicitTheme(stored)) return stored;
  return null;
}

/**
 * Explicit stored palette. "system" and a missing value return null so callers
 * can fall through to the live OS palette without treating it as a choice.
 */
export function getStoredTheme(): Theme | null {
  const preference = getStoredThemePreference();
  if (!preference || preference === "system") return null;
  return preference;
}

/**
 * Save a theme preference to localStorage.
 * Pass "system" to remember that the OS should keep winning.
 */
export function saveThemeToStorage(theme: ThemePreference): boolean {
  if (typeof window === "undefined") return false;

  try {
    return browserStorage.writeRaw("local", THEME_STORAGE_KEY, theme);
  } catch (e) {
    // Silently fail - localStorage may be disabled or full
    return false;
  }
}

/**
 * Get system preference for theme.
 * Light systems get "snow" (the pure-white Default theme); dark systems get
 * "dark". Must stay in sync with ThemeScript.
 */
export function getSystemTheme(): Theme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "snow";
  }

  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "snow";
}

/** Resolve a preference to the palette that should be on the document. */
export function resolveTheme(preference: ThemePreference | null): Theme {
  if (preference && preference !== "system") return preference;
  return getSystemTheme();
}

/**
 * Apply a resolved palette to the document.
 */
export function applyThemeToDocument(theme: Theme): void {
  if (typeof document === "undefined") return;

  const html = document.documentElement;

  html.classList.remove("dark", "theme-glass", "theme-snow", "anime");
  html.setAttribute("data-ui-theme", theme);
  const metadata = getThemeMetadata(theme);
  if (metadata.art) {
    html.setAttribute("data-theme-art", metadata.art);
  } else {
    html.removeAttribute("data-theme-art");
  }
  for (const key of NEW_THEME_PALETTE_KEYS) html.style.removeProperty(key);

  if (theme === "light") {
    return;
  } else if (theme === "dark") {
    html.classList.add("dark");
  } else if (theme === "glass") {
    html.classList.add("dark", "theme-glass");
  } else if (theme === "snow") {
    html.classList.add("theme-snow");
  } else {
    const spec = NEW_THEME_SPECS[theme as NewThemeId];
    if (!spec) return;
    if (spec.anime) html.classList.add("anime");
    if (spec.dark) html.classList.add("dark");
    for (const [key, value] of Object.entries(spec.palette)) {
      html.style.setProperty(key, value);
    }
  }
}

function detachSystemThemeListener(): void {
  if (systemMedia && systemMediaHandler) {
    systemMedia.removeEventListener("change", systemMediaHandler);
  }
  systemMedia = null;
  systemMediaHandler = null;
}

/**
 * Subscribe while the preference follows the OS. Explicit palettes detach.
 * Rebinding replaces any previous listener so a new matchMedia mock or a
 * preference change cannot stack handlers.
 */
function syncSystemThemeSubscription(preference: ThemePreference | null): void {
  detachSystemThemeListener();
  if (!followsSystem(preference)) return;
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return;
  }

  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const onChange = (event: MediaQueryListEvent) => {
    if (!followsSystem(getStoredThemePreference())) {
      detachSystemThemeListener();
      return;
    }
    const next: Theme = event.matches ? "dark" : "snow";
    applyThemeToDocument(next);
    notifyThemeChange(next);
  };
  media.addEventListener("change", onChange);
  systemMedia = media;
  systemMediaHandler = onChange;
}

/**
 * Initialize theme on app startup from the localStorage paint cache.
 * Priority: explicit localStorage palette > live system preference.
 * A missing value follows the OS and is not written back. AppShellContext
 * then adopts the server's saved theme once /api/settings/ui responds.
 */
export function initializeTheme(): Theme {
  attachThemeEventListener();
  const preference = getStoredThemePreference();
  const resolved = resolveTheme(preference);
  applyThemeToDocument(resolved);
  syncSystemThemeSubscription(preference);
  return resolved;
}

/**
 * Set a preference and persist it.
 * "system" is stored as the choice itself; the document gets the live palette.
 */
export function setTheme(theme: ThemePreference): void {
  themeRevision += 1;
  const resolved = resolveTheme(theme);
  applyThemeToDocument(resolved);
  saveThemeToStorage(theme);
  syncSystemThemeSubscription(theme);
  notifyThemeChange(resolved);
}

/**
 * Adopt the account's persisted theme preference at startup.
 *
 * The server is the source of truth for the theme; localStorage is only the
 * immediate pre-paint cache, so adoption replaces a stale cached value. A local
 * change made while the request was in flight (revision moved) wins, so a slow
 * response can never undo a selection the user just made in this tab.
 */
export function adoptServerTheme(
  theme: unknown,
  revisionAtRequest: number = themeRevision,
): Theme | null {
  if (!isThemePreference(theme)) return null;
  if (revisionAtRequest !== themeRevision) return null;
  setTheme(theme);
  return resolveTheme(theme);
}
