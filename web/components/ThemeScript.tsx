import {
  DEFAULT_UI_LAYOUT,
  UI_LAYOUT_ATTRIBUTE,
  UI_LAYOUT_STORAGE_KEY,
} from "@/lib/ui-layout";
import {
  NEW_THEME_PALETTE_KEYS,
  NEW_THEME_SPECS,
  THEME_IDS,
  getThemeMetadata,
} from "@/lib/themes";

/**
 * ThemeScript - Initializes theme from localStorage before React hydration
 * This prevents the flash of wrong theme on page load.
 *
 * Must be a Server Component: in Next.js / React 19, <script> tags rendered
 * by Client Components are inert on the client. Rendering it from the server
 * inlines the snippet into the SSR HTML so the browser executes it before
 * hydration.
 */
export default function ThemeScript() {
  const addedThemeSpecs = JSON.stringify(
    Object.fromEntries(
      Object.entries(NEW_THEME_SPECS).map(([id, spec]) => [
        id,
        { dark: spec.dark, anime: spec.anime ?? false, palette: spec.palette },
      ]),
    ),
  );
  const themeArt = JSON.stringify(
    Object.fromEntries(
      THEME_IDS.map((id) => [id, getThemeMetadata(id).art ?? null]),
    ),
  );
  const themeScript = `
    (function() {
      try {
        const stored = localStorage.getItem('cuneifox-theme');
        const root = document.documentElement;
        const specs = ${addedThemeSpecs};
        const art = ${themeArt};
        const paletteKeys = ${JSON.stringify(NEW_THEME_PALETTE_KEYS)};
        const explicit = ${JSON.stringify(THEME_IDS)};

        root.classList.remove('dark', 'theme-glass', 'theme-snow', 'anime');
        root.removeAttribute('data-theme-art');
        paletteKeys.forEach((key) => root.style.removeProperty(key));

        let preference = stored;
        if (preference !== 'system' && explicit.indexOf(preference) === -1) {
          preference = 'system';
        }
        let theme = preference;
        if (theme === 'system') {
          const prefersDark = typeof window.matchMedia === 'function' &&
            window.matchMedia('(prefers-color-scheme: dark)').matches;
          theme = prefersDark ? 'dark' : 'snow';
        }
        root.setAttribute('data-ui-theme', theme);
        const artName = art[theme];
        if (artName) root.setAttribute('data-theme-art', artName);

        if (theme === 'dark') {
          root.classList.add('dark');
        } else if (theme === 'glass') {
          root.classList.add('dark', 'theme-glass');
        } else if (theme === 'snow') {
          root.classList.add('theme-snow');
        } else {
          const spec = specs[theme];
          if (spec) {
            if (spec.anime) root.classList.add('anime');
            if (spec.dark) root.classList.add('dark');
            Object.keys(spec.palette || {}).forEach((key) => {
              root.style.setProperty(key, spec.palette[key]);
            });
          }
        }
      } catch (e) {
        /* localStorage may be disabled */
      }
      // UI layout tokens (see lib/ui-layout.ts) must also paint before React.
      try {
        const layout = localStorage.getItem('${UI_LAYOUT_STORAGE_KEY}');
        document.documentElement.setAttribute(
          '${UI_LAYOUT_ATTRIBUTE}',
          layout === 'classic' || layout === 'modern' ? layout : '${DEFAULT_UI_LAYOUT}',
        );
      } catch (e) {
        document.documentElement.setAttribute('${UI_LAYOUT_ATTRIBUTE}', '${DEFAULT_UI_LAYOUT}');
      }
      // Paint the Windows desktop frame before hydration and keep its marker
      // on the document root across navigations.
      if (/\\bOpenCuneifox\\/\\S+\\s+\\(Windows(?:;|\\))/i.test(navigator.userAgent)) {
        document.documentElement.dataset.desktopFrame = 'windows';
      }
    })();
  `;

  return (
    <script
      dangerouslySetInnerHTML={{ __html: themeScript }}
      suppressHydrationWarning
    />
  );
}
