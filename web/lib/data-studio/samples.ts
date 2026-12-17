import type { DataSample } from "./types";

/**
 * Built-in samples. Each one is ordinary text parsed by the same local parser
 * as pasted input — no fixtures are injected behind the user's back.
 * "Study sessions" includes a quoted comma so the CSV quote handling is
 * visible in a first run; "Weekly steps" is tab separated to exercise the
 * delimiter detector.
 */
export const SAMPLE_DATASETS: DataSample[] = [
  {
    id: "study-sessions",
    label: "Study sessions",
    description: "Dates, subjects, minutes, and focus scores — good for a line chart.",
    text: [
      "Date,Subject,Minutes,Focus",
      "2026-01-05,Mathematics,45,8",
      "2026-01-06,Physics,60,7",
      "2026-01-06,Mathematics,30,9",
      "2026-01-07,\"English literature, essay\",50,6",
      "2026-01-08,Physics,75,8",
      "2026-01-08,Chemistry,40,7",
      "2026-01-09,Mathematics,35,9",
      "2026-01-09,\"History, review\",25,5",
    ].join("\n"),
  },
  {
    id: "monthly-budget",
    label: "Monthly budget",
    description: "Four months of spending by category — try grouping by category.",
    text: [
      "Month,Category,Amount",
      "Jan,Housing,950",
      "Jan,Food,320",
      "Jan,Transport,85",
      "Feb,Housing,950",
      "Feb,Food,288",
      "Feb,Transport,92",
      "Mar,Housing,950",
      "Mar,Food,341",
      "Mar,Transport,78",
      "Apr,Housing,975",
      "Apr,Food,305",
      "Apr,Transport,88",
    ].join("\n"),
  },
  {
    id: "class-scores",
    label: "Class scores",
    description: "Students across three subjects — good for grouped bars or scatter.",
    text: [
      "Student,Group,Math,Science,Reading",
      "Aisha,Blue,88,91,84",
      "Ben,Blue,72,68,75",
      "Chloe,Gold,94,89,96",
      "Diego,Gold,65,79,70",
      "Emma,Blue,81,85,88",
      "Farah,Gold,90,93,92",
    ].join("\n"),
  },
  {
    id: "weekly-steps",
    label: "Weekly steps",
    description: "A tab-separated table of daily steps, distance, and sleep.",
    text: [
      "Day\tSteps\tDistance (km)\tSleep (hours)",
      "Mon\t8420\t6.4\t7.2",
      "Tue\t9310\t7.1\t6.8",
      "Wed\t5120\t3.9\t6.1",
      "Thu\t10240\t7.8\t7.5",
      "Fri\t7630\t5.8\t6.9",
      "Sat\t12480\t9.5\t8.1",
      "Sun\t4280\t3.2\t8.4",
    ].join("\n"),
  },
];
