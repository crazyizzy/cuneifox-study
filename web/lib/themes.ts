/**
 * Built-in appearance registry.
 *
 * The four original themes are CSS-driven; every added theme publishes a
 * compact set of semantic CSS variables which are applied inline on the
 * document root. Keeping the palette data here lets the pre-hydration theme
 * script, the settings previews, and the live document share one source.
 */

export type BaseTheme = "light" | "dark" | "glass" | "snow";

export const NEW_THEME_IDS = [
  "anime",
  "anime-night",
  "catppuccin-mocha",
  "catppuccin-latte",
  "tokyo-night",
  "synthwave-84",
  "dracula",
  "nord",
  "rose-pine",
  "gruvbox-dark",
  "everforest-dark",
  "kanagawa",
  "one-dark",
  "ayu-mirage",
  "cyberpunk",
  "matrix",
  "solarized-light",
] as const;

export type NewThemeId = (typeof NEW_THEME_IDS)[number];

export type Theme = BaseTheme | NewThemeId;

/** Explicit palette, or "system" to follow prefers-color-scheme. */
export type ThemePreference = Theme | "system";

export type ThemePreviewPalette = {
  bg: string;
  fg: string;
  card: string;
  primary: string;
  muted: string;
  border: string;
};

export type NewThemeSpec = {
  label: string;
  dark: boolean;
  anime?: boolean;
  palette: Record<string, string>;
  preview: ThemePreviewPalette;
};

type ThemeInput = {
  bg: string;
  fg: string;
  card: string;
  primary: string;
  primaryFg: string;
  muted: string;
  mutedFg: string;
  border: string;
  destructive: string;
  secondary?: string;
  accent?: string;
  accentFg?: string;
  destructiveFg?: string;
  input?: string;
  ring?: string;
  overlay?: string;
  raised?: string;
};

function buildTheme(label: string, dark: boolean, input: ThemeInput): NewThemeSpec {
  return {
    label,
    dark,
    palette: {
      "--background": input.bg,
      "--foreground": input.fg,
      "--card": input.card,
      "--card-foreground": input.fg,
      "--popover": input.card,
      "--popover-foreground": input.fg,
      "--primary": input.primary,
      "--primary-foreground": input.primaryFg,
      "--secondary": input.secondary ?? input.card,
      "--secondary-foreground": input.fg,
      "--muted": input.muted,
      "--muted-foreground": input.mutedFg,
      "--accent": input.accent ?? input.muted,
      "--accent-foreground": input.accentFg ?? input.fg,
      "--destructive": input.destructive,
      "--destructive-foreground": input.destructiveFg ?? (dark ? "#1a101f" : "#ffffff"),
      "--border": input.border,
      "--input": input.input ?? input.border,
      "--ring": input.ring ?? input.primary,
      "--overlay":
        input.overlay ?? (dark ? "rgba(0, 0, 0, 0.55)" : "rgba(20, 12, 28, 0.35)"),
      "--surface-raised": input.raised ?? input.card,
    },
    preview: {
      bg: input.bg,
      fg: input.fg,
      card: input.card,
      primary: input.primary,
      muted: input.muted,
      border: input.border,
    },
  };
}

export const NEW_THEME_SPECS: Record<NewThemeId, NewThemeSpec> = {
  anime: {
    label: "Anime",
    dark: false,
    anime: true,
    palette: {},
    preview: {
      bg: "#fff6fb",
      fg: "#3c234c",
      card: "#fffdfe",
      primary: "#d93c84",
      muted: "#f8e7f7",
      border: "#f4c9e4",
    },
  },
  "anime-night": {
    label: "Anime Night",
    dark: true,
    anime: true,
    palette: {},
    preview: {
      bg: "#1b1133",
      fg: "#fbe7ff",
      card: "#2d1c44",
      primary: "#ff7fbd",
      muted: "#351e4e",
      border: "#4b2c63",
    },
  },
  // https://github.com/catppuccin/catppuccin — Mocha
  "catppuccin-mocha": buildTheme("Catppuccin Mocha", true, {
    bg: "#1e1e2e",
    fg: "#cdd6f4",
    card: "#313244",
    primary: "#cba6f7",
    primaryFg: "#1e1e2e",
    secondary: "#181825",
    muted: "#313244",
    mutedFg: "#a6adc8",
    accent: "#45475a",
    border: "#45475a",
    input: "#585b70",
    ring: "#f5c2e7",
    destructive: "#f38ba8",
    destructiveFg: "#1e1e2e",
  }),
  // https://github.com/catppuccin/catppuccin — Latte
  "catppuccin-latte": buildTheme("Catppuccin Latte", false, {
    bg: "#eff1f5",
    fg: "#4c4f69",
    card: "#ffffff",
    primary: "#8839ef",
    primaryFg: "#ffffff",
    secondary: "#e6e9ef",
    muted: "#ccd0da",
    mutedFg: "#5c5f77",
    accent: "#dce0e8",
    border: "#bcc0cc",
    input: "#acb0be",
    ring: "#ea76cb",
    destructive: "#d20f39",
  }),
  // https://github.com/folke/tokyonight.nvim
  "tokyo-night": buildTheme("Tokyo Night", true, {
    bg: "#1a1b26",
    fg: "#c0caf5",
    card: "#24283b",
    primary: "#7aa2f7",
    primaryFg: "#16161e",
    secondary: "#16161e",
    muted: "#292e42",
    mutedFg: "#9aa5ce",
    accent: "#414868",
    border: "#3b4261",
    input: "#414868",
    ring: "#7dcfff",
    destructive: "#f7768e",
  }),
  // https://github.com/robb0wen/synthwave-vscode
  "synthwave-84": buildTheme("Synthwave '84", true, {
    bg: "#241b2f",
    fg: "#f0eaff",
    card: "#2e2145",
    primary: "#ff7edb",
    primaryFg: "#1a1025",
    secondary: "#1a1025",
    muted: "#392b54",
    mutedFg: "#b9a7d9",
    accent: "#3e2f5c",
    border: "#4b3a70",
    input: "#4b3a70",
    ring: "#36f9f6",
    destructive: "#fe4450",
  }),
  // https://draculatheme.com/contribute
  dracula: buildTheme("Dracula", true, {
    bg: "#282a36",
    fg: "#f8f8f2",
    card: "#343746",
    primary: "#bd93f9",
    primaryFg: "#1e1f29",
    secondary: "#21222c",
    muted: "#44475a",
    mutedFg: "#bfc7d5",
    accent: "#44475a",
    border: "#4d5066",
    input: "#5a5e78",
    ring: "#ff79c6",
    destructive: "#ff5555",
  }),
  // https://www.nordtheme.com/docs/colors-and-palettes
  nord: buildTheme("Nord", true, {
    bg: "#2e3440",
    fg: "#eceff4",
    card: "#3b4252",
    primary: "#88c0d0",
    primaryFg: "#2e3440",
    secondary: "#292e39",
    muted: "#434c5e",
    mutedFg: "#d8dee9",
    accent: "#4c566a",
    border: "#4c566a",
    input: "#4c566a",
    ring: "#88c0d0",
    destructive: "#bf616a",
    destructiveFg: "#2e3440",
  }),
  // https://rosepinetheme.com/palette/ingredients/
  "rose-pine": buildTheme("Rosé Pine", true, {
    bg: "#232136",
    fg: "#e0def4",
    card: "#2a273f",
    primary: "#c4a7e7",
    primaryFg: "#232136",
    secondary: "#1f1d2e",
    muted: "#393552",
    mutedFg: "#908caa",
    accent: "#44415a",
    border: "#44415a",
    input: "#524f67",
    ring: "#c4a7e7",
    destructive: "#eb6f92",
    destructiveFg: "#232136",
  }),
  // https://github.com/morhetz/gruvbox
  "gruvbox-dark": buildTheme("Gruvbox Dark", true, {
    bg: "#282828",
    fg: "#ebdbb2",
    card: "#3c3836",
    primary: "#fabd2f",
    primaryFg: "#282828",
    secondary: "#1d2021",
    muted: "#504945",
    mutedFg: "#bdae93",
    accent: "#504945",
    border: "#665c54",
    input: "#665c54",
    ring: "#fabd2f",
    destructive: "#fb4934",
    destructiveFg: "#282828",
  }),
  // https://github.com/sainnhe/everforest
  "everforest-dark": buildTheme("Everforest Dark", true, {
    bg: "#2d353b",
    fg: "#d3c6aa",
    card: "#343f44",
    primary: "#a7c080",
    primaryFg: "#232a2e",
    secondary: "#272e33",
    muted: "#3d484d",
    mutedFg: "#9da9a0",
    accent: "#475258",
    border: "#475258",
    input: "#4f5b58",
    ring: "#a7c080",
    destructive: "#e67e80",
    destructiveFg: "#232a2e",
  }),
  // https://github.com/rebelot/kanagawa.nvim
  kanagawa: buildTheme("Kanagawa", true, {
    bg: "#1f1f28",
    fg: "#dcd7ba",
    card: "#2a2a37",
    primary: "#7e9cd8",
    primaryFg: "#16161d",
    secondary: "#16161d",
    muted: "#2a2a37",
    mutedFg: "#c8c093",
    accent: "#363646",
    border: "#363646",
    input: "#54546d",
    ring: "#7e9cd8",
    destructive: "#c34043",
    destructiveFg: "#16161d",
  }),
  // https://github.com/atom/one-dark-syntax
  "one-dark": buildTheme("One Dark", true, {
    bg: "#282c34",
    fg: "#abb2bf",
    card: "#2c313a",
    primary: "#61afef",
    primaryFg: "#1b1f27",
    secondary: "#21252b",
    muted: "#3a3f4b",
    mutedFg: "#9da5b4",
    accent: "#3a3f4b",
    border: "#3e4451",
    input: "#3e4451",
    ring: "#61afef",
    destructive: "#e06c75",
    destructiveFg: "#1b1f27",
  }),
  // https://github.com/ayu-theme/ayu-colors
  "ayu-mirage": buildTheme("Ayu Mirage", true, {
    bg: "#1f2430",
    fg: "#cccac2",
    card: "#242936",
    primary: "#ffcc66",
    primaryFg: "#1f2430",
    secondary: "#171b24",
    muted: "#2a2f3d",
    mutedFg: "#a5a9b5",
    accent: "#343a49",
    border: "#343a49",
    input: "#3a4150",
    ring: "#73d0ff",
    destructive: "#f28779",
    destructiveFg: "#1f2430",
  }),
  cyberpunk: buildTheme("Cyberpunk", true, {
    bg: "#0d0221",
    fg: "#e6f1ff",
    card: "#160a2e",
    primary: "#fcee0a",
    primaryFg: "#0d0221",
    secondary: "#070112",
    muted: "#1e1238",
    mutedFg: "#a6b3d0",
    accent: "#251547",
    border: "#3a2170",
    input: "#331d63",
    ring: "#00f0ff",
    destructive: "#ff003c",
    destructiveFg: "#0d0221",
  }),
  matrix: buildTheme("Matrix", true, {
    bg: "#050805",
    fg: "#b8ffbf",
    card: "#0b150c",
    primary: "#00ff41",
    primaryFg: "#001a06",
    secondary: "#020403",
    muted: "#0e2011",
    mutedFg: "#6fbf7b",
    accent: "#123318",
    border: "#1c4a24",
    input: "#14301a",
    ring: "#00ff41",
    destructive: "#ff5f5f",
    destructiveFg: "#001a06",
  }),
  // https://ethanschoonover.com/solarized/
  "solarized-light": buildTheme("Solarized Light", false, {
    bg: "#fdf6e3",
    fg: "#657b83",
    card: "#eee8d5",
    primary: "#268bd2",
    primaryFg: "#fdf6e3",
    secondary: "#f5efdc",
    muted: "#e4ddc7",
    mutedFg: "#586e75",
    accent: "#e4ddc7",
    border: "#d9d1bc",
    input: "#d3cbb7",
    ring: "#268bd2",
    destructive: "#dc322f",
    destructiveFg: "#fdf6e3",
  }),
};

export const THEME_IDS: readonly Theme[] = ["light", "dark", "glass", "snow", ...NEW_THEME_IDS];

export const EXPLICIT_THEMES = new Set<string>(THEME_IDS);

/** Picker grouping for the 22 options; IDs and API values stay unchanged. */
export type ThemeCategoryId = "essential" | "anime" | "neon" | "dark" | "light";

export type ThemeCategory = {
  id: ThemeCategoryId;
  label: string;
};

export const THEME_CATEGORIES: readonly ThemeCategory[] = [
  { id: "essential", label: "Essentials" },
  { id: "anime", label: "Anime" },
  { id: "neon", label: "Neon & retro" },
  { id: "dark", label: "Dark editors" },
  { id: "light", label: "Light" },
];

/** Backdrop + display-type treatments painted by app/theme-art.css. */
export type ThemeArtId =
  | "os-adaptive"
  | "snow-frost"
  | "cream-parchment"
  | "dark-embers"
  | "glass-prism"
  | "anime-sakura"
  | "anime-night-sakura"
  | "catppuccin-clouds"
  | "catppuccin-cafe"
  | "tokyo-night-skyline"
  | "synthwave-sunset"
  | "dracula-castle"
  | "nord-aurora"
  | "rose-pine-roses"
  | "gruvbox-sunset"
  | "everforest-forest"
  | "kanagawa-waves"
  | "one-dark-terminal"
  | "ayu-mirage-dunes"
  | "cyberpunk-hazard"
  | "matrix-rain"
  | "solarized-paper";

export type ThemeMetadata = {
  category: ThemeCategoryId;
  /** Short description used for search and preview tooltips. */
  description: string;
  /** Extra search terms; never displayed. */
  tags: readonly string[];
  /** When set, the document root carries data-theme-art for theme-art.css. */
  art?: ThemeArtId;
};

export const BASE_THEME_METADATA: Record<BaseTheme | "system", ThemeMetadata> = {
  system: {
    category: "essential",
    description: "Follows the device's light or dark appearance.",
    tags: ["os", "auto", "light", "dark", "device"],
    // Resolved preferences inherit snow-frost (light) or dark-embers (dark);
    // this adaptive id is the fallback if the preference itself is stamped.
    art: "os-adaptive",
  },
  snow: {
    category: "essential",
    description: "Pure-white neutral canvas with a blue accent.",
    tags: ["default", "white", "clean", "neutral", "blue", "snow", "winter", "frost"],
    art: "snow-frost",
  },
  light: {
    category: "essential",
    description: "Warm, paper-like light palette with terracotta accents.",
    tags: ["cream", "warm", "paper", "terracotta", "light", "parchment", "botanical"],
    art: "cream-parchment",
  },
  dark: {
    category: "essential",
    description: "Cream's warmth on near-black surfaces.",
    tags: ["night", "warm", "near-black", "embers", "fireplace"],
    art: "dark-embers",
  },
  glass: {
    category: "essential",
    description: "Translucent purple panels over a deep gradient.",
    tags: ["translucent", "frosted", "purple", "gradient", "prism", "crystal"],
    art: "glass-prism",
  },
};

export const NEW_THEME_METADATA: Record<NewThemeId, ThemeMetadata> = {
  anime: {
    category: "anime",
    description: "Pastel sakura light skin with an illustrated sky and mascot.",
    tags: ["sakura", "pastel", "pink", "mascot", "sky", "illustrated", "petals"],
    art: "anime-sakura",
  },
  "anime-night": {
    category: "anime",
    description: "Neon sakura night skin with the same illustrated sky.",
    tags: ["sakura", "neon", "night", "pink", "mascot", "illustrated", "petals"],
    art: "anime-night-sakura",
  },
  "catppuccin-mocha": {
    category: "dark",
    description: "Soft pastel purple dark palette from Catppuccin Mocha.",
    tags: ["pastel", "purple", "mocha", "editor", "cats", "clouds", "cloudy night"],
    art: "catppuccin-clouds",
  },
  "catppuccin-latte": {
    category: "light",
    description: "Soft pastel light palette from Catppuccin Latte.",
    tags: ["pastel", "purple", "latte", "editor", "light", "cafe", "coffee", "clouds"],
    art: "catppuccin-cafe",
  },
  "tokyo-night": {
    category: "dark",
    description: "Deep indigo night with a neon skyline glow.",
    tags: ["indigo", "blue", "city", "night", "skyline", "rain", "neon"],
    art: "tokyo-night-skyline",
  },
  "synthwave-84": {
    category: "neon",
    description: "Retro sunset gradient, neon grid and pink-cyan glow.",
    tags: ["retro", "neon", "80s", "pink", "cyan", "grid", "sunset", "synth"],
    art: "synthwave-sunset",
  },
  dracula: {
    category: "dark",
    description: "Purple and green dark editor palette.",
    tags: ["purple", "green", "editor", "castle", "bats", "moon", "gothic"],
    art: "dracula-castle",
  },
  nord: {
    category: "dark",
    description: "Cool arctic blue-grey palette.",
    tags: ["arctic", "blue", "calm", "editor", "aurora", "fjord", "snow", "northern lights"],
    art: "nord-aurora",
  },
  "rose-pine": {
    category: "dark",
    description: "Muted rose and lavender dark palette.",
    tags: ["rose", "lavender", "muted", "editor", "roses", "petals", "garden"],
    art: "rose-pine-roses",
  },
  "gruvbox-dark": {
    category: "dark",
    description: "Warm retro dark palette with amber accents.",
    tags: ["warm", "retro", "amber", "editor", "desert", "sunset", "cactus", "mesa"],
    art: "gruvbox-sunset",
  },
  "everforest-dark": {
    category: "dark",
    description: "Muted forest green dark palette.",
    tags: ["forest", "green", "earthy", "editor", "pines", "mist", "fireflies", "deer"],
    art: "everforest-forest",
  },
  kanagawa: {
    category: "dark",
    description: "Ukiyo-e-inspired indigo with ink waves and a muted red sun.",
    tags: ["japan", "ukiyo-e", "ink", "wave", "serif", "indigo", "sun"],
    art: "kanagawa-waves",
  },
  "one-dark": {
    category: "dark",
    description: "Blue-grey dark editor palette.",
    tags: ["editor", "blue", "grey", "terminal", "city", "skyline", "code"],
    art: "one-dark-terminal",
  },
  "ayu-mirage": {
    category: "dark",
    description: "Warm amber and blue dark palette.",
    tags: ["amber", "blue", "editor", "dunes", "desert", "moon", "caravan"],
    art: "ayu-mirage-dunes",
  },
  cyberpunk: {
    category: "neon",
    description: "High-contrast yellow and cyan with hazard stripes and scanlines.",
    tags: ["neon", "yellow", "cyan", "hazard", "scanline", "high-contrast", "retro"],
    art: "cyberpunk-hazard",
  },
  matrix: {
    category: "neon",
    description: "Green terminal-on-black with code-rain backdrop and monospace type.",
    tags: ["green", "terminal", "mono", "hacker", "rain", "black"],
    art: "matrix-rain",
  },
  "solarized-light": {
    category: "light",
    description: "Warm paper light palette from Solarized.",
    tags: ["paper", "warm", "editor", "light", "sun", "sunlight", "solar"],
    art: "solarized-paper",
  },
};

export function getThemeMetadata(preference: ThemePreference): ThemeMetadata {
  if (
    preference === "system" ||
    preference === "light" ||
    preference === "dark" ||
    preference === "glass" ||
    preference === "snow"
  ) {
    return BASE_THEME_METADATA[preference];
  }
  return NEW_THEME_METADATA[preference];
}

const DARK_THEME_IDS = new Set<Theme>([
  "dark",
  "glass",
  ...NEW_THEME_IDS.filter((id) => NEW_THEME_SPECS[id].dark),
]);

export function isExplicitTheme(value: unknown): value is Theme {
  return typeof value === "string" && EXPLICIT_THEMES.has(value);
}

export function isThemePreference(value: unknown): value is ThemePreference {
  return value === "system" || isExplicitTheme(value);
}

export function isDarkTheme(theme: Theme): boolean {
  return DARK_THEME_IDS.has(theme);
}

export const NEW_THEME_PALETTE_KEYS = Array.from(
  new Set(
    Object.values(NEW_THEME_SPECS).flatMap((spec) => Object.keys(spec.palette)),
  ),
);
