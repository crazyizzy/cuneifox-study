import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import test from "node:test";

const WEB = process.cwd();

function read(file: string): string {
  return readFileSync(path.join(WEB, file), "utf8");
}

test("sidebar version badge links to About with the local app version", () => {
  const badge = read("components/sidebar/VersionBadge.tsx");
  assert.match(badge, /NEXT_PUBLIC_APP_VERSION/);
  assert.match(badge, /href="\/settings\/about"/);
  assert.doesNotMatch(
    badge,
    /app-update|fetchAppUpdate|check_enabled|bg-amber-500|bg-red-500/,
  );
});

test("About page shows the local build version without upstream links or update UI", () => {
  const about = read("features/settings/sections/AboutSettingsSection.tsx");
  assert.match(about, /NEXT_PUBLIC_APP_VERSION/);
  assert.doesNotMatch(
    about,
    /github\.com|docs\.cuneifox|app-update|requestAppUpdate|checkAppUpdate/,
  );
  const extensions = read("lib/settings-extensions.ts");
  assert.doesNotMatch(extensions, /update-checks|\/api\/system\/update/);
});
