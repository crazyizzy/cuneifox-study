/**
 * Theme-aware chart palette.
 *
 * Chart.js draws on a canvas, where CSS `var(--token)` strings cannot be used.
 * This module resolves the theme tokens to concrete colors and derives a
 * categorical series palette from `--primary`, so charts follow the active
 * palette (light, dark, glass, snow, and every named theme) without any
 * hard-coded chart theme of their own.
 */

export interface ChartPalette {
  isDark: boolean;
  primary: string;
  /** Categorical colors; later series wrap around this list. */
  colors: string[];
  text: string;
  mutedText: string;
  grid: string;
  border: string;
  background: string;
  /** Opaque drawing surface used behind the chart and in exported PNGs. */
  surface: string;
  tooltipBackground: string;
  tooltipText: string;
}

export interface RgbColor {
  r: number;
  g: number;
  b: number;
  a: number;
}

const THEME_KEYS = [
  "--background",
  "--foreground",
  "--card",
  "--popover",
  "--muted-foreground",
  "--border",
  "--primary",
] as const;

const FALLBACK_VARS: Record<string, string> = {
  "--background": "#ffffff",
  "--foreground": "#111827",
  "--card": "#ffffff",
  "--popover": "#ffffff",
  "--muted-foreground": "#6b7280",
  "--border": "#e5e7eb",
  "--primary": "#2563eb",
};

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function channel(value: number): number {
  return clamp(Math.round(value), 0, 255);
}

export function parseCssColor(input: string): RgbColor | null {
  const value = input.trim().toLowerCase();
  if (!value) return null;

  const hex = /^#([0-9a-f]{3,8})$/.exec(value);
  if (hex) {
    const digits = hex[1];
    if (digits.length === 3 || digits.length === 4) {
      const r = parseInt(digits[0] + digits[0], 16);
      const g = parseInt(digits[1] + digits[1], 16);
      const b = parseInt(digits[2] + digits[2], 16);
      const a = digits.length === 4 ? parseInt(digits[3] + digits[3], 16) / 255 : 1;
      return { r, g, b, a };
    }
    if (digits.length === 6 || digits.length === 8) {
      return {
        r: parseInt(digits.slice(0, 2), 16),
        g: parseInt(digits.slice(2, 4), 16),
        b: parseInt(digits.slice(4, 6), 16),
        a: digits.length === 8 ? parseInt(digits.slice(6, 8), 16) / 255 : 1,
      };
    }
    return null;
  }

  const rgb = /^rgba?\(([^)]+)\)$/.exec(value);
  if (rgb) {
    const parts = rgb[1].split(/[\s,/]+/).filter(Boolean);
    if (parts.length < 3) return null;
    const channels = parts.slice(0, 3).map((part) => {
      const numeric = parseFloat(part);
      return part.endsWith("%") ? (numeric / 100) * 255 : numeric;
    });
    let alpha = 1;
    if (parts[3] !== undefined) {
      const numeric = parseFloat(parts[3]);
      alpha = parts[3].endsWith("%") ? numeric / 100 : numeric;
    }
    if (channels.some((value) => !Number.isFinite(value)) || !Number.isFinite(alpha)) {
      return null;
    }
    return {
      r: channel(channels[0]),
      g: channel(channels[1]),
      b: channel(channels[2]),
      a: clamp(alpha, 0, 1),
    };
  }

  return null;
}

export function rgbToCss({ r, g, b, a }: RgbColor): string {
  if (a >= 1) return `rgb(${r}, ${g}, ${b})`;
  return `rgba(${r}, ${g}, ${b}, ${Math.round(a * 1000) / 1000})`;
}

/** Parses `color` and multiplies its alpha by `alpha` (0–1). Invalid colors
 *  are returned unchanged so a caller never renders an empty fill. */
export function withAlpha(color: string, alpha: number): string {
  const parsed = parseCssColor(color);
  if (!parsed) return color;
  return rgbToCss({ ...parsed, a: clamp(parsed.a * alpha, 0, 1) });
}

export function rgbToHsl({ r, g, b }: RgbColor): { h: number; s: number; l: number } {
  const red = r / 255;
  const green = g / 255;
  const blue = b / 255;
  const max = Math.max(red, green, blue);
  const min = Math.min(red, green, blue);
  const lightness = (max + min) / 2;
  let hue = 0;
  let saturation = 0;

  if (max !== min) {
    const delta = max - min;
    saturation =
      lightness > 0.5 ? delta / (2 - max - min) : delta / (max + min);
    if (max === red) hue = (green - blue) / delta + (green < blue ? 6 : 0);
    else if (max === green) hue = (blue - red) / delta + 2;
    else hue = (red - green) / delta + 4;
    hue *= 60;
  }

  return { h: hue, s: saturation * 100, l: lightness * 100 };
}

export function hslToRgb(hue: number, saturation: number, lightness: number): RgbColor {
  const s = clamp(saturation, 0, 100) / 100;
  const l = clamp(lightness, 0, 100) / 100;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const h = (((hue % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((h % 2) - 1));
  let red = 0;
  let green = 0;
  let blue = 0;

  if (h < 1) [red, green, blue] = [c, x, 0];
  else if (h < 2) [red, green, blue] = [x, c, 0];
  else if (h < 3) [red, green, blue] = [0, c, x];
  else if (h < 4) [red, green, blue] = [0, x, c];
  else if (h < 5) [red, green, blue] = [x, 0, c];
  else [red, green, blue] = [c, 0, x];

  const m = l - c / 2;
  return {
    r: channel((red + m) * 255),
    g: channel((green + m) * 255),
    b: channel((blue + m) * 255),
    a: 1,
  };
}

function relativeLuminance({ r, g, b }: RgbColor): number {
  const linear = (value: number) => {
    const v = value / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

const SERIES_HUE_OFFSETS = [0, 38, -38, 152, 198, 92, 286, 326];
const SERIES_LIGHTNESS_OFFSETS = [0, 5, -5, 0, 4, -4, 3, -3];

/** Pure palette builder over resolved CSS token values. Exported for tests and
 *  reusable from anywhere that can supply the tokens. */
export function buildChartPalette(vars: Record<string, string | undefined>): ChartPalette {
  const read = (key: string) => {
    const value = (vars[key] ?? "").trim();
    return value || FALLBACK_VARS[key] || "";
  };

  const background = read("--background");
  const card = read("--card");
  const popover = read("--popover");
  const foreground = read("--foreground");
  const mutedForeground = read("--muted-foreground");
  const border = read("--border");
  const primary = read("--primary");

  const backgroundRgb = parseCssColor(background);
  const isDark = backgroundRgb ? relativeLuminance(backgroundRgb) < 0.4 : false;

  const opaque = (color: string) => {
    const parsed = parseCssColor(color);
    return parsed !== null && parsed.a >= 0.9;
  };
  // The chart panel and exported PNGs use the same inset surface as the page
  // background; card/popover stay behind tooltips and pie separators.
  const surface = opaque(background)
    ? background
    : opaque(card)
      ? card
      : opaque(popover)
        ? popover
        : isDark
          ? "#15141a"
          : "#ffffff";
  const tooltipBackground = opaque(popover)
    ? popover
    : opaque(card)
      ? card
      : isDark
        ? "#242220"
        : "#ffffff";

  const base = parseCssColor(primary) ?? { r: 37, g: 99, b: 235, a: 1 };
  const hsl = rgbToHsl(base);
  const baseLightness = isDark
    ? clamp(hsl.l, 54, 74)
    : clamp(hsl.l, 36, 58);
  const baseSaturation = clamp(hsl.s < 18 ? 58 : hsl.s, 46, 84);

  const colors = SERIES_HUE_OFFSETS.map((offset, index) => {
    if (index === 0) return rgbToCss({ ...base, a: 1 });
    const lightness = clamp(
      baseLightness + (SERIES_LIGHTNESS_OFFSETS[index] ?? 0),
      isDark ? 46 : 32,
      isDark ? 82 : 66,
    );
    return rgbToCss(
      hslToRgb(hsl.h + offset, baseSaturation, lightness),
    );
  });

  return {
    isDark,
    primary: rgbToCss({ ...base, a: 1 }),
    colors,
    text: foreground,
    mutedText: mutedForeground,
    grid: withAlpha(border, 0.7),
    border,
    background,
    surface,
    tooltipBackground,
    tooltipText: foreground,
  };
}

/** Read the live theme tokens from the document root. Safe to call during
 *  render in a client component; without a DOM it returns the light fallback. */
export function readChartPalette(): ChartPalette {
  if (typeof window === "undefined" || typeof document === "undefined") {
    return buildChartPalette({});
  }
  const styles = window.getComputedStyle(document.documentElement);
  const vars: Record<string, string> = {};
  for (const key of THEME_KEYS) {
    vars[key] = styles.getPropertyValue(key);
  }
  return buildChartPalette(vars);
}

export { THEME_KEYS };
