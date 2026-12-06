import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import FindPage from "./FindPage";
import ResourceDetailPage from "./ResourceDetailPage";
import { programmes, resources, subjects } from "../mocks/fixtures";

vi.mock("./PdfViewer", () => ({
  default: () => <div data-testid="pdf-viewer">PDF preview</div>,
}));

function renderWithApp(ui: ReactNode, initialPath = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route element={ui} path="/" />
          <Route element={<ResourceDetailPage />} path="/resources/:resourceId" />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function chooseOption(testId: string, label: string) {
  fireEvent.click(screen.getByTestId(testId));
  fireEvent.click(screen.getByRole("option", { name: label }));
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("Find and resource details", () => {
  it("combines text, subject, year, session, and type filters", async () => {
    renderWithApp(<FindPage />);

    await screen.findByText("CSE501 2023 question paper");
    fireEvent.change(screen.getByTestId("find-search-input"), {
      target: { value: "DBMS 2023" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search catalogue" }));
    chooseOption("subject-select", `${subjects[0].code} — ${subjects[0].name}`);
    chooseOption("filter-year", "2023");
    chooseOption("filter-exam-session", "December");
    chooseOption("filter-type", "Question papers");

    expect(await screen.findByText("CSE501 2023 question paper")).toBeTruthy();
    expect(screen.getAllByTestId("find-result-row")).toHaveLength(1);
  });

  it("remembers a valid programme and semester choice", async () => {
    window.localStorage.setItem("anvay.find.branch", programmes[1].id);
    window.localStorage.setItem("anvay.find.semester", "5");
    renderWithApp(<FindPage />);

    await waitFor(() => {
      expect(screen.getByTestId("branch-select").textContent).toContain(
        `${programmes[1].code} — ${programmes[1].name}`,
      );
    });
    expect(screen.getByTestId("semester-select").textContent).toContain("Semester 5");
    await screen.findByText("IT501 2024 question paper");
  });

  it("uses a custom dropdown menu with keyboard navigation", async () => {
    renderWithApp(<FindPage />);
    await screen.findByText("CSE501 2023 question paper");

    const yearFilter = screen.getByTestId("filter-year");
    fireEvent.keyDown(yearFilter, { key: "ArrowDown" });
    expect(screen.getByRole("listbox", { name: "Year options" })).toBeTruthy();
    fireEvent.keyDown(yearFilter, { key: "ArrowDown" });
    fireEvent.keyDown(yearFilter, { key: "Enter" });

    expect(yearFilter.textContent).toContain("2021");
    expect(screen.queryByRole("listbox", { name: "Year options" })).toBeNull();
  });

  it("shows a clear empty state when combined filters have no matches", async () => {
    renderWithApp(<FindPage />);
    await screen.findByText("CSE501 2023 question paper");

    chooseOption("filter-year", "2024");
    chooseOption("filter-exam-session", "May");

    expect(
      await screen.findByText("No papers match. Clear filters or browse by subject."),
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: "Browse by subject" })).toBeTruthy();
  });

  it("shows paper metadata, the PDF preview, and publication time in IST", async () => {
    const resource = resources[0];
    renderWithApp(<FindPage />, `/resources/${resource.id}`);
    expect(await screen.findByRole("heading", { name: resource.title })).toBeTruthy();
    expect(screen.getByText("1 Jun 2024, 2:30 PM IST")).toBeTruthy();
    expect(await screen.findByTestId("pdf-viewer")).toBeTruthy();
    expect(screen.getByTestId("download-button")).toBeTruthy();
    expect(screen.getByTestId("flag-button")).toBeTruthy();
  });
});
