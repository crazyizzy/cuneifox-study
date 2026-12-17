import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import DataStudio from "@/components/data-studio/DataStudio";

// The real canvas needs a 2D context that jsdom does not provide. The smoke
// tests here cover Data Studio's state flow; chart generation itself is
// covered by the pure chart-model tests in data-studio.spec.ts.
vi.mock("@/components/data-studio/ChartCanvas", () => ({
  default: () => <div data-testid="chart-canvas" />,
}));

describe("Data Studio page flow", () => {
  it("loads a sample, updates statistics on edit, and switches chart type", () => {
    render(<DataStudio />);

    expect(
      screen.getByRole("heading", { name: "Data Studio" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Summary statistics")).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Study sessions/ }),
    );

    expect(screen.getByText("8 rows × 4 columns")).toBeInTheDocument();
    expect(screen.getByText("Summary statistics")).toBeInTheDocument();
    expect(screen.getByTestId("chart-canvas")).toBeInTheDocument();
    expect(screen.getByText("45")).toBeInTheDocument();

    const minutesCell = screen.getByLabelText("Minutes, row 1");
    expect(minutesCell).toHaveValue("45");
    fireEvent.change(minutesCell, { target: { value: "100" } });
    expect(minutesCell).toHaveValue("100");
    // Mean moves from 45 to 51.875 once the first session is 100 minutes.
    expect(screen.getByText("51.875")).toBeInTheDocument();

    const scatter = screen.getByRole("button", { name: "Scatter" });
    fireEvent.click(scatter);
    expect(scatter).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("chart-canvas")).toBeInTheDocument();
  });

  it("clears back to the empty input state", () => {
    render(<DataStudio />);
    fireEvent.click(screen.getByRole("button", { name: /Monthly budget/ }));
    expect(screen.getByText("12 rows × 3 columns")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Clear$/ }));
    expect(screen.queryByText("Summary statistics")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Load data/ })).toBeInTheDocument();
  });
});
