import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { AppShell } from "./AppShell";
import { RoadmapBadge } from "./RoadmapBadge";
import { demoUsers, resources, subjects } from "../mocks/fixtures";
import { mockRequest, setMockRole, setMockTier3 } from "../mocks/mockApi";
import type { FeatureFlags, Resource } from "../api/types";

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  setMockRole("guest");
  setMockTier3(false);
});

describe("frontend foundation", () => {
  it("labels unavailable Tier 3 features as roadmap items", () => {
    render(<RoadmapBadge />);

    expect(screen.getByTestId("roadmap-badge").textContent).toBe(
      "Roadmap — not available in this demo",
    );
  });

  it("keeps guide and department navigation out of student accounts", () => {
    render(
      <MemoryRouter>
        <AppShell user={demoUsers.student} />
      </MemoryRouter>,
    );

    expect(screen.queryByRole("link", { name: "Guide workspace" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Report profiles" })).toBeNull();
    expect(screen.queryAllByRole("link", { name: "Find" })).toHaveLength(1);
  });

  it("shows role-specific navigation to guides and admins", () => {
    const { rerender } = render(
      <MemoryRouter>
        <AppShell user={demoUsers.guide} />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    expect(screen.getByRole("link", { name: "Guide workspace" })).toBeDefined();

    rerender(
      <MemoryRouter>
        <AppShell user={demoUsers.admin} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Report profiles" })).toBeDefined();
    expect(screen.getAllByRole("link", { name: /Moderation/ })).toHaveLength(1);
  });

  it("opens the floating navigation's additional links and closes on Escape", () => {
    render(
      <MemoryRouter>
        <AppShell user={demoUsers.student} />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "More" }));
    expect(screen.getByRole("link", { name: "Insights" })).toBeDefined();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("link", { name: "Insights" })).toBeNull();
  });

  it("provides a 30-paper mock catalogue with semester-five subjects", () => {
    expect(resources).toHaveLength(30);
    expect(subjects).toHaveLength(10);
    expect(subjects.every((subject) => subject.semester_no === 5)).toBe(true);
  });

  it("switches Tier 3 mock features without an API server", async () => {
    setMockTier3(false);
    const disabled = await mockRequest<FeatureFlags>("/api/features");
    expect(disabled).toEqual({
      f4_insights: false,
      f5_drafting: false,
      f7_contribute: false,
    });

    setMockTier3(true);
    const enabled = await mockRequest<FeatureFlags>("/api/features");
    expect(enabled).toEqual({
      f4_insights: true,
      f5_drafting: true,
      f7_contribute: true,
    });
  });

  it("finds mock papers for the DBMS 2023 demo search", async () => {
    const found = await mockRequest<Resource[]>("/api/resources?q=DBMS%202023");
    expect(found.length).toBeGreaterThan(0);
    expect(found.every((resource) => resource.academic_year === 2023)).toBe(true);
  });
});
