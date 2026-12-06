import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it } from "vitest";
import { MemoryRouter, Outlet, Route, Routes } from "react-router-dom";
import { api } from "../api/client";
import { demoProject } from "../mocks/fixtures";
import ProjectDetailPage from "./ProjectDetailPage";
import ProjectsPage from "./ProjectsPage";

let createdProjectTitle = "";

function TestShell() {
  return <Outlet context={{ dark: false, setDark: () => undefined }} />;
}

function renderProjects() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/projects"]}>
        <Routes>
          <Route element={<TestShell />} path="/">
            <Route element={<ProjectsPage />} path="projects" />
            <Route element={<ProjectDetailPage />} path="projects/:projectId" />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(async () => {
  cleanup();
  if (createdProjectTitle) {
    const project = (await api.listProjects()).find(
      (item) => item.title === createdProjectTitle,
    );
    if (project && project.id !== demoProject.id) {
      await api.deleteProject(project.id);
    }
    createdProjectTitle = "";
  }
  window.localStorage.clear();
});

describe("Projects", () => {
  it("opens a project with its revisions, checklist, and sharing controls", async () => {
    renderProjects();
    fireEvent.click(
      await screen.findByRole("link", { name: "Open Campus navigation project" }),
    );

    expect(
      await screen.findByRole("heading", { name: "Campus navigation project" }),
    ).toBeTruthy();
    expect(await screen.findByTestId("revision-1")).toBeTruthy();
    expect(await screen.findByTestId("revision-2")).toBeTruthy();
    expect(
      await screen.findByText("Explain how the evaluation sample was selected."),
    ).toBeTruthy();
    expect(screen.getByTestId("share-input")).toBeTruthy();
    expect(screen.getByTestId("parse-comments-button")).toBeTruthy();
    expect(screen.getByText(/Report files are deleted 30 days after last activity/)).toBeTruthy();
  });

  it("creates a project with the selected report profile", async () => {
    createdProjectTitle = `Projects page test ${Date.now()}`;
    renderProjects();

    fireEvent.click(await screen.findByTestId("new-project-button"));
    fireEvent.change(await screen.findByTestId("create-project-title"), {
      target: { value: createdProjectTitle },
    });
    await waitFor(() => {
      expect(
        (screen.getByTestId("create-project-button") as HTMLButtonElement).disabled,
      ).toBe(false);
    });
    fireEvent.click(screen.getByTestId("create-project-button"));

    expect(
      await screen.findByRole("heading", { name: createdProjectTitle }),
    ).toBeTruthy();
    expect(await screen.findByText("No report uploaded yet.")).toBeTruthy();
  });
});
