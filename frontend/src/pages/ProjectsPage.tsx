import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileText, FolderKanban, Plus, Search, Users } from "lucide-react";
import { formatInTimeZone } from "date-fns-tz";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import { api, USE_MOCK } from "../api/client";
import type { Project } from "../api/types";
import type { AppShellOutletContext } from "../components/AppShell";
import { ErrorToast } from "../components/ErrorToast";
import { SelectMenu } from "../components/SelectMenu";

function createdDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return `${formatInTimeZone(date, "Asia/Kolkata", "d MMM yyyy")} · IST`;
}

function ProjectRow({ project }: { project: Project }) {
  return (
    <Link
      aria-label={`Open ${project.title}`}
      className="group block rounded-[1.5rem] bg-white p-4 transition-transform duration-200 hover:-translate-y-0.5 sm:p-5"
      data-testid="project-row"
      to={`/projects/${project.id}`}
    >
      <div className="flex items-start gap-3">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#efefed] text-ink">
          <FolderKanban aria-hidden="true" size={19} strokeWidth={1.8} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <h2 className="truncate text-base font-semibold text-ink">
              {project.title}
            </h2>
            <ArrowRight
              aria-hidden="true"
              className="mt-0.5 shrink-0 text-slate-500 transition-transform group-hover:translate-x-0.5"
              size={17}
            />
          </div>
          <p className="mt-1 text-sm leading-5 text-slate-600">
            {project.profile_name} · Version {project.profile_version}
          </p>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 border-t border-dashed border-[#d8d8d5] pt-3 text-xs text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <FileText aria-hidden="true" size={14} />
          {project.latest_revision_number} revision
          {project.latest_revision_number === 1 ? "" : "s"}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Users aria-hidden="true" size={14} />
          {project.guide
            ? `Shared with ${project.guide.display_name}`
            : "Not shared with a guide"}
        </span>
        <span>Created {createdDate(project.created_at)}</span>
      </div>
    </Link>
  );
}

function ProjectStat({
  label,
  value,
  detail,
  tone,
}: {
  label: string;
  value: string;
  detail: string;
  tone: "dark" | "light" | "mid";
}) {
  const toneClass =
    tone === "dark"
      ? "bg-[#151515] text-white"
      : tone === "mid"
        ? "bg-[#dededb] text-[#171717]"
        : "bg-white text-[#171717]";

  return (
    <article
      className={`min-h-44 rounded-[1.4rem] p-4 sm:p-5 ${toneClass}`}
      title={detail}
    >
      <p className="text-xs font-medium">{label}</p>
      <p className="mt-4 text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
      <p
        className={`mt-2 text-xs leading-5 ${
          tone === "dark" ? "text-white/65" : "text-slate-600"
        }`}
      >
        {detail}
      </p>
    </article>
  );
}

export default function ProjectsPage() {
  const { dark } = useOutletContext<AppShellOutletContext>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });
  const profilesQuery = useQuery({
    queryKey: ["profiles"],
    queryFn: api.listProfiles,
    staleTime: Infinity,
  });
  const [searchText, setSearchText] = useState("");
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [profileId, setProfileId] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const profiles = (profilesQuery.data ?? []).filter((profile) => profile.is_active);
  const activeProfile = profiles[0];
  const selectedProfileId = profileId || activeProfile?.id || "";
  const searchTerm = searchText.trim().toLocaleLowerCase();
  const projects = useMemo(
    () =>
      (projectsQuery.data ?? [])
        .filter((project) =>
          `${project.title} ${project.profile_name}`
            .toLocaleLowerCase()
            .includes(searchTerm),
        )
        .sort(
          (left, right) =>
            new Date(right.created_at).getTime() -
            new Date(left.created_at).getTime(),
        ),
    [projectsQuery.data, searchTerm],
  );
  const allProjects = projectsQuery.data;
  const revisionTotal = allProjects?.reduce(
    (total, project) => total + project.latest_revision_number,
    0,
  );
  const projectsWithReports = allProjects?.filter(
    (project) => project.latest_revision_number > 0,
  ).length;
  const sharedProjects = allProjects?.filter((project) => project.guide !== null).length;
  const queryError = projectsQuery.error ?? profilesQuery.error;

  useEffect(() => {
    if (queryError instanceof Error) setToastMessage(queryError.message);
  }, [queryError]);

  const submitProject = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle || !selectedProfileId) return;

    setIsCreating(true);
    setToastMessage(null);
    try {
      const project = await api.createProject({
        title: cleanTitle,
        profile_id: selectedProfileId,
      });
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      setTitle("");
      setCreating(false);
      navigate(`/projects/${project.id}`);
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The project could not be created.",
      );
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
      <div className="dashboard-width-container space-y-5">
        <section className="space-y-5">
          <header className="flex flex-col gap-5">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div>
                <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">
                  Your study workspace
                </p>
                <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">
                  Projects
                </h1>
                <p className="mt-2 max-w-2xl text-sm text-slate-600">
                  Keep reports, revisions, and guide feedback together.
                </p>
              </div>
              <div className="flex flex-col items-start gap-3 sm:items-end">
                <p className="text-xs text-slate-500">
                  {allProjects
                    ? `${allProjects.length} project${allProjects.length === 1 ? "" : "s"}`
                    : "Projects"}
                  {USE_MOCK ? " · demo data" : ""}
                </p>
                <button
                  className="inline-flex min-h-10 items-center justify-center gap-2 self-start rounded-xl bg-[#171717] px-4 text-xs font-semibold text-white transition hover:bg-[#333]"
                  data-testid="new-project-button"
                  onClick={() => {
                    setProfileId(activeProfile?.id ?? "");
                    setCreating((current) => !current);
                  }}
                  type="button"
                >
                  <Plus aria-hidden="true" size={16} />
                  New project
                </button>
              </div>
            </div>
            <div className="border-b border-[#d8d8d5] pb-4" />
          </header>

          <div className="dashboard-kpi-grid">
            <ProjectStat
              detail="Reports in this workspace."
              label="Projects"
              tone="dark"
              value={allProjects ? String(allProjects.length) : "—"}
            />
            <ProjectStat
              detail="Uploads and safe-fix copies across your projects."
              label="Report revisions"
              tone="light"
              value={revisionTotal === undefined ? "—" : String(revisionTotal)}
            />
            <ProjectStat
              detail="Projects with at least one uploaded report."
              label="With a report"
              tone="mid"
              value={projectsWithReports === undefined ? "—" : String(projectsWithReports)}
            />
            <ProjectStat
              detail="Projects currently shared with a guide."
              label="Shared with a guide"
              tone="light"
              value={sharedProjects === undefined ? "—" : String(sharedProjects)}
            />
          </div>

      {creating && (
        <section
          aria-labelledby="create-project-heading"
          className="rounded-[1.5rem] bg-white p-4 sm:p-6"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2
                className="text-base font-semibold text-ink"
                id="create-project-heading"
              >
                Start a project
              </h2>
              <p className="mt-1 text-sm leading-5 text-slate-600">
                Choose the report format this project will use.
              </p>
            </div>
            <button
              aria-label="Close new project form"
              className="grid min-h-11 min-w-11 place-items-center rounded-lg text-slate-600 hover:bg-[#f1f1ef]"
              onClick={() => setCreating(false)}
              type="button"
            >
              <span aria-hidden="true">×</span>
            </button>
          </div>
          <form
            className="mt-5 grid gap-4 sm:grid-cols-2 sm:items-end"
            onSubmit={submitProject}
          >
            <label className="block text-xs font-semibold text-ink">
              Project title
              <input
                autoComplete="off"
                className="mt-2 min-h-12 w-full rounded-xl border border-transparent bg-[#f3f3f1] px-3 text-sm font-normal text-ink focus:border-[#777] focus:bg-white focus:outline-none focus:ring-2 focus:ring-black/10"
                data-testid="create-project-title"
                maxLength={120}
                onChange={(event) => setTitle(event.currentTarget.value)}
                placeholder="e.g. Campus navigation study"
                required
                value={title}
              />
            </label>
            <div>
              <p className="mb-2 text-xs font-semibold text-ink">Report profile</p>
              <SelectMenu
                disabled={profiles.length === 0}
                label="Report profile"
                onChange={setProfileId}
                options={profiles.map((profile) => ({
                  value: profile.id,
                  label: `${profile.name} · Version ${profile.version}`,
                }))}
                testId="create-project-profile"
                value={selectedProfileId}
              />
              {profilesQuery.isError && (
                <p className="mt-2 text-xs text-slate-600">
                  Report profiles could not be loaded. Try again before creating a project.
                </p>
              )}
            </div>
            <div className="flex flex-wrap gap-2 sm:col-span-2">
              <button
                className="min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white transition hover:bg-[#333] disabled:cursor-not-allowed disabled:opacity-50"
                data-testid="create-project-button"
                disabled={isCreating || profiles.length === 0}
                type="submit"
              >
                {isCreating ? "Creating…" : "Create project"}
              </button>
              <button
                className="min-h-11 rounded-xl px-4 text-sm font-semibold text-slate-600 hover:bg-[#f1f1ef]"
                onClick={() => setCreating(false)}
                type="button"
              >
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      <section
        aria-labelledby="project-list-heading"
        className="space-y-4"
      >
        <div className="flex flex-col gap-3 border-b border-[#d8d8d5] pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2
              className="text-base font-semibold text-ink"
              id="project-list-heading"
            >
              All projects
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              {projectsQuery.isSuccess
                ? `${projects.length} project${projects.length === 1 ? "" : "s"}${searchTerm ? " match your search" : ""}.`
                : "Your reports and their latest revisions."}
            </p>
          </div>
          <label className="relative block w-full sm:max-w-xs">
            <span className="sr-only">Search projects</span>
            <Search
              aria-hidden="true"
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500"
              size={17}
            />
            <input
              autoComplete="off"
              className="min-h-11 w-full rounded-xl border border-transparent bg-white pl-10 pr-3 text-sm text-ink placeholder:text-slate-500 focus:border-[#777] focus:outline-none focus:ring-2 focus:ring-black/10"
              data-testid="projects-search-input"
              onChange={(event) => setSearchText(event.currentTarget.value)}
              placeholder="Search projects"
              type="search"
              value={searchText}
            />
          </label>
        </div>

        {projectsQuery.isLoading ? (
          <div aria-label="Loading projects" className="space-y-3" role="status">
            {[0, 1, 2].map((row) => (
              <div
                className="h-28 animate-pulse rounded-[1.5rem] bg-white"
                key={row}
              />
            ))}
            <span className="sr-only">Loading your projects</span>
          </div>
        ) : projectsQuery.isError ? (
          <div className="rounded-[1.5rem] bg-white px-5 py-10 text-center">
            <p className="text-sm font-semibold text-ink">
              Projects could not be loaded.
            </p>
            <button
              className="mt-4 min-h-11 rounded-xl border border-[#dededb] px-4 text-sm font-semibold text-ink hover:bg-[#f1f1ef]"
              onClick={() => void projectsQuery.refetch()}
              type="button"
            >
              Try again
            </button>
          </div>
        ) : projects.length === 0 ? (
          <div className="rounded-[1.5rem] bg-white px-5 py-12 text-center">
            <span className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-[#efefed] text-ink">
              <FolderKanban aria-hidden="true" size={20} />
            </span>
            <h3 className="mt-4 text-base font-semibold text-ink">
              {searchTerm ? "No projects match that search." : "No projects yet."}
            </h3>
            <p className="mx-auto mt-2 max-w-sm text-sm leading-6 text-slate-600">
              {searchTerm
                ? "Try another title or clear your search."
                : "Create a project to keep its report revisions and guide feedback in one place."}
            </p>
            {searchTerm ? (
              <button
                className="mt-4 min-h-11 rounded-xl border border-[#dededb] px-4 text-sm font-semibold text-ink hover:bg-[#f1f1ef]"
                onClick={() => setSearchText("")}
                type="button"
              >
                Clear search
              </button>
            ) : (
              <button
                className="mt-4 min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white hover:bg-[#333]"
                onClick={() => setCreating(true)}
                type="button"
              >
                Create your first project
              </button>
            )}
          </div>
        ) : (
          <div className="grid gap-3">
            {projects.map((project) => (
              <ProjectRow key={project.id} project={project} />
            ))}
          </div>
        )}
      </section>

          {toastMessage && (
            <ErrorToast
              message={toastMessage}
              onDismiss={() => setToastMessage(null)}
            />
          )}
        </section>
      </div>
    </div>
  );
}
