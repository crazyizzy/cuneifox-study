import fs from "node:fs";
import path from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import {
  adoptServerTheme,
  applyThemeToDocument,
  getThemeRevision,
  setTheme,
  THEME_STORAGE_KEY,
} from "@/lib/theme";
import {
  NEW_THEME_PALETTE_KEYS,
  NEW_THEME_IDS,
  NEW_THEME_SPECS,
  THEME_CATEGORIES,
  THEME_IDS,
  getThemeMetadata,
  type ThemeArtId,
  type ThemePreference,
} from "@/lib/themes";

afterEach(() => {
  localStorage.clear();
  const root = document.documentElement;
  root.className = "";
  root.removeAttribute("data-ui-theme");
  root.removeAttribute("data-theme-art");
  for (const key of NEW_THEME_PALETTE_KEYS) root.style.removeProperty(key);
});

describe("theme registry", () => {
  it("gives every selectable option a distinct art treatment and stamps it", () => {
    const options: ThemePreference[] = ["system", ...THEME_IDS];
    expect(options).toHaveLength(22);
    const categoryIds = THEME_CATEGORIES.map((category) => category.id);
    const artIds: string[] = [];
    for (const option of options) {
      const metadata = getThemeMetadata(option);
      expect(categoryIds).toContain(metadata.category);
      expect(metadata.description.length).toBeGreaterThan(0);
      expect(metadata.tags.length).toBeGreaterThan(0);
      expect(metadata.art, `${option} has no art treatment`).toBeTruthy();
      artIds.push(metadata.art as string);
    }
    // Every option paints a distinct scene; System inherits snow/dark.
    expect(new Set(artIds).size).toBe(options.length);
    expect(getThemeMetadata("system").art).toBe("os-adaptive");
    expect(getThemeMetadata("snow").art).toBe("snow-frost");
    expect(getThemeMetadata("dark").art).toBe("dark-embers");

    for (const id of NEW_THEME_IDS) {
      expect(NEW_THEME_SPECS[id].label.length).toBeGreaterThan(0);
    }
    const root = document.documentElement;
    for (const id of THEME_IDS) {
      applyThemeToDocument(id);
      expect(root.getAttribute("data-theme-art")).toBe(getThemeMetadata(id).art);
    }
    // Anime keeps its dedicated skin stylesheet.
    expect(NEW_THEME_SPECS.anime.anime).toBe(true);
  });

  it("paints every art id with local CSS and original SVG assets", () => {
    const css = fs.readFileSync(
      path.resolve(process.cwd(), "app/theme-art.css"),
      "utf8",
    );
    const options: ThemePreference[] = ["system", ...THEME_IDS];
    const artIds = new Set(
      options.map((option) => getThemeMetadata(option).art as ThemeArtId),
    );
    for (const artId of artIds) {
      expect(css, `${artId} has no theme-art.css rule`).toContain(
        `data-theme-art="${artId}"`,
      );
    }

    const assetUrls = [
      ...css.matchAll(/url\(["']?(\/theme-art\/[^"')]+)["']?\)/g),
    ].map((match) => match[1]);
    expect(assetUrls.length).toBeGreaterThan(0);
    for (const url of assetUrls) {
      const file = path.join(process.cwd(), "public", url.replace(/^\//, ""));
      expect(fs.existsSync(file), `${url} should exist`).toBe(true);
      expect(fs.readFileSync(file, "utf8")).toMatch(/^<svg[\s>]/);
    }
    expect(css).not.toMatch(/url\(\s*["']?(?:https?:)?\/\//);
    expect(css).toMatch(/prefers-reduced-motion:\s*no-preference/);
  });
});

describe("server theme adoption", () => {
  it("replaces a stale cache with the saved server theme but yields to a newer local pick", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "glass");

    const revision = getThemeRevision();
    expect(adoptServerTheme("anime", revision)).toBe("anime");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("anime");
    expect(document.documentElement.classList.contains("anime")).toBe(true);

    const artRevision = getThemeRevision();
    expect(adoptServerTheme("synthwave-84", artRevision)).toBe("synthwave-84");
    expect(document.documentElement.getAttribute("data-theme-art")).toBe(
      "synthwave-sunset",
    );

    const staleRevision = getThemeRevision();
    setTheme("matrix");
    expect(adoptServerTheme("anime", staleRevision)).toBeNull();
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("matrix");
    expect(document.documentElement.classList.contains("anime")).toBe(false);
    expect(document.documentElement.getAttribute("data-theme-art")).toBe(
      "matrix-rain",
    );
  });
});
