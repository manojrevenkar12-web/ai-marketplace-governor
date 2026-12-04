import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import fixture from "../test/report.fixture.json";

afterEach(() => vi.restoreAllMocks());

function serve(body: unknown, ok = true) {
  vi.spyOn(globalThis, "fetch").mockResolvedValue({ ok, status: ok ? 200 : 404, json: async () => body } as Response);
}

describe("console", () => {
  it("loads, then shows the exposure matrix", async () => {
    serve(fixture);
    render(<App />);
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(await screen.findByText(/Exposure-days by issue/)).toBeInTheDocument();
    expect(screen.getByText("Calls an MCP tool it never declared")).toBeInTheDocument();
  });

  it("explains a missing report and retries", async () => {
    serve({}, false);
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("gov report");
    serve(fixture);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/Exposure-days by issue/)).toBeInTheDocument();
  });

  it("switches tabs and shows an empty contract", async () => {
    serve({ ...fixture, contract: { dev: [], heldout: [] } });
    render(<App />);
    await screen.findByText(/Exposure-days by issue/);
    await userEvent.click(screen.getByRole("tab", { name: "Answer quality" }));
    expect(await screen.findByText(/Reversed meanings/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Contract" }));
    expect(await screen.findByText("No contract checks yet.")).toBeInTheDocument();
  });
});
