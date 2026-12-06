import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { demoUsers } from "../mocks/fixtures";
import DashboardPage from "./DashboardPage";

beforeAll(() => {
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) {
      this.setAttribute("open", "");
    },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) {
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    },
  });
});

afterEach(cleanup);
beforeEach(() => window.localStorage.removeItem("anvay-theme"));

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={["/dashboard"]}>
      <Routes>
        <Route element={<AppShell user={demoUsers.guest} />}>
          <Route element={<DashboardPage />} path="/dashboard" />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe("ANVAY student dashboard", () => {
  it("shows demo activity and updates the chart when the project scope changes", () => {
    renderDashboard();

    expect(screen.getByText("124 checks so far this year · demo data")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Final-year" }));
    expect(screen.getByText("75 checks so far this year · demo data")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "2025" }));
    expect(screen.getByText("55 checks so far this year · demo data")).toBeTruthy();
  });

  it("shows revision rules and advances a demo revision through its next step", () => {
    renderDashboard();
    fireEvent.click(screen.getByRole("button", { name: "More options" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Revisions" }));
    fireEvent.click(
      screen.getByRole("button", {
        name: "Revision F-4, Final-year project, Uploaded",
      }),
    );

    expect(screen.getByRole("dialog", { name: "Revision F-4" })).toBeTruthy();
    const dialog = screen.getByRole("dialog", { name: "Revision F-4" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Run check" }));

    expect(screen.getByText("Revision F-4 moved to Checked · demo only")).toBeTruthy();
    expect(within(dialog).getAllByText("Checked").length).toBeGreaterThan(0);
  });

  it("opens working app shortcuts from More options and applies the shared dark theme", () => {
    renderDashboard();
    fireEvent.click(screen.getByRole("button", { name: "More options" }));

    const menu = screen.getByRole("menu", { name: "More options" });
    expect(within(menu).getByRole("menuitem", { name: "Find papers" }).getAttribute("href")).toBe("/");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu", { name: "More options" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "More options" }));
    fireEvent.click(
      within(screen.getByRole("menu", { name: "More options" })).getByRole(
        "menuitem",
        { name: "Dashboard settings" },
      ),
    );
    fireEvent.click(screen.getByRole("button", { name: "Dark theme" }));
    expect(document.querySelector(".app-theme-dark")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "More options" }));
    expect(screen.getByRole("menu", { name: "More options" })).toBeTruthy();
  });
});
