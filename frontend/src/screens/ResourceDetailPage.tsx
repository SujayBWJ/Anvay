import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type SyntheticEvent,
} from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download, Flag, FileText } from "lucide-react";
import { formatInTimeZone } from "date-fns-tz";
import { isValid, parseISO } from "date-fns";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { ErrorToast } from "../components/ErrorToast";
import { formatResourceSize } from "../components/ResourceMetadata";

const PdfViewer = lazy(() => import("./PdfViewer"));

function formatPublishedAt(value: string): string {
  const date = parseISO(value);
  return isValid(date)
    ? `${formatInTimeZone(date, "Asia/Kolkata", "d MMM yyyy, h:mm a")} IST`
    : "Date unavailable";
}

function DetailSkeleton() {
  return (
    <div aria-label="Loading paper details" className="animate-pulse space-y-5" role="status">
      <div className="h-4 w-28 rounded bg-stone-200" />
      <div className="h-8 w-2/3 rounded bg-stone-200" />
      <div className="h-4 w-1/2 rounded bg-stone-200" />
      <div className="h-[28rem] rounded-xl bg-stone-200" />
      <span className="sr-only">Loading paper details</span>
    </div>
  );
}

export default function ResourceDetailPage() {
  const { resourceId = "" } = useParams();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [issueReason, setIssueReason] = useState("");
  const [issueError, setIssueError] = useState<string | null>(null);
  const [issueSent, setIssueSent] = useState(false);
  const [issueOpen, setIssueOpen] = useState(false);
  const [toastDismissed, setToastDismissed] = useState(false);
  const resourceQuery = useQuery({
    queryKey: ["resource", resourceId],
    queryFn: () => api.getResource(resourceId),
    enabled: Boolean(resourceId),
  });
  const resource = resourceQuery.data;
  const flagMutation = useMutation({
    mutationFn: (reason: string) => api.flagResource(resourceId, reason),
    onSuccess: () => {
      setIssueSent(true);
      setIssueReason("");
      setIssueError(null);
      setIssueOpen(false);
    },
    onError: (cause: unknown) => {
      setIssueError(
        cause instanceof Error
          ? cause.message
          : "Your report could not be sent. Please try again.",
      );
    },
  });

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (issueOpen && !dialog.open) dialog.showModal();
    else if (!issueOpen && dialog.open) dialog.close();
  }, [issueOpen]);

  const handleIssueSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const reason = issueReason.trim();
    if (!reason) {
      setIssueError("Add a short reason so the team can review this paper.");
      return;
    }
    setIssueError(null);
    flagMutation.mutate(reason);
  };

  const handleDialogClose = () => {
    setIssueOpen(false);
    setIssueError(null);
  };

  const handleDialogCancel = (event: SyntheticEvent<HTMLDialogElement>) => {
    event.preventDefault();
    setIssueOpen(false);
    setIssueError(null);
  };

  if (resourceQuery.isLoading) return <DetailSkeleton />;
  if (resourceQuery.error || !resource) {
    return (
      <section className="space-y-5">
        <Link
          className="inline-flex min-h-11 items-center gap-2 text-sm font-medium text-slate-600 hover:text-ink"
          to="/"
        >
          <ArrowLeft aria-hidden="true" size={17} />
          Back to papers
        </Link>
        <div className="rounded-2xl border border-line bg-white px-5 py-10 text-center">
          <FileText aria-hidden="true" className="mx-auto text-slate-500" size={28} />
          <h1 className="mt-4 text-lg font-semibold text-ink">Paper unavailable</h1>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">
            {resourceQuery.error instanceof Error
              ? resourceQuery.error.message
              : "This paper could not be found. Return to the catalogue and choose another."}
          </p>
          <button
            className="mt-4 min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white"
            onClick={() => void resourceQuery.refetch()}
            type="button"
          >
            Try again
          </button>
        </div>
        {resourceQuery.error instanceof Error && !toastDismissed && (
          <ErrorToast
            message={resourceQuery.error.message}
            onDismiss={() => setToastDismissed(true)}
          />
        )}
      </section>
    );
  }

  const downloadUrl = api.getResourceFileUrl(resource.id, true);
  const previewUrl = api.getResourceFileUrl(resource.id);
  const isNotes = resource.type === "notes";

  return (
    <section className="space-y-6">
      <Link
        className="inline-flex min-h-11 items-center gap-2 text-sm font-medium text-slate-600 hover:text-ink"
        to="/"
      >
        <ArrowLeft aria-hidden="true" size={17} />
        Back to papers
      </Link>

      <header className="rounded-2xl border border-line bg-white p-4 sm:p-6">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              {isNotes ? "Notes" : "Question paper"}
            </p>
            <h1 className="mt-2 break-words text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              {resource.title}
            </h1>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              {resource.subject_name} · {resource.academic_year} · {resource.exam_session} session
            </p>
          </div>
          <a
            className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white transition hover:bg-[#333] focus-visible:outline-offset-2"
            data-testid="download-button"
            download={`${resource.title}.pdf`}
            href={downloadUrl}
          >
            <Download aria-hidden="true" size={17} />
            Download paper
          </a>
        </div>

        <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-4 border-t border-line pt-4 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Exam type</dt>
            <dd className="mt-1 font-medium capitalize text-ink">
              {resource.exam_type.replaceAll("_", " ")}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">File size</dt>
            <dd className="mt-1 font-medium text-ink">
              {formatResourceSize(resource.size_bytes)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Review status</dt>
            <dd className="mt-1 font-medium text-ink">
              {resource.provenance === "contributed"
                ? "Reviewed and published"
                : resource.status === "published"
                  ? "Published by department"
                  : "Not published"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Published</dt>
            <dd className="mt-1 font-medium text-ink">
              {formatPublishedAt(resource.published_at)}
            </dd>
          </div>
        </dl>

        {resource.description && (
          <p className="mt-4 max-w-3xl text-sm leading-6 text-slate-600">
            {resource.description}
          </p>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
          {issueSent ? (
            <p className="min-h-11 flex items-center text-sm text-slate-700" role="status">
              Thanks. Your report has been sent for review.
            </p>
          ) : (
            <button
              className="inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm font-medium text-slate-600 hover:bg-stone-100 hover:text-ink"
              data-testid="flag-button"
              onClick={() => {
                flagMutation.reset();
                setIssueError(null);
                setIssueOpen(true);
              }}
              type="button"
            >
              <Flag aria-hidden="true" size={16} />
              Report an issue
            </button>
          )}
          <span className="text-xs text-slate-500">
            Published papers are shared for study use.
          </span>
        </div>
      </header>

      <Suspense
        fallback={
          <div
            aria-label="Loading PDF viewer"
            className="grid min-h-80 place-items-center rounded-xl border border-line bg-[#eeede7] text-sm text-slate-600"
            role="status"
          >
            Loading paper preview…
          </div>
        }
      >
        <PdfViewer
          downloadName={`${resource.title}.pdf`}
          downloadUrl={downloadUrl}
          source={previewUrl}
        />
      </Suspense>

      <dialog
        aria-labelledby="issue-dialog-title"
        className="w-[calc(100%-2rem)] max-w-lg rounded-2xl border border-line bg-white p-0 text-ink shadow-xl backdrop:bg-ink/40"
        onCancel={handleDialogCancel}
        onClose={handleDialogClose}
        ref={dialogRef}
      >
        <form className="p-5 sm:p-6" onSubmit={handleIssueSubmit}>
          <h2 className="text-lg font-semibold" id="issue-dialog-title">
            Report an issue
          </h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            Tell the team what looks wrong. Your report helps keep the catalogue useful.
          </p>
          <label className="mt-5 block text-sm font-medium" htmlFor="issue-reason">
            What should we review?
          </label>
          <textarea
            autoFocus
            className="mt-2 min-h-28 w-full resize-y rounded-xl border border-line p-3 text-sm leading-6 focus:border-[#777] focus:outline-none focus:ring-2 focus:ring-black/10"
            id="issue-reason"
            onChange={(event) => setIssueReason(event.currentTarget.value)}
            placeholder="For example: the file is for a different subject."
            value={issueReason}
          />
          {issueError && (
            <p className="mt-2 text-sm text-slate-700" role="alert">
              {issueError}
            </p>
          )}
          <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button
              className="min-h-11 rounded-xl border border-line px-4 text-sm font-semibold hover:bg-stone-50"
              onClick={() => setIssueOpen(false)}
              type="button"
            >
              Cancel
            </button>
            <button
              className="min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white disabled:cursor-wait disabled:opacity-60"
              disabled={flagMutation.isPending}
              type="submit"
            >
              {flagMutation.isPending ? "Sending…" : "Send report"}
            </button>
          </div>
        </form>
      </dialog>
    </section>
  );
}
