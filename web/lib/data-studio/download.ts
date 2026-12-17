/** Browser-only download helpers for Data Studio exports. Nothing here talks to
 *  the network; the files are produced from data already in memory. */

function clickDownload(filename: string, href: string): void {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filename;
  anchor.rel = "noopener";
  anchor.style.display = "none";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
}

export function downloadBlob(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob);
  try {
    clickDownload(filename, url);
  } finally {
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

export function downloadCsv(filename: string, csv: string): void {
  // The BOM makes Excel read the file as UTF-8; browsers ignore it.
  downloadBlob(
    filename,
    new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }),
  );
}

/** Compose the chart canvas over the theme surface color and save it as PNG.
 *  Chart.js renders on a transparent canvas, so without this the exported
 *  image would have a see-through background on light and dark themes alike. */
export function downloadChartPng(
  canvas: HTMLCanvasElement,
  filename: string,
  background: string,
): void {
  if (!canvas.width || !canvas.height) return;
  const output = document.createElement("canvas");
  output.width = canvas.width;
  output.height = canvas.height;
  const context = output.getContext("2d");
  if (!context) return;
  context.fillStyle = background;
  context.fillRect(0, 0, output.width, output.height);
  context.drawImage(canvas, 0, 0);
  clickDownload(filename, output.toDataURL("image/png"));
}

/** Turn a chart title into a conservative file-name stem. */
export function fileStem(value: string): string {
  const stem = value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return stem || "data-studio-chart";
}
