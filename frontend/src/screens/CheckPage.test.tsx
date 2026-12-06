import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it } from "vitest";
import { MemoryRouter, Outlet, Route, Routes } from "react-router-dom";
import { demoUsers } from "../mocks/fixtures";
import CheckPage from "./CheckPage";

function renderCheckPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/check"]}>
        <Routes>
          <Route
            element={<Outlet context={{ dark: false, setDark: () => undefined }} />}
            path="/"
          >
            <Route
              element={<CheckPage user={demoUsers.guest} />}
              path="check"
            />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("Report check", () => {
  it("expands profile-specific instructions for each format area", async () => {
    renderCheckPage();

    const marginsButton = await screen.findByTestId(
      "format-guide-page-layout-button",
    );
    expect(marginsButton.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(marginsButton);

    expect(marginsButton.getAttribute("aria-expanded")).toBe("true");
    expect(
      screen.getByText(/Page size and margins set the usable area/),
    ).toBeTruthy();
    expect(
      screen.getByText(/enter top 2.5 cm, right 2.5 cm, bottom 2.5 cm, and left 3.5 cm/),
    ).toBeTruthy();
  });

  it("uploads a DOCX, shows all rule statuses, and displays safe-fix details", async () => {
    renderCheckPage();

    expect(await screen.findByTestId("guest-banner")).toBeTruthy();
    await screen.findByRole("combobox", { name: "Report profile" });
    fireEvent.change(screen.getByTestId("check-upload-input"), {
      target: {
        files: [
          new File(["sample report"], "capstone-report.docx", {
            type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          }),
        ],
      },
    });
    fireEvent.click(screen.getByTestId("run-check-button"));

    await screen.findByTestId("rule-row-R01");
    await waitFor(() => {
      expect(screen.getAllByTestId(/rule-row-R\d{2}/)).toHaveLength(10);
    });
    expect(screen.getByTestId("rule-row-R01").getAttribute("data-status")).toBe("fail");
    expect(
      screen.getByTestId("rule-row-R05").getAttribute("data-status"),
    ).toBe("cannot_check");
    expect(screen.getByTestId("rule-row-R03").getAttribute("data-status")).toBe("pass");

    fireEvent.click(await screen.findByTestId("fix-button"));
    expect(await screen.findByTestId("before-after-list")).toBeTruthy();
    expect(screen.getByText("Your text was not changed.")).toBeTruthy();
    expect(screen.getByTestId("revision-compare")).toBeTruthy();
    expect(screen.getByTestId("download-fixed-button").hasAttribute("disabled")).toBe(
      true,
    );
    expect(screen.getByTestId("download-original-button")).toBeTruthy();
  });
});
