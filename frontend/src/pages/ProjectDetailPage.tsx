import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Check,
  CircleHelp,
  FilePlus2,
  FileText,
  MessageSquareText,
  Pencil,
  Save,
  ShieldCheck,
  Trash2,
  Upload,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { formatInTimeZone } from "date-fns-tz";
import { Link, useNavigate, useOutletContext, useParams } from "react-router-dom";
import { api, USE_MOCK } from "../api/client";
import type { CheckRun, ChecklistItem, ChecklistStatus, Revision } from "../api/types";
import type { AppShellOutletContext } from "../components/AppShell";
import { ErrorToast } from "../components/ErrorToast";

function formatIst(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return `${formatInTimeZone(date, "Asia/Kolkata", "d MMM yyyy, h:mm a")} IST`;
}

function RevisionSummary({
  revision,
  checkRun,
  isLoading,
  isError,
}: {
  revision: Revision;
  checkRun?: CheckRun;
  isLoading: boolean;
  isError: boolean;
}) {
  return (
    <article
      className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between"
      data-testid={`revision-${revision.number}`}
    >
      <div className="flex min-w-0 items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#efefed] text-ink">
          <FileText aria-hidden="true" size={18} />
        </span>
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-ink">
            Revision {revision.number}
            {" · "}
            <span className="font-normal text-slate-500">
              {revision.source === "fix" ? "Safe fixes" : "Uploaded"}
            </span>
          </h3>
          <p className="mt-1 text-xs text-slate-600">{formatIst(revision.created_at)}</p>
        </div>
      </div>
      <div aria-live="polite" className="pl-[3.25rem] text-xs text-slate-600 sm:pl-0">
        {isLoading ? (
          <span>Loading check summary…</span>
        ) : isError ? (
          <span>Check summary unavailable.</span>
        ) : checkRun ? (
          <span>
            {checkRun.summary.pass} meet format · {checkRun.summary.fail} need changes ·{" "}
            {checkRun.summary.cannot_check} need manual review
          </span>
        ) : (
          <span>No check summary available.</span>
        )}
      </div>
    </article>
  );
}

function statusExplanation(checkRun: CheckRun | undefined, ruleId: string): string {
  const status = checkRun?.results.find((result) => result.rule_id === ruleId)?.status;
  if (status === "pass") return `${ruleId} passes`;
  if (status === "fail") return `${ruleId} needs a change`;
  if (status === "cannot_check") return `${ruleId} needs manual review`;
  return ruleId;
}

function ChecklistRow({
  item,
  latestCheck,
  isEditing,
  editText,
  isSaving,
  onEdit,
  onCancelEdit,
  onEditText,
  onSaveEdit,
  onStatusChange,
}: {
  item: ChecklistItem;
  latestCheck?: CheckRun;
  isEditing: boolean;
  editText: string;
  isSaving: boolean;
  onEdit: () => void;
  onCancelEdit: () => void;
  onEditText: (value: string) => void;
  onSaveEdit: () => void;
  onStatusChange: (status: ChecklistStatus) => void;
}) {
  const resolvedByRule =
    item.resolved_by === "rule" && item.linked_rule_id
      ? `Resolved by check (${statusExplanation(latestCheck, item.linked_rule_id)}).`
      : item.status === "resolved"
        ? "Marked resolved by a person."
        : item.category === "content"
          ? "Content feedback stays open until a person resolves it."
          : null;

  return (
    <article
      className="border-t border-[#e8e8e5] py-4 first:border-t-0"
      data-testid="checklist-item"
    >
      <div className="flex items-start gap-3">
        <input
          aria-label={`${item.status === "resolved" ? "Reopen" : "Resolve"}: ${item.text}`}
          checked={item.status === "resolved"}
          className="mt-0.5 h-5 w-5 shrink-0 accent-[#171717]"
          data-testid="checklist-tick"
          onChange={(event) =>
            onStatusChange(event.currentTarget.checked ? "resolved" : "open")
          }
          type="checkbox"
        />
        <div className="min-w-0 flex-1">
          {isEditing ? (
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                aria-label="Edit checklist item"
                className="min-h-11 min-w-0 flex-1 rounded-lg border border-transparent bg-[#f3f3f1] px-3 text-sm text-ink focus:border-[#777] focus:outline-none focus:ring-2 focus:ring-black/10"
                maxLength={500}
                onChange={(event) => onEditText(event.currentTarget.value)}
                value={editText}
              />
              <div className="flex gap-2">
                <button
                  aria-label="Save checklist item"
                  className="grid min-h-11 min-w-11 place-items-center rounded-lg bg-[#171717] text-white hover:bg-[#333] disabled:opacity-50"
                  disabled={isSaving || !editText.trim()}
                  onClick={onSaveEdit}
                  type="button"
                >
                  <Save aria-hidden="true" size={16} />
                </button>
                <button
                  aria-label="Cancel checklist edit"
                  className="grid min-h-11 min-w-11 place-items-center rounded-lg text-slate-600 hover:bg-[#f1f1ef]"
                  onClick={onCancelEdit}
                  type="button"
                >
                  <X aria-hidden="true" size={16} />
                </button>
              </div>
            </div>
          ) : (
            <>
              <p
                className={`text-sm leading-6 text-ink ${
                  item.status === "resolved" ? "line-through decoration-stone-400" : ""
                }`}
              >
                {item.text}
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-600">
                <span className="rounded-md bg-[#f3f3f1] px-2 py-1 capitalize">
                  {item.category}
                </span>
                <span>{item.source === "guide" ? "Guide comment" : "Your note"}</span>
                {item.linked_rule_id && (
                  <span title="This item is connected to a report format rule.">
                    {item.linked_rule_id} · {statusExplanation(latestCheck, item.linked_rule_id)}
                  </span>
                )}
              </div>
              {resolvedByRule && (
                <p
                  className="mt-2 inline-flex items-center gap-1.5 text-xs text-slate-600"
                  title={
                    item.category === "content"
                      ? "Content feedback is not resolved automatically by a format check."
                      : undefined
                  }
                >
                  {item.resolved_by === "rule" ? (
                    <ShieldCheck aria-hidden="true" size={14} />
                  ) : (
                    <Check aria-hidden="true" size={14} />
                  )}
                  {resolvedByRule}
                </p>
              )}
            </>
          )}
        </div>
        {!isEditing && (
          <button
            aria-label={`Edit: ${item.text}`}
            className="grid min-h-11 min-w-11 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-[#f1f1ef]"
            onClick={onEdit}
            type="button"
          >
            <Pencil aria-hidden="true" size={16} />
          </button>
        )}
      </div>
    </article>
  );
}

export default function ProjectDetailPage() {
  const { projectId = "" } = useParams();
  const { dark } = useOutletContext<AppShellOutletContext>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const uploadInput = useRef<HTMLInputElement>(null);
  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId),
    enabled: Boolean(projectId),
  });
  const revisionsQuery = useQuery({
    queryKey: ["project-revisions", projectId],
    queryFn: () => api.listRevisions(projectId),
    enabled: Boolean(projectId),
  });
  const checklistQuery = useQuery({
    queryKey: ["project-checklist", projectId],
    queryFn: () => api.getChecklist(projectId),
    enabled: Boolean(projectId),
  });
  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    staleTime: Infinity,
    retry: false,
  });
  const revisions = useMemo(
    () =>
      [...(revisionsQuery.data ?? [])].sort(
        (left, right) => right.number - left.number,
      ),
    [revisionsQuery.data],
  );
  const revisionCheckQueries = useQueries({
    queries: revisions.map((revision) => ({
      queryKey: ["revision-check", revision.id],
      queryFn: () => api.getChecks(revision.id),
      retry: false,
    })),
  });
  const latestCheck = revisionCheckQueries[0]?.data;
  const project = projectQuery.data;
  const [shareEmail, setShareEmail] = useState("");
  const [sharing, setSharing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [showDeleteConfirmation, setShowDeleteConfirmation] = useState(false);
  const [editingItemId, setEditingItemId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [savingItemId, setSavingItemId] = useState<string | null>(null);
  const [pasteComments, setPasteComments] = useState("");
  const [parsingComments, setParsingComments] = useState(false);
  const [addedLineSummary, setAddedLineSummary] = useState("");
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const queryError =
    projectQuery.error ??
    revisionsQuery.error ??
    checklistQuery.error ??
    healthQuery.error ??
    revisionCheckQueries.find((query) => query.error)?.error;

  useEffect(() => {
    if (queryError instanceof Error) setToastMessage(queryError.message);
  }, [queryError]);

  const shareProject = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!project || !shareEmail.trim()) return;

    setSharing(true);
    setToastMessage(null);
    try {
      const updatedProject = await api.shareProject(project.id, {
        guide_email: shareEmail.trim(),
      });
      queryClient.setQueryData(["project", projectId], updatedProject);
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      setShareEmail("");
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The project could not be shared.",
      );
    } finally {
      setSharing(false);
    }
  };

  const uploadRevision = async (file?: File) => {
    if (!file || !project) return;
    if (!file.name.toLocaleLowerCase().endsWith(".docx")) {
      setToastMessage("Choose a Word document with a .docx extension.");
      return;
    }

    setUploading(true);
    setToastMessage(null);
    try {
      const result = await api.uploadRevision(project.id, file);
      setAddedLineSummary("");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["project", projectId] }),
        queryClient.invalidateQueries({ queryKey: ["project-revisions", projectId] }),
        queryClient.invalidateQueries({ queryKey: ["project-checklist", projectId] }),
        queryClient.invalidateQueries({ queryKey: ["projects"] }),
      ]);
      setToastMessage(
        `Revision ${result.revision.number} uploaded. Its format check is ready below.`,
      );
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The revision could not be uploaded.",
      );
    } finally {
      setUploading(false);
      if (uploadInput.current) uploadInput.current.value = "";
    }
  };

  const parseComments = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!project) return;
    const lines = pasteComments
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0) {
      setToastMessage("Paste at least one guide comment to add to the checklist.");
      return;
    }

    setParsingComments(true);
    setToastMessage(null);
    setAddedLineSummary("");
    try {
      const created = await api.addComments(project.id, lines.join("\n"));
      setAddedLineSummary(
        `${lines.length} comment line${lines.length === 1 ? "" : "s"} sent · ${created.length} checklist item${created.length === 1 ? "" : "s"} added.`,
      );
      setPasteComments("");
      await queryClient.invalidateQueries({
        queryKey: ["project-checklist", projectId],
      });
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The guide comments could not be added.",
      );
    } finally {
      setParsingComments(false);
    }
  };

  const updateChecklistItem = async (
    item: ChecklistItem,
    change: { status?: ChecklistStatus; text?: string },
  ) => {
    setSavingItemId(item.id);
    setToastMessage(null);
    try {
      const updated = await api.updateChecklistItem(item.id, change);
      queryClient.setQueryData<ChecklistItem[]>(
        ["project-checklist", projectId],
        (current) =>
          current?.map((entry) => (entry.id === updated.id ? updated : entry)),
      );
      if (change.text !== undefined) setEditingItemId(null);
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The checklist item could not be updated.",
      );
    } finally {
      setSavingItemId(null);
    }
  };

  const deleteProject = async () => {
    if (!project) return;
    setDeleting(true);
    setToastMessage(null);
    try {
      await api.deleteProject(project.id);
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      navigate("/projects");
    } catch (error) {
      setToastMessage(
        error instanceof Error ? error.message : "The project could not be deleted.",
      );
    } finally {
      setDeleting(false);
    }
  };

  if (projectQuery.isLoading) {
    return (
      <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
        <div className="dashboard-width-container">
          <p className="py-12 text-center text-sm text-slate-600" role="status">
            Loading project…
          </p>
        </div>
      </div>
    );
  }

  if (projectQuery.isError || !project) {
    return (
      <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
        <div className="dashboard-width-container space-y-5">
          <Link
            className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-ink hover:underline"
            to="/projects"
          >
            <ArrowLeft aria-hidden="true" size={17} />
            Back to projects
          </Link>
          <section className="rounded-[1.5rem] bg-white p-6">
            <h1 className="text-lg font-semibold text-ink">Project unavailable</h1>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              {projectQuery.error instanceof Error
                ? projectQuery.error.message
                : "This project could not be found."}
            </p>
          </section>
        </div>
      </div>
    );
  }

  return (
    <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
      <div className="dashboard-width-container space-y-5">
        <section className="space-y-5">
          <header className="flex flex-col gap-5">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div className="min-w-0">
                <Link
                  className="inline-flex min-h-9 items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-ink"
                  to="/projects"
                >
                  <ArrowLeft aria-hidden="true" size={15} />
                  All projects
                </Link>
                <p className="mt-2 text-xs font-medium uppercase tracking-[0.12em] text-slate-500">
                  Your study workspace
                </p>
                <h1 className="mt-1 break-words text-3xl font-semibold tracking-tight sm:text-4xl">
                  {project.title}
                </h1>
                <p className="mt-2 text-sm text-slate-600">
                  {project.profile_name} · Version {project.profile_version}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <input
                  accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  className="hidden"
                  data-testid="project-revision-input"
                  onChange={(event) =>
                    void uploadRevision(event.currentTarget.files?.[0])
                  }
                  ref={uploadInput}
                  type="file"
                />
                <button
                  className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-[#171717] px-4 text-xs font-semibold text-white hover:bg-[#333] disabled:opacity-50"
                  disabled={uploading}
                  onClick={() => uploadInput.current?.click()}
                  type="button"
                >
                  <Upload aria-hidden="true" size={15} />
                  {uploading ? "Uploading…" : "Add revision"}
                </button>
                <button
                  className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-white px-4 text-xs font-semibold text-ink hover:bg-[#f1f1ef]"
                  data-testid="delete-project-button"
                  onClick={() => setShowDeleteConfirmation((current) => !current)}
                  type="button"
                >
                  <Trash2 aria-hidden="true" size={15} />
                  Delete
                </button>
              </div>
            </div>
            <div className="flex items-center justify-between border-b border-[#d8d8d5] pb-4">
              <p className="text-xs text-slate-500">
                {project.latest_revision_number} revision
                {project.latest_revision_number === 1 ? "" : "s"}
                {USE_MOCK ? " · demo data" : ""}
              </p>
              <p className="text-xs text-slate-500">
                {project.guide
                  ? `Shared with ${project.guide.display_name}`
                  : "Not shared with a guide"}
              </p>
            </div>
          </header>

      {showDeleteConfirmation && (
        <section
          aria-labelledby="delete-project-heading"
          className="flex flex-col gap-4 rounded-[1.5rem] bg-[#dededb] p-4 sm:flex-row sm:items-center sm:justify-between"
        >
          <div>
            <h2
              className="text-sm font-semibold text-ink"
              id="delete-project-heading"
            >
              Delete this project?
            </h2>
            <p className="mt-1 text-sm leading-5 text-slate-600">
              Its revisions and checklist will no longer be available.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              className="min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white hover:bg-[#333] disabled:opacity-50"
              data-testid="delete-project-confirm"
              disabled={deleting}
              onClick={() => void deleteProject()}
              type="button"
            >
              {deleting ? "Deleting…" : "Delete project"}
            </button>
            <button
              className="min-h-11 rounded-xl bg-white px-4 text-sm font-semibold text-ink hover:bg-[#f1f1ef]"
              onClick={() => setShowDeleteConfirmation(false)}
              type="button"
            >
              Keep it
            </button>
          </div>
        </section>
      )}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(18rem,0.85fr)]">
        <section
          aria-labelledby="revisions-heading"
          className="rounded-[1.5rem] bg-white p-4 sm:p-6"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-ink" id="revisions-heading">
                Report revisions
              </h2>
              <p className="mt-1 text-sm leading-5 text-slate-600">
                Each upload is checked separately. Safe fixes create a new revision.
              </p>
            </div>
            <span className="text-xs text-slate-500">
              {revisions.length} revision{revisions.length === 1 ? "" : "s"}
            </span>
          </div>
          {revisionsQuery.isLoading ? (
            <p className="py-8 text-sm text-slate-600" role="status">
              Loading revisions…
            </p>
          ) : revisionsQuery.isError ? (
            <div className="mt-4 rounded-xl bg-[#f3f3f1] p-4">
              <p className="text-sm text-slate-600">Revisions could not be loaded.</p>
              <button
                className="mt-3 min-h-10 rounded-lg bg-white px-3 text-xs font-semibold text-ink"
                onClick={() => void revisionsQuery.refetch()}
                type="button"
              >
                Try again
              </button>
            </div>
          ) : revisions.length === 0 ? (
            <div className="mt-5 rounded-xl bg-[#f3f3f1] px-4 py-8 text-center">
              <FilePlus2 aria-hidden="true" className="mx-auto text-slate-500" size={22} />
              <p className="mt-3 text-sm font-semibold text-ink">No report uploaded yet.</p>
              <p className="mt-1 text-xs leading-5 text-slate-600">
                Add a DOCX revision to run its first format check.
              </p>
            </div>
          ) : (
            <div className="mt-3 divide-y divide-[#e8e8e5] border-b border-[#e8e8e5]">
              {revisions.map((revision, index) => (
                <RevisionSummary
                  checkRun={revisionCheckQueries[index]?.data}
                  isError={Boolean(revisionCheckQueries[index]?.isError)}
                  isLoading={Boolean(revisionCheckQueries[index]?.isLoading)}
                  key={revision.id}
                  revision={revision}
                />
              ))}
            </div>
          )}
          <p className="mt-4 rounded-xl bg-[#f3f3f1] px-3 py-3 text-xs leading-5 text-slate-600">
            A passing check is advisory, not guide approval.
          </p>
        </section>

        <section
          aria-labelledby="sharing-heading"
          className="rounded-[1.5rem] bg-[#dededb] p-4 sm:p-6"
        >
          <div className="flex items-start gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white text-ink">
              <Users aria-hidden="true" size={18} />
            </span>
            <div>
              <h2 className="text-base font-semibold text-ink" id="sharing-heading">
                Guide access
              </h2>
              <p className="mt-1 text-sm leading-5 text-slate-600">
                Share this project when you’re ready for a guide to review it.
              </p>
            </div>
          </div>
          <p className="mt-4 rounded-xl bg-white px-3 py-3 text-sm text-ink">
            {project.guide
              ? `Shared with ${project.guide.display_name}`
              : "Not shared with a guide"}
          </p>
          <form className="mt-4 space-y-3" onSubmit={shareProject}>
            <label className="block text-xs font-semibold text-ink" htmlFor="share-input">
              Guide’s college email
            </label>
            <input
              autoComplete="email"
              className="min-h-12 w-full rounded-xl border border-transparent bg-white px-3 text-sm text-ink placeholder:text-slate-500 focus:border-[#777] focus:outline-none focus:ring-2 focus:ring-black/10"
              data-testid="share-input"
              id="share-input"
              onChange={(event) => setShareEmail(event.currentTarget.value)}
              placeholder="guide@college.edu"
              required
              type="email"
              value={shareEmail}
            />
            <button
              className="min-h-11 w-full rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white transition hover:bg-[#333] disabled:opacity-50"
              data-testid="share-button"
              disabled={sharing}
              type="submit"
            >
              {sharing ? "Sharing…" : project.guide ? "Update guide access" : "Share project"}
            </button>
          </form>
          <p className="mt-4 flex items-start gap-2 text-xs leading-5 text-slate-600">
            <CircleHelp aria-hidden="true" className="mt-0.5 shrink-0" size={14} />
            Guides see readiness counts and checklist items for projects you share.
          </p>
        </section>
      </div>

      <section
        aria-labelledby="checklist-heading"
        className="rounded-[1.5rem] bg-white p-4 sm:p-6"
      >
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
          <div>
            <h2 className="text-base font-semibold text-ink" id="checklist-heading">
              Guide feedback checklist
            </h2>
            <p className="mt-1 text-sm leading-5 text-slate-600">
              Format comments can resolve after a rule passes. Content comments need a person.
            </p>
          </div>
          <span className="text-xs text-slate-500">
            {(checklistQuery.data ?? []).filter((item) => item.status === "open").length} open
          </span>
        </div>

        <form className="mt-5 space-y-3" onSubmit={parseComments}>
          <label
            className="flex items-center gap-2 text-xs font-semibold text-ink"
            htmlFor="paste-comments-input"
          >
            <MessageSquareText aria-hidden="true" size={15} />
            Paste guide comments, one per line
          </label>
          <textarea
            className="min-h-28 w-full resize-y rounded-xl border border-transparent bg-[#f3f3f1] p-3 text-sm leading-6 text-ink placeholder:text-slate-500 focus:border-[#777] focus:bg-white focus:outline-none focus:ring-2 focus:ring-black/10"
            data-testid="paste-comments-input"
            id="paste-comments-input"
            onChange={(event) => setPasteComments(event.currentTarget.value)}
            placeholder={"Set the left margin to 3.5 cm.\nExplain how the evaluation sample was selected."}
            value={pasteComments}
          />
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="text-xs leading-5 text-slate-600">
              <p>
                {pasteComments
                  .split(/\r?\n/)
                  .filter((line) => line.trim()).length}{" "}
                non-empty comment lines
              </p>
              {healthQuery.data?.llm_configured && (
                <p>Comments are processed by an external language model when configured.</p>
              )}
              {healthQuery.isError && (
                <p>Model configuration could not be confirmed; avoid pasting sensitive text.</p>
              )}
            </div>
            <button
              className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white hover:bg-[#333] disabled:opacity-50 sm:self-auto"
              data-testid="parse-comments-button"
              disabled={parsingComments || !pasteComments.trim()}
              type="submit"
            >
              <MessageSquareText aria-hidden="true" size={16} />
              {parsingComments ? "Adding comments…" : "Add to checklist"}
            </button>
          </div>
          {addedLineSummary && (
            <p aria-live="polite" className="text-xs font-medium text-slate-600">
              {addedLineSummary}
            </p>
          )}
        </form>

        <div className="mt-5 border-t border-[#e8e8e5] pt-1">
          {checklistQuery.isLoading ? (
            <p className="py-6 text-sm text-slate-600" role="status">
              Loading checklist…
            </p>
          ) : checklistQuery.isError ? (
            <p className="py-6 text-sm text-slate-600">
              Checklist could not be loaded. Try refreshing the page.
            </p>
          ) : (checklistQuery.data ?? []).length === 0 ? (
            <div className="py-7 text-center">
              <p className="text-sm font-medium text-ink">No comments yet.</p>
              <p className="mt-1 text-xs text-slate-600">
                Paste feedback above to keep it connected to this report.
              </p>
            </div>
          ) : (
            checklistQuery.data?.map((item) => (
              <ChecklistRow
                editText={editText}
                isEditing={editingItemId === item.id}
                isSaving={savingItemId === item.id}
                item={item}
                key={item.id}
                latestCheck={latestCheck}
                onCancelEdit={() => setEditingItemId(null)}
                onEdit={() => {
                  setEditingItemId(item.id);
                  setEditText(item.text);
                }}
                onEditText={setEditText}
                onSaveEdit={() => {
                  const text = editText.trim();
                  if (text) void updateChecklistItem(item, { text });
                }}
                onStatusChange={(status) => void updateChecklistItem(item, { status })}
              />
            ))
          )}
        </div>
      </section>

      <p className="flex items-start gap-2 rounded-[1.25rem] bg-[#151515] px-4 py-3 text-xs leading-5 text-white/75">
        <XCircle aria-hidden="true" className="mt-0.5 shrink-0 text-white" size={14} />
        Report files are deleted 30 days after last activity.
      </p>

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
