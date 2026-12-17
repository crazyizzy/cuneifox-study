"use client";

import dynamic from "next/dynamic";
import { Loader2 } from "lucide-react";

// Chart.js touches canvas and browser APIs. The whole studio is loaded on the
// client so the server never renders a chart canvas; the route itself stays a
// thin shell that is safe to prerender.
const DataStudio = dynamic(
  () => import("@/components/data-studio/DataStudio"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full items-center justify-center bg-[var(--background)]">
        <Loader2
          className="h-5 w-5 animate-spin text-[var(--muted-foreground)]"
          aria-label="Loading Data Studio"
        />
      </div>
    ),
  },
);

export default function DataStudioPage() {
  return <DataStudio />;
}
