import { useEffect, useState, type ReactNode } from "react";
import { useQuery, type QueryClient } from "@tanstack/react-query";
import {
  Navigate,
  Route,
  Routes,
} from "react-router-dom";
import { api, USE_MOCK } from "./api/client";
import { ApiError } from "./api/errors";
import type { FeatureFlags, Me, Role } from "./api/types";
import { AppShell } from "./components/AppShell";
import { ErrorToast } from "./components/ErrorToast";
import { demoUsers } from "./mocks/fixtures";
import { setMockRole, setMockTier3 } from "./mocks/mockApi";
import DashboardPage from "./pages/DashboardPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectsPage from "./pages/ProjectsPage";
import CheckPage from "./screens/CheckPage";
import FindPage from "./screens/FindPage";
import ResourceDetailPage from "./screens/ResourceDetailPage";

interface AppProps {
  queryClient: QueryClient;
}

function PageHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <header className="max-w-3xl">
      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-accent">
        {eyebrow}
      </p>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
        {title}
      </h1>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
        {description}
      </p>
    </header>
  );
}

function BuildStepPage({
  eyebrow,
  title,
  description,
  step,
}: {
  eyebrow: string;
  title: string;
  description: string;
  step: string;
}) {
  return (
    <section className="space-y-8">
      <PageHeading eyebrow={eyebrow} title={title} description={description} />
      <div className="max-w-2xl border-l-2 border-accent pl-4">
        <p className="text-sm font-semibold text-ink">{step}</p>
        <p className="mt-1 text-sm leading-6 text-slate-600">
          This screen is being added in a later build step. No sample action is
          presented as if it were working.
        </p>
      </div>
    </section>
  );
}

function Tier3Page({
  flags,
  feature,
  eyebrow,
  title,
  description,
}: {
  flags?: FeatureFlags;
  feature: keyof FeatureFlags;
  eyebrow: string;
  title: string;
  description: string;
}) {
  if (!flags) {
    return (
      <BuildStepPage
        description="Feature availability could not be loaded. Try again when the service is available."
        eyebrow={eyebrow}
        step="Availability is unknown."
        title={title}
      />
    );
  }

  if (!flags[feature]) {
    return (
      <section className="space-y-5">
        <PageHeading eyebrow={eyebrow} title={title} description={description} />
        <p className="border-l-2 border-line pl-4 text-sm font-medium text-slate-600">
          This feature is planned and is not available in this demo.
        </p>
      </section>
    );
  }

  return (
    <BuildStepPage
      description={description}
      eyebrow={eyebrow}
      step="Enabled in the demo settings; the screen is scheduled for a later build step."
      title={title}
    />
  );
}

function RoleRoute({
  user,
  role,
  children,
}: {
  user?: Me;
  role: Role;
  children: ReactNode;
}) {
  if (!user) return <p role="status">Checking your account…</p>;
  return user.roles.includes(role) ? <>{children}</> : <Navigate replace to="/" />;
}

function SignedInRoute({ user, children }: { user?: Me; children: ReactNode }) {
  if (!user) return <p role="status">Checking your account…</p>;
  return user.status === "active" ? (
    <>{children}</>
  ) : (
    <Navigate replace to="/register" />
  );
}

function AccountPage({
  user,
  flags,
  queryClient,
}: {
  user: Me;
  flags?: FeatureFlags;
  queryClient: QueryClient;
}) {
  const [tier3Enabled, setTier3Enabled] = useState(false);

  useEffect(() => {
    setTier3Enabled(window.localStorage.getItem("anvay-demo-tier3") === "all");
  }, []);

  const chooseRole = (role: "guest" | Role) => {
    setMockRole(role);
    void queryClient.invalidateQueries({ queryKey: ["me"] });
  };

  const toggleTier3 = (enabled: boolean) => {
    setTier3Enabled(enabled);
    setMockTier3(enabled);
    void queryClient.invalidateQueries({ queryKey: ["features"] });
  };

  return (
    <section className="space-y-8">
      <PageHeading
        description="Account and role controls are being completed in the authentication build step."
        eyebrow="Your space"
        title="Account"
      />

      <div className="max-w-2xl border-y border-line py-5">
        <h2 className="text-sm font-semibold">Current demo identity</h2>
        <p className="mt-2 text-sm text-slate-600">
          {user.display_name} · {user.roles[0] ?? "guest"}
        </p>
        {USE_MOCK && (
          <div className="mt-4 flex flex-wrap gap-2">
            {(["guest", "student", "guide", "admin"] as const).map((role) => (
              <button
                aria-pressed={
                  role === "guest"
                    ? user.status === "guest"
                    : user.roles.includes(role)
                }
                className="min-h-11 rounded border border-line bg-white px-3 text-sm font-medium hover:border-accent"
                key={role}
                onClick={() => chooseRole(role)}
                type="button"
              >
                Use {role} demo
              </button>
            ))}
          </div>
        )}
      </div>

      {USE_MOCK && (
        <fieldset className="max-w-2xl border-b border-line pb-5">
          <legend className="text-sm font-semibold">Mock feature switch</legend>
          <label className="mt-3 flex min-h-11 cursor-pointer items-center gap-3 text-sm text-slate-700">
            <input
              checked={tier3Enabled}
              className="h-5 w-5 accent-accent"
              onChange={(event) => toggleTier3(event.currentTarget.checked)}
              type="checkbox"
            />
            Enable all Tier 3 demo flags
          </label>
          <p className="mt-1 text-xs leading-5 text-slate-500">
            {flags
              ? `Insights, drafting, and contribution are ${flags.f4_insights ? "enabled" : "on the roadmap"}.`
              : "Feature availability is still loading."}
          </p>
        </fieldset>
      )}

      {!USE_MOCK && (
        <p className="text-sm text-slate-600">
          Sign-in settings will be available when account screens are added.
        </p>
      )}
    </section>
  );
}

function RouteSet({
  user,
  routeUser,
  flags,
  queryClient,
}: {
  user: Me;
  routeUser?: Me;
  flags?: FeatureFlags;
  queryClient: QueryClient;
}) {
  return (
    <Routes>
      <Route
        element={
          <AppShell user={user} />
        }
      >
        <Route
          path="dashboard"
          element={<DashboardPage />}
        />
        <Route
          index
          element={<FindPage />}
        />
        <Route
          path="resources/:resourceId"
          element={<ResourceDetailPage />}
        />
        <Route
          path="check"
          element={<CheckPage user={user} />}
        />
        <Route
          path="projects"
          element={<ProjectsPage />}
        />
        <Route
          path="projects/:projectId"
          element={<ProjectDetailPage />}
        />
        <Route
          path="projects/:projectId/drafts"
          element={
            <Tier3Page
              description="Draft a report section from your notes. Drafts are labelled and are never inserted into a report."
              eyebrow="Report tools"
              feature="f5_drafting"
              flags={flags}
              title="Draft from notes"
            />
          }
        />
        <Route
          path="subjects/:subjectId/insights"
          element={
            <Tier3Page
              description="Explore reviewed topic counts linked to their source papers. Counts are not predictions."
              eyebrow="Study material"
              feature="f4_insights"
              flags={flags}
              title="Topic insights"
            />
          }
        />
        <Route
          path="contribute"
          element={
            <SignedInRoute user={routeUser}>
              <Tier3Page
                description="Share a paper only when you have the right to do so. Contributions are reviewed before publication."
                eyebrow="Study material"
                feature="f7_contribute"
                flags={flags}
                title="Contribute a paper"
              />
            </SignedInRoute>
          }
        />
        <Route
          path="guide"
          element={
            <RoleRoute role="guide" user={routeUser}>
              <BuildStepPage
                description="Review projects explicitly shared with you and track readiness without seeing a student's report text."
                eyebrow="Guide workspace"
                step="Guide views are part of a later build step."
                title="Shared projects"
              />
            </RoleRoute>
          }
        />
        <Route
          path="guide/:projectId"
          element={
            <RoleRoute role="guide" user={routeUser}>
              <BuildStepPage
                description="Readiness counts and the shared checklist will appear here."
                eyebrow="Guide workspace"
                step="The shared project view is not part of this step."
                title="Shared project"
              />
            </RoleRoute>
          }
        />
        <Route
          path="admin/profiles"
          element={
            <RoleRoute role="admin" user={routeUser}>
              <BuildStepPage
                description="Edit report format values without changing the profile version used by earlier checks."
                eyebrow="Department"
                step="Profile management is a later build step."
                title="Report profiles"
              />
            </RoleRoute>
          }
        />
        <Route
          path="admin/moderation"
          element={
            <RoleRoute role="admin" user={routeUser}>
              <Tier3Page
                description="Review contributions and resolve reports about papers."
                eyebrow="Department"
                feature="f7_contribute"
                flags={flags}
                title="Moderation"
              />
            </RoleRoute>
          }
        />
        <Route
          path="account"
          element={
            <AccountPage flags={flags} queryClient={queryClient} user={user} />
          }
        />
        <Route
          path="login"
          element={
            <BuildStepPage
              description="Sign in to keep projects and use your assigned workspace."
              eyebrow="Account"
              step="Login and registration forms are part of a later build step."
              title="Log in"
            />
          }
        />
        <Route
          path="register"
          element={
            <BuildStepPage
              description="Create an account to keep your projects and revisions."
              eyebrow="Account"
              step="Registration is part of a later build step."
              title="Create an account"
            />
          }
        />
        <Route
          path="*"
          element={
            <BuildStepPage
              description="The page you requested is not available."
              eyebrow="ANVAY"
              step="Choose a destination from the navigation."
              title="Page not found"
            />
          }
        />
      </Route>
    </Routes>
  );
}

async function loadSession(): Promise<Me> {
  try {
    return await api.getMe();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return api.createGuest();
    throw error;
  }
}

export default function App({ queryClient }: AppProps) {
  const [toast, setToast] = useState<string | null>(null);
  const featuresQuery = useQuery({
    queryKey: ["features"],
    queryFn: api.getFeatures,
    staleTime: Infinity,
    retry: false,
  });
  const userQuery = useQuery({
    queryKey: ["me"],
    queryFn: loadSession,
    staleTime: 30_000,
  });

  useEffect(() => {
    const error = featuresQuery.error ?? userQuery.error;
    if (error instanceof Error) setToast(error.message);
  }, [featuresQuery.error, userQuery.error]);

  // Wait for the session cookie; other screens' requests need it.
  if (userQuery.isPending) return <p role="status">Loading…</p>;

  return (
    <>
      <RouteSet
        flags={featuresQuery.data}
        queryClient={queryClient}
        user={userQuery.data ?? demoUsers.guest}
        routeUser={userQuery.data ?? (userQuery.isError ? demoUsers.guest : undefined)}
      />
      {toast && <ErrorToast message={toast} onDismiss={() => setToast(null)} />}
    </>
  );
}
