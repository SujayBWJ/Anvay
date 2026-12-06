import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, FileText, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Resource, ResourceType } from "../api/types";
import { ErrorToast } from "../components/ErrorToast";
import { formatResourceSize } from "../components/ResourceMetadata";
import { SelectMenu } from "../components/SelectMenu";

const BRANCH_KEY = "anvay.find.branch";
const SEMESTER_KEY = "anvay.find.semester";
const SUBJECT_KEY = "anvay.find.subject";
const YEARS = [2021, 2022, 2023, 2024];
const EXAM_SESSIONS = ["May", "November", "December", "April"];

function PageTitle() {
  return (
    <header className="flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight text-ink">
          Find what to study
        </h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-slate-600">
          One campus catalogue for previous-year papers and student notes.
        </p>
      </div>
    </header>
  );
}

function SkeletonRows() {
  return (
    <div aria-label="Loading papers" className="divide-y divide-line" role="status">
      {[0, 1, 2].map((row) => (
        <div className="flex animate-pulse items-center gap-4 py-5" key={row}>
          <div className="h-11 w-11 rounded-xl bg-stone-200" />
          <div className="min-w-0 flex-1 space-y-2">
            <div className="h-4 w-2/5 rounded bg-stone-200" />
            <div className="h-3 w-1/3 rounded bg-stone-200" />
          </div>
          <div className="hidden h-6 w-24 rounded bg-stone-200 sm:block" />
        </div>
      ))}
      <span className="sr-only">Loading study material</span>
    </div>
  );
}

function ResultRow({ resource }: { resource: Resource }) {
  return (
    <article
      className="group flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:gap-5 sm:py-5"
      data-testid="find-result-row"
    >
      <span
        aria-hidden="true"
        className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#f0f0ee] text-[#171717]"
      >
        <FileText size={19} strokeWidth={1.7} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <Link
            aria-label={`Open ${resource.title}`}
            className="text-sm font-semibold text-ink decoration-[#171717] decoration-2 underline-offset-4 hover:underline sm:text-base"
            to={`/resources/${resource.id}`}
          >
            {resource.title}
          </Link>
        </div>
        <p className="mt-1.5 text-xs leading-5 text-slate-500">
          {resource.subject_name}
          <span aria-hidden="true" className="px-1.5">·</span>
          {resource.academic_year}
          <span aria-hidden="true" className="px-1.5">·</span>
          {resource.exam_session} session
        </p>
      </div>
      <div className="flex items-center justify-end gap-3 pl-[3.75rem] text-xs text-slate-500 sm:pl-0">
        <span>{formatResourceSize(resource.size_bytes)}</span>
        <Link
          aria-label={`View ${resource.title}`}
          className="grid min-h-11 min-w-11 place-items-center rounded-lg text-ink transition group-hover:bg-[#f0f0ee] focus-visible:bg-[#f0f0ee]"
          to={`/resources/${resource.id}`}
        >
          <ArrowRight aria-hidden="true" size={18} />
        </Link>
      </div>
    </article>
  );
}

export default function FindPage() {
  const [branchId, setBranchId] = useState(
    () => window.localStorage.getItem(BRANCH_KEY) ?? "",
  );
  const [semester, setSemester] = useState(() => {
    const stored = window.localStorage.getItem(SEMESTER_KEY);
    return stored && Number(stored) >= 1 && Number(stored) <= 8 ? stored : "5";
  });
  const [subjectId, setSubjectId] = useState(
    () => window.localStorage.getItem(SUBJECT_KEY) ?? "",
  );
  const [searchText, setSearchText] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [year, setYear] = useState("");
  const [examSession, setExamSession] = useState("");
  const [type, setType] = useState<ResourceType | "">("");

  const programmesQuery = useQuery({
    queryKey: ["programmes"],
    queryFn: api.listProgrammes,
    staleTime: Infinity,
  });
  const programmes = programmesQuery.data ?? [];
  const activeBranchId = programmes.some((programme) => programme.id === branchId)
    ? branchId
    : programmes[0]?.id ?? "";

  useEffect(() => {
    if (!activeBranchId) return;
    if (branchId !== activeBranchId) setBranchId(activeBranchId);
    window.localStorage.setItem(BRANCH_KEY, activeBranchId);
  }, [activeBranchId, branchId]);

  useEffect(() => {
    window.localStorage.setItem(SEMESTER_KEY, semester);
  }, [semester]);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearchTerm(searchText.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [searchText]);

  const subjectsQuery = useQuery({
    queryKey: ["subjects", activeBranchId, semester],
    queryFn: () => api.getSemesterSubjects(activeBranchId, Number(semester)),
    enabled: Boolean(activeBranchId),
    staleTime: Infinity,
  });
  const subjects = subjectsQuery.data ?? [];

  useEffect(() => {
    if (!subjectsQuery.data) return;
    if (subjectId && !subjects.some((subject) => subject.id === subjectId)) {
      setSubjectId("");
      window.localStorage.removeItem(SUBJECT_KEY);
    }
  }, [subjectId, subjects, subjectsQuery.data]);

  const searchQuery = useQuery({
    queryKey: [
      "resources",
      activeBranchId,
      semester,
      subjectId,
      searchTerm,
      year,
      examSession,
      type,
    ],
    enabled: Boolean(activeBranchId && subjectsQuery.data),
    queryFn: async () => {
      const selectedSubjects = subjectId
        ? subjects.filter((subject) => subject.id === subjectId)
        : subjects;
      if (selectedSubjects.length === 0) return [];

      const results = await Promise.all(
        selectedSubjects.map((subject) =>
          api.searchResources({
            subject_id: subject.id,
            q: searchTerm || undefined,
            year: year ? Number(year) : undefined,
            exam_session: examSession || undefined,
            type: type || undefined,
            limit: 50,
          }),
        ),
      );
      return results
        .flat()
        .sort(
          (left, right) =>
            right.academic_year - left.academic_year ||
            left.title.localeCompare(right.title),
        );
    },
  });

  const error = programmesQuery.error ?? subjectsQuery.error ?? searchQuery.error;
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    if (error instanceof Error) setToastMessage(error.message);
  }, [error]);

  const resources = useMemo(() => searchQuery.data ?? [], [searchQuery.data]);
  const isLoading =
    programmesQuery.isLoading ||
    subjectsQuery.isLoading ||
    (Boolean(subjectsQuery.data?.length) && searchQuery.isLoading);

  const clearFilters = () => {
    setSearchText("");
    setSearchTerm("");
    setSubjectId("");
    setYear("");
    setExamSession("");
    setType("");
    window.localStorage.removeItem(SUBJECT_KEY);
  };

  const handleBranchChange = (nextBranchId: string) => {
    setBranchId(nextBranchId);
    setSubjectId("");
    window.localStorage.setItem(BRANCH_KEY, nextBranchId);
    window.localStorage.removeItem(SUBJECT_KEY);
  };

  const handleSemesterChange = (nextSemester: string) => {
    setSemester(nextSemester);
    setSubjectId("");
    window.localStorage.setItem(SEMESTER_KEY, nextSemester);
    window.localStorage.removeItem(SUBJECT_KEY);
  };

  return (
    <section className="space-y-6">
      <PageTitle />

      <div className="rounded-[1.25rem] border border-line bg-white p-4 sm:p-6">
        <div className="mb-4">
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">
            Search and filter
          </p>
          <p className="mt-1 text-xs text-slate-600">
            Start with a title or subject, then narrow the results.
          </p>
        </div>
        <form
          className="flex flex-col gap-3 sm:flex-row sm:items-stretch"
          onSubmit={(event) => {
            event.preventDefault();
            setSearchTerm(searchText.trim());
          }}
          role="search"
        >
          <label className="relative min-w-0 flex-1">
            <span className="sr-only">Search papers and notes</span>
            <Search
              aria-hidden="true"
              className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500"
              size={19}
            />
            <input
              autoComplete="off"
              className="min-h-14 w-full rounded-xl border border-line bg-[#fafaf9] pl-12 pr-4 text-sm text-ink placeholder:text-slate-500 focus:border-[#777] focus:bg-white focus:outline-none focus:ring-2 focus:ring-black/10"
              data-testid="find-search-input"
              onChange={(event) => setSearchText(event.currentTarget.value)}
              placeholder="Try “DBMS 2023” or subject"
              type="search"
              value={searchText}
            />
          </label>
          <button
            className="min-h-14 rounded-xl bg-[#171717] px-6 text-sm font-semibold text-white transition hover:bg-[#333] focus-visible:outline-offset-2"
            type="submit"
          >
            Search catalogue
          </button>
        </form>

        <div className="mt-5 border-t border-line pt-4">
          <p className="text-xs font-semibold text-ink">Your course</p>
          <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            <SelectMenu
              label="Programme"
              onChange={handleBranchChange}
              testId="branch-select"
              value={activeBranchId}
              options={programmes.map((programme) => ({
                value: programme.id,
                label: `${programme.code} — ${programme.name}`,
              }))}
              disabled={programmes.length === 0}
            />
            <SelectMenu
              label="Semester"
              onChange={handleSemesterChange}
              testId="semester-select"
              value={semester}
              options={Array.from({ length: 8 }, (_, index) => {
                const value = String(index + 1);
                return { value, label: `Semester ${value}` };
              })}
            />
            <SelectMenu
              label="Subject"
              onChange={(value) => {
                setSubjectId(value);
                if (value) window.localStorage.setItem(SUBJECT_KEY, value);
                else window.localStorage.removeItem(SUBJECT_KEY);
              }}
              testId="subject-select"
              value={subjectId}
              options={[
                { value: "", label: "All subjects" },
                ...subjects.map((subject) => ({
                  value: subject.id,
                  label: `${subject.code} — ${subject.name}`,
                })),
              ]}
              disabled={subjects.length === 0}
            />
          </div>
        </div>

        <div className="mt-4 border-t border-line pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold text-ink">Narrow results</p>
            {(searchText || subjectId || year || examSession || type) && (
              <button
                className="min-h-9 rounded-lg px-2 text-xs font-semibold text-slate-600 underline decoration-line underline-offset-4 hover:text-ink"
                onClick={clearFilters}
                type="button"
              >
                Clear filters
              </button>
            )}
          </div>
          <div aria-label="Catalogue filters" className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3" role="group">
            <SelectMenu
              label="Year"
              onChange={setYear}
              testId="filter-year"
              value={year}
              options={[
                { value: "", label: "Any year" },
                ...YEARS.map((value) => ({
                  value: String(value),
                  label: String(value),
                })),
              ]}
            />
            <SelectMenu
              label="Exam session"
              onChange={setExamSession}
              testId="filter-exam-session"
              value={examSession}
              options={[
                { value: "", label: "Any session" },
                ...EXAM_SESSIONS.map((value) => ({ value, label: value })),
              ]}
            />
            <SelectMenu
              label="Type"
              onChange={setType}
              testId="filter-type"
              value={type}
              options={[
                { value: "", label: "Papers and notes" },
                { value: "pyq", label: "Question papers" },
                { value: "notes", label: "Notes" },
              ]}
            />
          </div>
        </div>
      </div>

      <section
        aria-labelledby="results-heading"
        className="overflow-hidden rounded-[1.25rem] border border-line bg-white"
      >
        <header className="flex flex-col justify-between gap-2 border-b border-line bg-white px-4 py-4 sm:flex-row sm:items-center sm:px-6">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-ink" id="results-heading">
              Papers and notes
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {searchQuery.isSuccess
                ? `${resources.length} published item${resources.length === 1 ? "" : "s"} match these filters.`
                : "Published material from the selected programme and semester."}
            </p>
          </div>
        </header>

        {isLoading ? (
          <div className="px-4 sm:px-6"><SkeletonRows /></div>
        ) : error ? (
          <div className="px-4 py-10 text-center sm:px-6">
            <p className="text-sm font-semibold text-ink">Couldn’t load papers.</p>
            <p className="mt-2 text-sm text-slate-600">
              {error instanceof Error
                ? error.message
                : "Please try again."}
            </p>
            <button
              className="mt-4 min-h-11 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white"
              onClick={() => {
                if (programmesQuery.isError) void programmesQuery.refetch();
                else if (subjectsQuery.isError) void subjectsQuery.refetch();
                else void searchQuery.refetch();
              }}
              type="button"
            >
              Try again
            </button>
          </div>
        ) : resources.length === 0 ? (
          <div className="px-4 py-12 text-center sm:px-6">
            <p className="text-base font-semibold text-ink">
              No papers match. Clear filters or browse by subject.
            </p>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">
              Try a different year or exam session, or show all subjects in this programme.
            </p>
            <button
              className="mt-4 min-h-11 rounded-xl border border-line px-4 text-sm font-semibold text-ink hover:bg-[#f0f0ee]"
              onClick={clearFilters}
              type="button"
            >
              Browse by subject
            </button>
          </div>
        ) : (
          <div className="divide-y divide-line px-4 sm:px-6">
            {resources.map((resource) => (
              <ResultRow key={resource.id} resource={resource} />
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
  );
}
