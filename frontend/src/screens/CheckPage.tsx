import { useEffect, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  CircleHelp,
  Download,
  FileText,
  Plus,
  Upload,
  WandSparkles,
  X,
  XCircle,
} from "lucide-react";
import { Link, useOutletContext } from "react-router-dom";
import { api, USE_MOCK } from "../api/client";
import type {
  CheckRun,
  CheckStatus,
  FixResult,
  Me,
  Profile,
  Project,
  Revision,
} from "../api/types";
import { ErrorToast } from "../components/ErrorToast";
import type { AppShellOutletContext } from "../components/AppShell";
import { SelectMenu } from "../components/SelectMenu";
import { formatResourceSize } from "../components/ResourceMetadata";

const GUEST_BANNER_KEY = "anvay.check-guest-banner-dismissed";

interface FormatGuide {
  id: string;
  title: string;
  summary: string;
  description: string;
  steps: string[];
}

interface CompletedCheck {
  project: Project;
  revision: Revision;
  checkRun: CheckRun;
  originalFile: File;
}

const statusDetails: Record<
  CheckStatus,
  { label: string; Icon: typeof CheckCircle2; explanation: string }
> = {
  pass: {
    label: "Meets format rule",
    Icon: CheckCircle2,
    explanation: "This format rule passed.",
  },
  fail: {
    label: "Needs a change",
    Icon: XCircle,
    explanation: "This format rule did not pass.",
  },
  cannot_check: {
    label: "Cannot check",
    Icon: CircleHelp,
    explanation: "The checker could not read this reliably; review it manually.",
  },
};

function formatCase(value: "upper" | "title" | "sentence"): string {
  if (value === "upper") return "uppercase";
  if (value === "title") return "title case";
  return "sentence case";
}

function formatGuideItems(profile?: Profile): FormatGuide[] {
  if (!profile) return [];

  const { page, body, headings, page_numbers, toc, captions } = profile.rules;
  const margins = page.margins_cm;
  const headingLevels = Object.entries(headings.levels)
    .map(
      ([level, settings]) =>
        `Heading ${level}: ${settings.size_pt} pt, ${settings.bold ? "bold" : "regular"}, ${formatCase(settings.case)}.`,
    )
    .join(" ");
  const pageNumberPosition = page_numbers.position
    .split("_")
    .map((part) => part[0].toUpperCase() + part.slice(1))
    .join(", ");

  return [
    {
      id: "page-layout",
      title: "Page size and margins",
      summary: `${page.size} paper · top ${margins.top} cm · right ${margins.right} cm · bottom ${margins.bottom} cm · left ${margins.left} cm`,
      description:
        "Page size and margins set the usable area for every page. Keep them consistent instead of aligning content with spaces.",
      steps: [
        `In Word, open Layout → Size and select ${page.size}.`,
        `Open Layout → Margins → Custom Margins and enter top ${margins.top} cm, right ${margins.right} cm, bottom ${margins.bottom} cm, and left ${margins.left} cm.`,
      ],
    },
    {
      id: "body-text",
      title: "Body font and spacing",
      summary: `${body.font} · ${body.size_pt} pt · ${body.line_spacing} line spacing · ${body.space_after_pt} pt after paragraphs`,
      description:
        "These settings control the appearance and breathing room of normal paragraphs throughout the report.",
      steps: [
        `Select the Normal style and set its font to ${body.font} at ${body.size_pt} pt.`,
        `In Paragraph settings, use ${body.line_spacing} line spacing and ${body.space_after_pt} pt after each paragraph.`,
      ],
    },
    {
      id: "headings",
      title: "Heading styles and numbering",
      summary: `${headings.numbering} numbering · consistent levels and formatting`,
      description:
        "Use Word’s built-in heading styles so chapters stay consistent and the table of contents can be updated.",
      steps: [
        `Apply Heading 1, Heading 2, or Heading 3 styles instead of formatting headings manually. ${headingLevels}`,
        `Use ${headings.numbering} numbering for numbered headings, and keep each level in the same order.`,
      ],
    },
    {
      id: "page-numbers-sections",
      title: "Page numbers and required sections",
      summary: `${page_numbers.required ? `Page numbers · ${pageNumberPosition}` : "Page numbers are optional"} · ${profile.required_sections.length} required sections`,
      description:
        "Page numbers help readers refer to specific content. Required sections should appear in the report in the profile’s listed order.",
      steps: [
        ...(page_numbers.required
          ? [`Insert page numbers in the ${pageNumberPosition.toLowerCase()}.`]
          : ["Add page numbers if your department requires them."]),
        `Include these sections: ${profile.required_sections.join(", ")}.`,
      ],
    },
    {
      id: "contents-captions",
      title: "Table of contents and captions",
      summary: `${toc.required ? "Table of contents required" : "Table of contents optional"} · figure and table captions`,
      description:
        "A generated table of contents can be refreshed when pages move. Captions should follow the department’s pattern.",
      steps: [
        ...(toc.required
          ? [
              `Insert a table of contents${toc.as_field ? " as an updatable Word field" : ""}, then update it before submission.`,
            ]
          : ["Update the table of contents before submission if included."]),
        `Use “${captions.figure}” for figures and “${captions.table}” for tables.`,
      ],
    },
  ];
}

function RuleStatus({ status }: { status: CheckStatus }) {
  const { label, Icon, explanation } = statusDetails[status];

  return (
    <span
      aria-label={`${label}. ${explanation}`}
      className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink"
      data-status={status}
      title={explanation}
    >
      <Icon aria-hidden="true" size={15} strokeWidth={1.8} />
      {label}
    </span>
  );
}

function RuleRows({ checkRun }: { checkRun: CheckRun }) {
  return (
    <div className="divide-y divide-[#e8e8e5]">
      {checkRun.results.map((result) => (
        <article
          className="grid gap-2 py-4 sm:grid-cols-[minmax(0,0.8fr)_minmax(9rem,0.7fr)_minmax(0,2fr)] sm:items-start sm:gap-4"
          data-status={result.status}
          data-testid={`rule-row-${result.rule_id}`}
          key={result.rule_id}
        >
          <div>
            <h3 className="text-sm font-semibold text-ink">{result.name}</h3>
            <p className="mt-1 text-xs text-slate-500">{result.rule_id}</p>
          </div>
          <RuleStatus status={result.status} />
          <div className="min-w-0">
            {result.location_ref && (
              <p className="text-xs font-medium text-slate-600">
                Location: {result.location_ref}
              </p>
            )}
            <p className="mt-1 text-sm leading-6 text-slate-600">
              {result.detail}
            </p>
            {result.fixable && result.status === "fail" && (
              <p className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-slate-600">
                <WandSparkles aria-hidden="true" size={14} />
                Safe fix available
                <span className="sr-only">
                  A safe fix changes formatting only and does not edit your text.
                </span>
              </p>
            )}
          </div>
        </article>
      ))}
    </div>
  );
}

function SummaryCounts({ checkRun }: { checkRun: CheckRun }) {
  const counts = [
    { label: "Pass", value: checkRun.summary.pass },
    { label: "Need a change", value: checkRun.summary.fail },
    { label: "Cannot check", value: checkRun.summary.cannot_check },
  ];

  return (
    <div
      aria-label="Check summary"
      className="grid grid-cols-3 divide-x divide-[#d8d8d5] border-y border-[#d8d8d5]"
    >
      {counts.map((count) => (
        <div className="px-3 py-4 sm:px-5" key={count.label}>
          <p className="text-2xl font-semibold tracking-tight text-ink">
            {count.value}
          </p>
          <p className="mt-1 text-xs font-medium text-slate-600">
            {count.label}
          </p>
          {count.label === "Cannot check" && (
            <p className="mt-1 text-[11px] leading-4 text-slate-500">
              Needs a manual review.
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

function CheckMetricTile({
  label,
  value,
  detail,
  tone,
  Icon,
}: {
  label: string;
  value: string;
  detail: string;
  tone: "dark" | "light" | "mid";
  Icon: typeof CheckCircle2;
}) {
  const isDark = tone === "dark";
  const toneClass = isDark
    ? "bg-[#151515] text-white"
    : tone === "mid"
      ? "bg-[#dededb] text-[#171717]"
      : "bg-white text-[#171717]";

  return (
    <article
      className={`min-h-32 rounded-[1.4rem] p-4 transition-transform duration-200 hover:-translate-y-0.5 sm:min-h-36 sm:p-5 ${toneClass}`}
    >
      <div className="flex items-center justify-between gap-2 text-xs font-medium">
        <p className="min-w-0 flex-1 truncate">{label}</p>
        <Icon
          aria-hidden="true"
          className={`shrink-0 ${isDark ? "text-white/60" : "text-slate-500"}`}
          size={15}
          strokeWidth={1.8}
        />
      </div>
      <p className="mt-4 truncate text-xl font-semibold tracking-tight tabular-nums sm:text-[1.8rem]">
        {value}
      </p>
      <div
        className={`mt-4 min-h-8 line-clamp-2 border-t border-dashed pt-2 text-xs leading-4 ${
          isDark ? "border-white/30 text-white/65" : "border-black/15 text-slate-600"
        }`}
      >
        {detail}
      </div>
    </article>
  );
}

function ReadinessGauge({ checkRun }: { checkRun: CheckRun | null }) {
  const total = checkRun?.results.length ?? 0;
  const passed = checkRun?.summary.pass ?? 0;
  const score = total > 0 ? Math.round((passed / total) * 100) : null;

  return (
    <div className="relative mx-auto w-full max-w-[16rem]">
      <svg
        aria-label={
          score === null
            ? "Format readiness has not been measured"
            : `${score}% of format rules passed`
        }
        className="w-full overflow-visible"
        role="img"
        viewBox="0 0 200 125"
      >
        <path
          d="M20 105 A80 80 0 0 1 180 105"
          fill="none"
          stroke="#383838"
          strokeWidth="13"
          strokeLinecap="round"
        />
        {score !== null && (
          <path
            d="M20 105 A80 80 0 0 1 180 105"
            fill="none"
            pathLength="100"
            stroke="#efefed"
            strokeDasharray={`${score} 100`}
            strokeWidth="13"
            strokeLinecap="round"
          />
        )}
        {Array.from({ length: 25 }, (_, index) => {
          const angle = Math.PI + (Math.PI * index) / 24;
          const inner = 92;
          const outer = index % 4 === 0 ? 102 : 98;
          return (
            <line
              key={index}
              x1={100 + Math.cos(angle) * inner}
              x2={100 + Math.cos(angle) * outer}
              y1={105 + Math.sin(angle) * inner}
              y2={105 + Math.sin(angle) * outer}
              stroke="#aaa"
              strokeWidth="2"
            />
          );
        })}
        <text
          fill="white"
          fontSize="27"
          fontWeight="700"
          textAnchor="middle"
          x="100"
          y="91"
        >
          {score === null ? "—" : score}
        </text>
        <text
          fill="#aaa"
          fontSize="9"
          fontWeight="600"
          textAnchor="middle"
          x="100"
          y="110"
        >
          {score === null ? "awaiting first check" : `${passed} of ${total} rules pass`}
        </text>
      </svg>
    </div>
  );
}

export default function CheckPage({ user }: { user: Me }) {
  const { dark } = useOutletContext<AppShellOutletContext>();
  const profilesQuery = useQuery({
    queryKey: ["report-profiles"],
    queryFn: api.listProfiles,
    staleTime: Infinity,
  });
  const profiles = profilesQuery.data ?? [];
  const [profileId, setProfileId] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [validationMessage, setValidationMessage] = useState<string | null>(null);
  const [checkResult, setCheckResult] = useState<CompletedCheck | null>(null);
  const [fixResult, setFixResult] = useState<FixResult | null>(null);
  const [isRunningCheck, setIsRunningCheck] = useState(false);
  const [isApplyingFix, setIsApplyingFix] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [expandedGuideId, setExpandedGuideId] = useState<string | null>(null);
  const [guestBannerVisible, setGuestBannerVisible] = useState(
    () => window.localStorage.getItem(GUEST_BANNER_KEY) !== "dismissed",
  );

  useEffect(() => {
    if (!profiles.length || profiles.some((profile) => profile.id === profileId)) {
      return;
    }
    setProfileId((profiles.find((profile) => profile.is_active) ?? profiles[0]).id);
  }, [profileId, profiles]);

  useEffect(() => {
    if (profilesQuery.error instanceof Error) {
      setToastMessage(profilesQuery.error.message);
    }
  }, [profilesQuery.error]);

  const acceptFile = (file?: File) => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".docx")) {
      setSelectedFile(null);
      setValidationMessage("Choose a Word document with a .docx extension.");
      setCheckResult(null);
      setFixResult(null);
      return;
    }
    setSelectedFile(file);
    setValidationMessage(null);
    setCheckResult(null);
    setFixResult(null);
  };

  const handleRunCheck = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedFile) {
      setValidationMessage("Choose a .docx report to continue.");
      return;
    }
    if (!profileId) {
      setValidationMessage("Choose a report profile to continue.");
      return;
    }

    setIsRunningCheck(true);
    setToastMessage(null);
    setValidationMessage(null);
    setFixResult(null);
    try {
      const project = await api.createProject({
        title: selectedFile.name.replace(/\.docx$/i, "").trim() || "Untitled report",
        profile_id: profileId,
      });
      const uploaded = await api.uploadRevision(project.id, selectedFile);
      setCheckResult({
        project,
        revision: uploaded.revision,
        checkRun: uploaded.check_run,
        originalFile: selectedFile,
      });
    } catch (error) {
      setToastMessage(
        error instanceof Error
          ? error.message
          : "The report could not be checked. Try again.",
      );
    } finally {
      setIsRunningCheck(false);
    }
  };

  const handleFix = async () => {
    if (!checkResult) return;
    setIsApplyingFix(true);
    setToastMessage(null);
    try {
      const result = await api.fixRevision(checkResult.revision.id);
      setFixResult(result);
      if (!result.text_unchanged) {
        setToastMessage(
          "The fixed copy could not be verified as text-safe. Do not download it.",
        );
      }
    } catch (error) {
      setToastMessage(
        error instanceof Error
          ? error.message
          : "Safe fixes could not be applied. Try again.",
      );
    } finally {
      setIsApplyingFix(false);
    }
  };

  const downloadOriginal = () => {
    if (!checkResult) return;
    const url = URL.createObjectURL(checkResult.originalFile);
    const link = document.createElement("a");
    link.href = url;
    link.download = checkResult.originalFile.name;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const dismissGuestBanner = () => {
    window.localStorage.setItem(GUEST_BANNER_KEY, "dismissed");
    setGuestBannerVisible(false);
  };

  const hasFixableIssues =
    checkResult?.checkRun.results.some(
      (result) => result.status === "fail" && result.fixable,
    ) ?? false;
  const selectedProfile = profiles.find((profile) => profile.id === profileId);
  const formatGuides = formatGuideItems(selectedProfile);
  const checkMetrics = checkResult
    ? [
        {
          label: "Rules passing",
          value: String(checkResult.checkRun.summary.pass),
          detail: `Of ${checkResult.checkRun.results.length} rules checked`,
          tone: "dark" as const,
          Icon: CheckCircle2,
        },
        {
          label: "Need a change",
          value: String(checkResult.checkRun.summary.fail),
          detail: "Formatting needs attention",
          tone: "light" as const,
          Icon: XCircle,
        },
        {
          label: "Manual review",
          value: String(checkResult.checkRun.summary.cannot_check),
          detail: "Could not be checked automatically",
          tone: "mid" as const,
          Icon: CircleHelp,
        },
        {
          label: "Safe fixes",
          value: String(
            checkResult.checkRun.results.filter(
              (result) => result.status === "fail" && result.fixable,
            ).length,
          ),
          detail: "Formatting-only changes available",
          tone: "mid" as const,
          Icon: WandSparkles,
        },
      ]
    : [
        {
          label: "Format areas",
          value: String(formatGuides.length),
          detail: "In the selected report profile",
          tone: "dark" as const,
          Icon: FileText,
        },
        {
          label: "Report profile",
          value: selectedProfile ? `V${selectedProfile.version}` : "—",
          detail: selectedProfile ? "Selected report standard" : "Loading profile",
          tone: "light" as const,
          Icon: CircleHelp,
        },
        {
          label: "Report file",
          value: selectedFile ? "Ready" : "Needed",
          detail: selectedFile?.name ?? "Choose a DOCX report",
          tone: "mid" as const,
          Icon: Upload,
        },
        {
          label: "Check status",
          value: isRunningCheck ? "Working" : "Not run",
          detail: isRunningCheck
            ? "Checking the selected profile"
            : selectedFile
              ? "Ready when you are"
              : "Upload a report to begin",
          tone: "mid" as const,
          Icon: CheckCircle2,
        },
      ];

  return (
    <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
      <div className="dashboard-width-container space-y-5">
        <section className="space-y-5">
          <header className="space-y-4">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
              <div>
                <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">
                  Your study workspace
                </p>
                <h1 className="mt-1 text-3xl font-semibold tracking-tight">
                  Check
                </h1>
              </div>
              <p className="text-xs text-slate-500">
                {formatGuides.length} format areas
                {USE_MOCK ? " · demo data" : ""}
              </p>
            </div>
            <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[#d8d8d5] pb-4">
              <p className="text-sm text-slate-600">
                Find and fix report formatting issues before sharing with your guide.
              </p>
            </div>
          </header>

      <div className="dashboard-kpi-grid">
        {checkMetrics.map((metric) => (
          <CheckMetricTile key={metric.label} {...metric} />
        ))}
      </div>

      <section
        aria-labelledby="readiness-title"
        className="grid gap-4 rounded-[1.6rem] bg-[#151515] p-5 text-white sm:grid-cols-2 sm:items-center sm:p-7"
      >
        <h2
          className="text-sm font-semibold sm:col-span-2"
          id="readiness-title"
        >
          Format readiness
        </h2>
        <ReadinessGauge checkRun={checkResult?.checkRun ?? null} />
        <div className="max-w-md">
          <p className="text-sm font-semibold">
            {checkResult
              ? `${checkResult.checkRun.summary.pass} of ${checkResult.checkRun.results.length} rules pass`
              : isRunningCheck
                ? "Checking your report"
                : "Ready for your report"}
          </p>
          <p className="mt-2 text-xs leading-5 text-white/65">
            {checkResult
              ? `${checkResult.checkRun.summary.fail} need a change; ${checkResult.checkRun.summary.cannot_check} need manual review.`
              : "Upload a DOCX to check it against the selected report profile. Your original stays untouched."}
          </p>
          <a
            className="mt-4 inline-flex min-h-10 items-center gap-2 text-xs font-semibold underline underline-offset-4 hover:text-white/70"
            href={checkResult ? "#check-results-heading" : "#check-upload-area"}
          >
            {checkResult ? "Review rule results" : "Go to report upload"}
            <ArrowRight aria-hidden="true" size={14} />
          </a>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.1fr)_minmax(18rem,0.9fr)]">
        <form
          id="check-upload-area"
          className="flex h-full flex-col rounded-[1.5rem] bg-white p-4 sm:p-6"
          onSubmit={handleRunCheck}
        >
          <div className="flex items-start gap-3">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[#f3f3f1] text-ink">
              <FileText aria-hidden="true" size={19} strokeWidth={1.8} />
            </span>
            <div>
              <h2 className="text-base font-semibold text-ink">
                Start a format check
              </h2>
              <p className="mt-1 text-sm leading-5 text-slate-600">
                Upload a DOCX and choose the report profile to check.
              </p>
            </div>
          </div>

          {user.status === "guest" && guestBannerVisible && (
            <aside
              className="mt-4 flex items-center justify-between gap-3 rounded-xl bg-[#f3f3f1] px-3 py-1.5"
              data-testid="guest-banner"
            >
              <p className="text-xs leading-5 text-slate-700">
                You’re using ANVAY as a guest.{" "}
                <Link
                  className="font-semibold text-ink underline underline-offset-4"
                  to="/register"
                >
                  Create an account
                </Link>{" "}
                to keep your report work.
              </p>
              <button
                aria-label="Dismiss guest message"
                className="grid min-h-11 min-w-11 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-white/70"
                onClick={dismissGuestBanner}
                type="button"
              >
                <X aria-hidden="true" size={17} />
              </button>
            </aside>
          )}

          <label
            className={`mt-5 flex min-h-40 cursor-pointer flex-col items-center justify-center rounded-[1.25rem] px-4 py-5 text-center transition-colors duration-200 motion-reduce:transition-none ${
              isDragging
                ? "bg-[#dededb]"
                : "bg-[#f3f3f1] hover:bg-[#dededb]"
            }`}
            htmlFor="check-upload-input"
            onDragLeave={() => setIsDragging(false)}
            onDragOver={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDrop={(event) => {
              event.preventDefault();
              setIsDragging(false);
              acceptFile(event.dataTransfer.files[0]);
            }}
          >
            <input
              accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="sr-only"
              data-testid="check-upload-input"
              id="check-upload-input"
              onChange={(event) => {
                acceptFile(event.currentTarget.files?.[0]);
                event.currentTarget.value = "";
              }}
              type="file"
            />
            {selectedFile ? (
              <>
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-white text-ink">
                  <FileText aria-hidden="true" size={19} />
                </span>
                <span className="mt-2 max-w-full truncate text-sm font-semibold text-ink">
                  {selectedFile.name}
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  {formatResourceSize(selectedFile.size)} · Click to replace
                </span>
              </>
            ) : (
              <>
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-white text-ink">
                  <Upload aria-hidden="true" size={19} strokeWidth={1.8} />
                </span>
                <span className="mt-2 text-sm font-semibold text-ink">
                  Choose a DOCX report
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  Drag and drop it here, or browse your files
                </span>
                <span className="mt-4 inline-flex min-h-9 items-center rounded-lg bg-[#171717] px-4 text-xs font-semibold text-white">
                  Choose file
                </span>
              </>
            )}
          </label>

          {validationMessage && (
            <p className="mt-2 text-sm text-ink" role="alert">
              {validationMessage}
            </p>
          )}

          <div className="mt-5 rounded-xl bg-[#f3f3f1] p-3">
            {profilesQuery.isLoading ? (
              <div
                aria-label="Loading report profiles"
                className="h-11 animate-pulse rounded-xl bg-white"
                role="status"
              />
            ) : profiles.length > 0 ? (
              <SelectMenu
                label="Report profile"
                onChange={setProfileId}
                options={profiles.map((profile: Profile) => ({
                  value: profile.id,
                  label: `${profile.name} · Version ${profile.version}`,
                }))}
                testId="profile-select"
                value={profileId}
              />
            ) : (
              <p className="text-sm text-slate-600" role="alert">
                No report profiles are available.
              </p>
            )}
            <p className="mt-2 px-1 text-xs leading-5 text-slate-500">
              The selected version determines which format rules are checked.
            </p>
          </div>

          <button
            className="mt-5 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#171717] px-5 text-sm font-semibold text-white transition-colors hover:bg-[#333] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto sm:self-start"
            data-testid="run-check-button"
            disabled={!selectedFile || !profileId || isRunningCheck}
            type="submit"
          >
            {isRunningCheck ? "Checking report…" : "Run format check"}
          </button>

          <section
            aria-labelledby="check-workflow-heading"
            className="mt-6 flex flex-1 flex-col border-t border-dashed border-[#d8d8d5] pt-4"
            data-testid="check-workflow"
          >
            <h3
              className="text-sm font-semibold text-ink"
              id="check-workflow-heading"
            >
              How the check works
            </h3>
            <ol className="mt-3 grid flex-1 gap-2 sm:grid-cols-3 sm:gap-3">
              {[
                {
                  title: "Choose a standard",
                  detail: "Select the report profile and version to check against.",
                },
                {
                  title: "Review the rules",
                  detail: "See what passed, what needs a change, and what needs manual review.",
                },
                {
                  title: "Keep your original",
                  detail: "Safe fixes create a separate revision; your uploaded file stays untouched.",
                },
              ].map((step, index) => (
                <li
                  className="flex gap-3 rounded-xl bg-[#f3f3f1] p-3 sm:flex-col"
                  key={step.title}
                >
                  <span className="shrink-0 font-mono text-[11px] text-slate-500">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div>
                    <p className="text-xs font-semibold text-ink">{step.title}</p>
                    <p className="mt-1 text-xs leading-5 text-slate-600">
                      {step.detail}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </form>

        <aside className="rounded-[1.5rem] bg-white p-4 sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-ink">
                Explore the format rules
              </h2>
              <p className="mt-1 text-sm leading-6 text-slate-600">
                Choose an area to see what the profile expects and how to set it.
              </p>
            </div>
            <span className="shrink-0 pt-1 text-xs text-slate-500">
              5 areas · 10 rules
            </span>
          </div>

          {formatGuides.length > 0 ? (
            <div className="mt-4 divide-y divide-[#e8e8e5] border-y border-[#d8d8d5]">
              {formatGuides.map((guide) => {
                const isExpanded = expandedGuideId === guide.id;
                const detailsId = `format-guide-${guide.id}`;
                return (
                  <div key={guide.id}>
                    <button
                      aria-controls={detailsId}
                      aria-expanded={isExpanded}
                      className="group flex min-h-20 w-full items-center gap-4 px-2 py-4 text-left focus-visible:outline-offset-[-2px]"
                      data-testid={`format-guide-${guide.id}-button`}
                      onClick={() =>
                        setExpandedGuideId(isExpanded ? null : guide.id)
                      }
                      type="button"
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-semibold text-ink sm:text-base">
                          {guide.title}
                        </span>
                        <span className="mt-1 block text-xs leading-5 text-slate-500">
                          {guide.summary}
                        </span>
                      </span>
                      <span className="grid h-8 w-8 shrink-0 place-items-center text-slate-500">
                        <Plus
                          aria-hidden="true"
                          size={16}
                          strokeWidth={1.7}
                        />
                      </span>
                    </button>
                    <div
                      aria-hidden={!isExpanded}
                      className={`grid transition-[grid-template-rows,opacity] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] motion-reduce:transition-none ${
                        isExpanded
                          ? "grid-rows-[1fr] opacity-100"
                          : "grid-rows-[0fr] opacity-0"
                      }`}
                      id={detailsId}
                    >
                      <div className="min-h-0 overflow-hidden">
                        <div
                          className={`px-2 pb-5 pr-14 text-sm leading-6 text-slate-600 transition-transform duration-300 ease-out motion-reduce:transition-none ${
                            isExpanded ? "translate-y-0" : "-translate-y-1"
                          }`}
                        >
                          <p>{guide.description}</p>
                          <ol className="mt-2 list-decimal space-y-1 pl-4 marker:text-slate-400">
                            {guide.steps.map((step) => (
                              <li key={step}>{step}</li>
                            ))}
                          </ol>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="mt-4 border-y border-[#d8d8d5] py-4 text-sm text-slate-600">
              Choose a report profile to see its format requirements.
            </p>
          )}

          <p className="mt-4 flex items-start gap-2 rounded-xl bg-[#f3f3f1] px-3 py-3 text-sm leading-6 text-slate-600">
            <AlertCircle
              aria-hidden="true"
              className="mt-0.5 shrink-0 text-ink"
              size={16}
            />
            A passing check is advisory, not guide approval.
          </p>
        </aside>
      </div>

      {checkResult && (
        <section
          aria-labelledby="check-results-heading"
          aria-live="polite"
          className="space-y-4"
        >
          <div className="rounded-[1.5rem] bg-white p-4 sm:p-6">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div>
                <p className="text-xs font-medium text-slate-500">
                  {checkResult.project.title} · Revision {checkResult.revision.number}
                </p>
                <h2
                  className="mt-1 text-lg font-semibold tracking-tight text-ink"
                  id="check-results-heading"
                >
                  Format check results
                </h2>
                <p className="mt-1 text-sm text-slate-600">
                  {checkResult.project.profile_name} · Version{" "}
                  {checkResult.checkRun.profile_version}
                </p>
              </div>
              <button
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-[#d8d8d5] px-3 text-sm font-semibold text-ink transition hover:bg-[#f3f3f1]"
                data-testid="download-original-button"
                onClick={downloadOriginal}
                type="button"
              >
                <Download aria-hidden="true" size={16} />
                Download original
              </button>
            </div>

            <div className="mt-5">
              <SummaryCounts checkRun={checkResult.checkRun} />
            </div>
            {checkResult.checkRun.warnings.map((warning) => (
              <p
                className="mt-4 border-l-2 border-[#d8d8d5] pl-3 text-sm leading-6 text-slate-600"
                key={warning}
              >
                {warning}
              </p>
            ))}
            <p className="mt-4 text-sm leading-6 text-slate-600">
              A passing check is advisory, not guide approval.
            </p>
          </div>

          <div className="rounded-[1.5rem] bg-white px-4 sm:px-6">
            <div className="border-b border-[#d8d8d5] py-4">
              <h2 className="text-base font-semibold text-ink">Rules</h2>
              <p className="mt-1 text-xs text-slate-500">
                “Cannot check” means the document needs a manual review for that rule.
              </p>
            </div>
            <RuleRows checkRun={checkResult.checkRun} />
          </div>

          {hasFixableIssues && !fixResult && (
            <div className="flex flex-col justify-between gap-3 rounded-[1.5rem] bg-[#dededb] p-4 sm:flex-row sm:items-center sm:px-6">
              <p className="text-sm leading-6 text-slate-600">
                Safe fixes adjust formatting only. Your report text is not changed.
              </p>
              <button
                className="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white transition hover:bg-[#333] disabled:opacity-50"
                data-testid="fix-button"
                disabled={isApplyingFix}
                onClick={() => void handleFix()}
                type="button"
              >
                <WandSparkles aria-hidden="true" size={16} />
                {isApplyingFix ? "Applying safe fixes…" : "Fix safe issues"}
              </button>
            </div>
          )}
        </section>
      )}

      {fixResult && checkResult && (
        <>
          <section
            aria-labelledby="fix-result-heading"
            className="rounded-[1.5rem] bg-white p-4 sm:p-6"
          >
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div>
                <h2
                  className="text-base font-semibold text-ink"
                  id="fix-result-heading"
                >
                  Safe fix results
                </h2>
                <p className="mt-1 text-sm leading-6 text-slate-600">
                  Revision {fixResult.revision.number} is a separate copy. Your original stays unchanged.
                </p>
              </div>
              {fixResult.text_unchanged &&
                (USE_MOCK ? (
                  <button
                    className="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg border border-[#d8d8d5] px-3 text-sm font-semibold text-ink disabled:cursor-not-allowed disabled:opacity-60"
                    data-testid="download-fixed-button"
                    disabled
                    title="The mock service does not generate DOCX files."
                    type="button"
                  >
                    <Download aria-hidden="true" size={16} />
                    Download fixed report
                  </button>
                ) : (
                  <a
                    className="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg border border-[#d8d8d5] px-3 text-sm font-semibold text-ink hover:bg-[#f3f3f1]"
                    data-testid="download-fixed-button"
                    download
                    href={api.getRevisionFileUrl(fixResult.revision.id)}
                  >
                    <Download aria-hidden="true" size={16} />
                    Download fixed report
                  </a>
                ))}
            </div>

            {fixResult.text_unchanged ? (
              <p className="mt-4 text-sm font-medium text-ink">
                Your text was not changed.
              </p>
            ) : (
              <p className="mt-4 text-sm font-medium text-ink" role="alert">
                The fixed copy could not be verified as text-safe. Do not download it.
              </p>
            )}

            {fixResult.applied.length > 0 && (
              <div className="mt-5">
                <h3 className="text-sm font-semibold text-ink">Changes applied</h3>
                <ul
                  className="mt-2 divide-y divide-[#d8d8d5] border-y border-[#d8d8d5]"
                  data-testid="before-after-list"
                >
                  {fixResult.applied.map((change) => (
                    <li
                      className="grid gap-2 py-3 sm:grid-cols-[minmax(8rem,0.7fr)_minmax(0,2fr)] sm:gap-4"
                      key={change.rule_id}
                    >
                      <p className="text-sm font-medium text-ink">
                        {change.rule_id}
                      </p>
                      <div className="text-sm leading-6 text-slate-600">
                        <p>{change.change}</p>
                        <p className="mt-1 text-xs">
                          Before: {change.before}
                        </p>
                        <p className="text-xs">After: {change.after}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {fixResult.skipped.length > 0 && (
              <div className="mt-5">
                <h3 className="text-sm font-semibold text-ink">
                  Needs a manual change
                </h3>
                <ul className="mt-2 divide-y divide-[#d8d8d5] border-y border-[#d8d8d5]">
                  {fixResult.skipped.map((item) => (
                    <li
                      className="flex gap-3 py-3 text-sm text-slate-600"
                      key={item.rule_id}
                    >
                      <span className="font-medium text-ink">{item.rule_id}</span>
                      <span>{item.reason}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {USE_MOCK && fixResult.text_unchanged && (
              <p className="mt-3 text-xs leading-5 text-slate-500">
                This demo records the fixed revision but does not generate DOCX files.
                The original report remains downloadable above.
              </p>
            )}
          </section>

          <section
            aria-labelledby="revision-compare-heading"
            className="rounded-[1.5rem] bg-white px-4 sm:px-6"
            data-testid="revision-compare"
          >
            <div className="border-b border-[#d8d8d5] py-4">
              <h2
                className="text-base font-semibold text-ink"
                id="revision-compare-heading"
              >
                Revision comparison
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Rule results before and after the safe fixes.
              </p>
            </div>
            <div className="grid grid-cols-[minmax(0,1fr)_minmax(5.5rem,0.75fr)_minmax(5.5rem,0.75fr)] gap-2 border-b border-[#d8d8d5] py-3 text-xs font-semibold text-slate-600 sm:gap-4">
              <span>Rule</span>
              <span>Revision {checkResult.revision.number}</span>
              <span>Revision {fixResult.revision.number}</span>
            </div>
            <div className="divide-y divide-[#e8e8e5]">
              {checkResult.checkRun.results.map((original) => {
                const updated = fixResult.check_run.results.find(
                  (result) => result.rule_id === original.rule_id,
                );
                if (!updated) return null;
                return (
                  <div
                    className="grid grid-cols-[minmax(0,1fr)_minmax(5.5rem,0.75fr)_minmax(5.5rem,0.75fr)] gap-2 py-3 sm:gap-4"
                    key={original.rule_id}
                  >
                    <span className="text-sm font-medium text-ink">
                      {original.rule_id} · {original.name}
                    </span>
                    <RuleStatus status={original.status} />
                    <RuleStatus status={updated.status} />
                  </div>
                );
              })}
            </div>
          </section>
        </>
      )}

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
