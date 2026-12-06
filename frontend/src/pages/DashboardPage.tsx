import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Clock3,
  Download,
  FileText,
  FileUp,
  Flag,
  Info,
  LayoutDashboard,
  ListChecks,
  LockKeyhole,
  MessageSquare,
  Moon,
  MoreHorizontal,
  Search,
  Settings,
  ShieldCheck,
  Upload,
  Wrench,
  X,
} from "lucide-react";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import type { AppShellOutletContext } from "../components/AppShell";

type Scope = "all" | "final" | "mini";
type Year = 2025 | 2026;
type ViewId =
  | "dashboard"
  | "revisions"
  | "products"
  | "customers"
  | "feedback"
  | "messages"
  | "email"
  | "analytics"
  | "automations"
  | "integrations"
  | "workspace"
  | "settings"
  | "help";
type RevStatus = "uploaded" | "checked" | "fixed" | "shared" | "reviewed";
type RuleStatus = "pass" | "fail" | "cannot_check";
type Source = "upload" | "fix";

interface RuleLine {
  code: string;
  name: string;
  status: RuleStatus;
  detail: string;
}

interface RevEvent {
  text: string;
  by: string;
  minutes: number;
}

interface Revision {
  id: string;
  project: string;
  projectCode: "F" | "M";
  profile: string;
  source: Source;
  status: RevStatus;
  placed: number;
  rules: RuleLine[];
  guide: string;
  history: RevEvent[];
}

const YEAR = 2026;
const MONTH = 11;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const SCOPES: { id: Scope; label: string }[] = [
  { id: "all", label: "Overview" },
  { id: "final", label: "Final-year" },
  { id: "mini", label: "Mini project" },
];
const REV = {
  final: {
    cur: [2, 3, 4, 3, 5, 7, 6, 5, 7, 9, 11, 13],
    prev: [1, 2, 3, 2, 4, 5, 5, 4, 5, 6, 8, 10],
  },
  mini: {
    cur: [1, 2, 2, 3, 3, 4, 4, 3, 5, 6, 7, 9],
    prev: [1, 1, 2, 2, 3, 3, 3, 3, 4, 4, 5, 7],
  },
};
const AOV: Record<Scope, number> = { all: 2.4, final: 2.6, mini: 2.0 };
const UNIT_TARGET: Record<Scope, number> = { all: 40, final: 28, mini: 12 };
const HEAT = {
  final: [
    [0, 0, 0, 0, 1, 2, 1],
    [2, 3, 2, 3, 2, 5, 4],
    [3, 2, 4, 3, 4, 6, 5],
    [6, 5, 7, 8, 9, 10, 12],
  ],
  mini: [
    [0, 0, 0, 0, 0, 1, 0],
    [1, 1, 2, 1, 1, 2, 2],
    [1, 2, 1, 2, 2, 3, 3],
    [3, 2, 3, 4, 4, 5, 6],
  ],
};
const KPI = {
  all: {
    active: 14, activeD: 0.12, units: 31, unitsD: 0.1, conv: 0.72, convD: 0.05, score: 74, scoreD: 6,
    note: ["On track", "Your last revision fixed 4 format rules. Content comments are still yours to resolve."],
  },
  final: {
    active: 9, activeD: 0.08, units: 22, unitsD: 0.07, conv: 0.68, convD: 0.04, score: 70, scoreD: 4,
    note: ["Format mostly there", "Headings and the table of contents are the main gaps left."],
  },
  mini: {
    active: 5, activeD: 0.25, units: 9, unitsD: 0.2, conv: 0.79, convD: -0.01, score: 82, scoreD: 9,
    note: ["Close to the format", "Only captions need a manual change."],
  },
};
const EQ = [4, 7, 5, 9, 6, 10, 7, 8, 5, 9, 7, 11];
const FLOW: RevStatus[] = ["uploaded", "checked", "fixed", "shared", "reviewed"];
const STATUS_LABEL: Record<RevStatus, string> = {
  uploaded: "Uploaded",
  checked: "Checked",
  fixed: "Fixed",
  shared: "Shared",
  reviewed: "Reviewed",
};
const RULES = [
  ["R01", "Margins", "The left margin is 2.54 cm; expected 3.5 cm."],
  ["R02", "Body font", "Body text uses Calibri 11 pt; expected Times New Roman 12 pt."],
  ["R03", "Spacing", "Line spacing is 1.5, as expected."],
  ["R04", "Heading styles", "Several chapter titles use manual formatting instead of heading styles."],
  ["R05", "Heading numbering", "Could not reliably read the numbering style in one heading."],
  ["R06", "Heading format", "Chapter headings use mixed case; expected uppercase for level 1."],
  ["R07", "Page numbers", "Page numbers are missing from the footer."],
  ["R08", "Required sections", "All required sections were found."],
  ["R09", "Table of contents", "The table of contents is plain text; expected an updatable field."],
  ["R10", "Captions", "Not checked: the style chain could not be read."],
] as const;

function makeRules(statuses: RuleStatus[], notRun = false): RuleLine[] {
  return RULES.map(([code, name, detail], index) => ({
    code,
    name,
    status: statuses[index],
    detail: notRun ? "Check not run yet" : detail,
  }));
}

function makeRevision({
  id,
  project,
  projectCode,
  source,
  status,
  placed,
  statuses,
}: {
  id: string;
  project: string;
  projectCode: "F" | "M";
  source: Source;
  status: RevStatus;
  placed: number;
  statuses: RuleStatus[];
}): Revision {
  const history: RevEvent[] = [
    { text: "Revision uploaded", by: "You", minutes: placed },
  ];
  if (FLOW.indexOf(status) >= FLOW.indexOf("checked")) {
    history.push({ text: "Checked", by: "ANVAY check", minutes: Math.max(placed - 3, 1) });
  }
  if (source === "fix") {
    history.push({
      text: "Safe fixes applied (text unchanged)",
      by: "ANVAY fix",
      minutes: Math.max(placed - 6, 1),
    });
  }
  if (FLOW.indexOf(status) >= FLOW.indexOf("shared")) {
    history.push({ text: "Shared with guide", by: "You", minutes: Math.max(placed - 9, 1) });
  }
  if (status === "reviewed") {
    history.push({ text: "Guide reviewed", by: "Dr. Rao", minutes: Math.max(placed - 12, 1) });
  }
  return {
    id,
    project,
    projectCode,
    profile: `${projectCode === "F" ? "Final-year" : "Mini project"} report v1`,
    source,
    status,
    placed,
    rules: makeRules(statuses, status === "uploaded"),
    guide: FLOW.indexOf(status) >= FLOW.indexOf("shared") ? "Dr. Rao" : "Not shared yet",
    history,
  };
}

const INITIAL_REVISIONS: Revision[] = [
  makeRevision({
    id: "F-4", project: "Final-year project", projectCode: "F", source: "upload", status: "uploaded", placed: 22,
    statuses: Array(10).fill("cannot_check") as RuleStatus[],
  }),
  makeRevision({
    id: "F-4F", project: "Final-year project", projectCode: "F", source: "fix", status: "shared", placed: 60,
    statuses: ["pass", "pass", "pass", "fail", "pass", "pass", "pass", "pass", "pass", "pass"],
  }),
  makeRevision({
    id: "F-3", project: "Final-year project", projectCode: "F", source: "fix", status: "fixed", placed: 190,
    statuses: ["pass", "pass", "pass", "fail", "pass", "pass", "pass", "pass", "pass", "cannot_check"],
  }),
  makeRevision({
    id: "F-2", project: "Final-year project", projectCode: "F", source: "upload", status: "checked", placed: 420,
    statuses: ["pass", "pass", "fail", "pass", "fail", "fail", "pass", "pass", "fail", "cannot_check"],
  }),
  makeRevision({
    id: "M-3", project: "Mini project", projectCode: "M", source: "fix", status: "shared", placed: 900,
    statuses: ["pass", "pass", "pass", "pass", "pass", "pass", "pass", "pass", "pass", "fail"],
  }),
  makeRevision({
    id: "M-2", project: "Mini project", projectCode: "M", source: "upload", status: "checked", placed: 1500,
    statuses: ["pass", "pass", "pass", "pass", "pass", "pass", "pass", "fail", "fail", "fail"],
  }),
  makeRevision({
    id: "F-1", project: "Final-year project", projectCode: "F", source: "upload", status: "checked", placed: 1900,
    statuses: ["pass", "pass", "pass", "fail", "cannot_check", "fail", "fail", "fail", "fail", "fail"],
  }),
  makeRevision({
    id: "M-1", project: "Mini project", projectCode: "M", source: "upload", status: "reviewed", placed: 3500,
    statuses: ["pass", "pass", "pass", "pass", "fail", "fail", "pass", "pass", "fail", "cannot_check"],
  }),
].sort((a, b) => a.placed - b.placed);

const PAGES: {
  id: ViewId;
  label: string;
  icon: typeof LayoutDashboard;
  roadmap?: boolean;
}[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "revisions", label: "Revisions", icon: FileText },
  { id: "products", label: "Find", icon: Search },
  { id: "customers", label: "Checklist", icon: ListChecks },
  { id: "feedback", label: "Guide comments", icon: MessageSquare },
  { id: "messages", label: "Drafts", icon: FileText, roadmap: true },
  { id: "email", label: "Insights", icon: BookOpen, roadmap: true },
  { id: "analytics", label: "Compare", icon: ArrowUpRight },
  { id: "automations", label: "Contribute", icon: Upload, roadmap: true },
  { id: "integrations", label: "Moderation", icon: ShieldCheck, roadmap: true },
  { id: "workspace", label: "Projects", icon: ListChecks },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "help", label: "Help", icon: CircleHelp },
];

const FULL: Partial<Record<ViewId, string[]>> = {
  customers: [
    "Paste your guide's comments and they become a checklist.",
    "Format comments link to a rule and resolve when a re-check passes.",
    "Content comments resolve only when you tick them.",
    "Nothing you paste is dropped.",
  ],
  feedback: [
    "Your guide adds comments in the app, tagged format, content or other.",
    "They appear in your checklist as items from your guide.",
    "Your guide sees readiness counts only, for projects you share.",
    "Every round of comments is kept with its revision.",
  ],
  messages: [
    "Pick a report section such as Abstract or Methodology.",
    "Paste your own notes and results.",
    "Get a draft from what you supplied, with gaps marked for you to fill.",
    "Drafts are labelled as AI drafts and are never inserted into your report.",
  ],
  email: [
    "A topic-by-year view for chosen subjects.",
    "Every cell links to the paper and page it came from.",
    "Only reviewed questions are counted.",
    "It is not a prediction of future exams.",
  ],
  analytics: [
    "Put two revisions side by side.",
    "See which rules moved from fail to pass.",
    "See what the fixer changed, before and after.",
    "Earlier results keep the report format version they used.",
  ],
  automations: [
    "Upload a paper or notes you are allowed to share.",
    "Duplicates are flagged by checksum.",
    "Track whether it is pending, published or rejected.",
    "You confirm you have the right to share it.",
  ],
  integrations: [
    "Admins review a queue of contributed files.",
    "Review or remove content, with a logged reason.",
    "Anyone can report an issue on a resource.",
    "Published papers remain available for study.",
  ],
  workspace: [
    "One workspace per report, with its report format and version.",
    "Upload revisions and see every check result.",
    "Share a project with your guide, and delete it any time.",
    "Report files are deleted 30 days after your last activity.",
  ],
  help: [
    "How to read a rule result, including Cannot check.",
    "What the fixer changes and what it never changes.",
    "How comments become a checklist.",
    "Who to contact in the department.",
  ],
  products: [
    "Choose branch and semester once, and it is remembered.",
    "Search papers and notes by subject, year, exam session and type.",
    "Preview a PDF on your phone and download it.",
    "Every paper shows where it came from and whether it is reviewed.",
  ],
};

const NOTICES = [
  { text: "Check finished for Rev 4: 9 of 10 rules pass", by: "22 min", icon: CheckCircle2 },
  { text: "Dr. Rao added 2 comments to your project", by: "4 min", icon: MessageSquare },
  { text: "R03 Spacing now passes", by: "180 min", icon: Check },
  { text: "Your fixed file is ready to download", by: "300 min", icon: Download },
];

const RULE_STATUS_LABEL: Record<RuleStatus, string> = {
  pass: "Pass",
  fail: "Fail",
  cannot_check: "Cannot check",
};

function revisionCounts(revision: Revision) {
  return {
    pass: revision.rules.filter((rule) => rule.status === "pass").length,
    fail: revision.rules.filter((rule) => rule.status === "fail").length,
    cannot: revision.rules.filter((rule) => rule.status === "cannot_check").length,
  };
}

function relativeTime(minutes: number): string {
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 1440) return `${Math.round(minutes / 60)} hr ago`;
  return `${Math.round(minutes / 1440)} days ago`;
}

function combinedMonths(scope: Scope, year: Year): number[] {
  const first = year === 2026 ? REV.final.cur : REV.final.prev;
  const second = year === 2026 ? REV.mini.cur : REV.mini.prev;
  if (scope === "final") return first;
  if (scope === "mini") return second;
  return first.map((value, index) => value + second[index]);
}

function combinedHeat(scope: Scope): number[][] {
  return HEAT.final.map((row, rowIndex) =>
    row.map((value, colIndex) =>
      scope === "final"
        ? value
        : scope === "mini"
          ? HEAT.mini[rowIndex][colIndex]
          : value + HEAT.mini[rowIndex][colIndex],
    ),
  );
}

function ruleSplit(scope: Scope) {
  const data = {
    final: { total: 260, delta: 0.048, parts: [176, 68, 16] },
    mini: { total: 160, delta: 0.081, parts: [125, 26, 9] },
    all: { total: 420, delta: 0.062, parts: [301, 94, 25] },
  }[scope];
  return {
    ...data,
    parts: [
      { label: "Passing", value: data.parts[0], color: "#171717" },
      { label: "Failing", value: data.parts[1], color: "#888884" },
      { label: "Cannot check", value: data.parts[2], color: "#d3d3cf" },
    ],
  };
}

function ArrowTrend({ value }: { value: number }) {
  const positive = value >= 0;
  const percentage = Math.abs(value * 100);
  return (
    <span className={`inline-flex items-center gap-1 text-[11px] font-semibold ${positive ? "text-[#171717]" : "text-slate-500"}`}>
      {positive ? <ArrowUpRight aria-hidden="true" size={13} /> : <ArrowDownRight aria-hidden="true" size={13} />}
      {percentage.toFixed(percentage % 1 === 0 ? 0 : 1)}%
    </span>
  );
}

function InfoLabel({ children, explanation }: { children: string; explanation: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      {children}
      <Info aria-label={explanation} className="text-current opacity-60" size={13} />
    </span>
  );
}

function KpiTile({
  label,
  value,
  tip,
  delta,
  caption,
  tone,
  chart,
  ringProgress,
  onClick,
}: {
  label: string;
  value: string;
  tip: string;
  delta: number;
  caption: string;
  tone: "dark" | "light" | "mid";
  chart: "bars" | "spark" | "ring" | "equalizer";
  ringProgress?: number;
  onClick: () => void;
}) {
  const dark = tone === "dark";
  return (
    <article
      className={`relative min-h-44 overflow-hidden rounded-[1.4rem] p-4 transition-transform duration-200 hover:-translate-y-0.5 sm:p-5 ${
        dark ? "bg-[#151515] text-white" : tone === "mid" ? "bg-[#dededb] text-[#171717]" : "bg-white text-[#171717]"
      }`}
    >
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium">
          <InfoLabel explanation={tip}>{label}</InfoLabel>
        </span>
        {chart === "equalizer" && (
          <div aria-hidden="true" className="dashboard-kpi-decoration flex h-7 items-end gap-[2px]">
            {EQ.map((height, index) => (
              <span
                className={`w-[3px] rounded-full ${index === EQ.length - 1 ? "bg-[#171717]" : "bg-[#aaa]"}`}
                key={index}
                style={{ height: `${height * 2}px` }}
              />
            ))}
          </div>
        )}
      </div>
      <p className="mt-4 text-[1.8rem] font-semibold tracking-tight tabular-nums">{value}</p>
      <div className="mt-2 flex items-center gap-2">
        <ArrowTrend value={delta} />
        <span className={`dashboard-kpi-caption text-xs ${dark ? "text-white/60" : "text-slate-600"}`}>
          <span className="hidden sm:inline">{caption}</span>
          <span className="sm:hidden">vs prev.</span>
        </span>
      </div>
      {chart === "bars" && (
        <div aria-hidden="true" className="dashboard-kpi-decoration absolute bottom-16 right-4 flex h-10 items-end gap-1">
          {[17, 26, 20, 33].map((height, index) => (
            <span className={`w-3 rounded-t-md ${dark ? "bg-white/35" : "bg-[#aaa]"}`} key={index} style={{ height }} />
          ))}
        </div>
      )}
      {chart === "spark" && (
        <svg aria-hidden="true" className="dashboard-kpi-decoration dashboard-spark absolute bottom-[3.55rem] right-3 h-12 w-20" viewBox="0 0 80 48">
          <path d="M2 40 17 34 30 18 42 25 57 31 76 8" fill="none" stroke="#171717" strokeWidth="2.5" />
          <circle cx="76" cy="8" r="3" fill="white" stroke="#171717" strokeWidth="2" />
        </svg>
      )}
      {chart === "ring" && (
        <div
          aria-label={`${value} checklist items resolved`}
          className="dashboard-kpi-decoration absolute bottom-[3.8rem] right-5 grid h-10 w-10 place-items-center rounded-full text-[10px] font-semibold"
          style={{
            background: `conic-gradient(var(--dashboard-ring, #171717) ${Math.min(100, ringProgress ?? 0)}%, var(--dashboard-ring-track, #c8c8c4) 0)`,
          }}
          title={tip}
        >
          <span className="grid h-7 w-7 place-items-center rounded-full bg-white text-[#171717]">
            {Math.round(ringProgress ?? 0)}%
          </span>
        </div>
      )}
      <div className={`mt-4 border-t border-dashed pt-2 ${dark ? "border-white/30" : "border-black/15"}`}>
        <button
          className="min-h-8 text-xs font-medium underline decoration-current/40 underline-offset-2 hover:decoration-current"
          onClick={onClick}
          type="button"
        >
          {chart === "ring" ? "See checklist" : "See revisions"}
        </button>
      </div>
    </article>
  );
}

function Gauge({ score }: { score: number }) {
  return (
    <div className="relative mx-auto w-full max-w-[19rem]">
      <svg
        aria-label={`Format readiness ${score} of 100`}
        className="w-full overflow-visible"
        role="img"
        viewBox="0 0 200 125"
      >
        <path d="M20 105 A80 80 0 0 1 180 105" fill="none" stroke="#383838" strokeWidth="13" strokeLinecap="round" />
        <path
          d="M20 105 A80 80 0 0 1 180 105"
          fill="none"
          pathLength="100"
          stroke="#efefed"
          strokeDasharray={`${score} 100`}
          strokeWidth="13"
          strokeLinecap="round"
        />
        {Array.from({ length: 31 }, (_, index) => {
          const angle = Math.PI + (Math.PI * index) / 30;
          const inner = 92;
          const outer = index % 5 === 0 ? 103 : 99;
          const x1 = 100 + Math.cos(angle) * inner;
          const y1 = 105 + Math.sin(angle) * inner;
          const x2 = 100 + Math.cos(angle) * outer;
          const y2 = 105 + Math.sin(angle) * outer;
          return <line key={index} x1={x1} x2={x2} y1={y1} y2={y2} stroke="#aaa" strokeWidth="2" />;
        })}
        <text fill="white" fontSize="27" fontWeight="700" textAnchor="middle" x="100" y="91">
          {score}
        </text>
        <text fill="#aaa" fontSize="9" fontWeight="600" textAnchor="middle" x="100" y="110">
          of 100 · advisory
        </text>
      </svg>
      <span className="absolute right-[13%] top-[50%] h-5 w-5 rounded-full border-[4px] border-white bg-[#171717]" />
    </div>
  );
}

function ChecksChart({
  scope,
  year,
  setYear,
}: {
  scope: Scope;
  year: Year;
  setYear: (year: Year) => void;
}) {
  const current = combinedMonths(scope, year);
  const previous = combinedMonths(scope, year === 2026 ? 2025 : 2026);
  const total = current.reduce((sum, item) => sum + item, 0);
  const max = Math.max(...current, ...previous);
  const average = total / current.length;
  const [activeMonth, setActiveMonth] = useState<number | null>(null);

  return (
    <section className="rounded-[1.5rem] bg-white p-5 sm:p-7" aria-labelledby="checks-chart-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold" id="checks-chart-title">
            <InfoLabel explanation="Rule checks completed for the selected project scope.">
              Checks run
            </InfoLabel>
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            {total} checks so far this year · demo data
          </p>
        </div>
        <div aria-label="Chart year" className="inline-flex rounded-xl bg-[#f0f0ee] p-1" role="group">
          {([2025, 2026] as const).map((value) => (
            <button
              aria-pressed={year === value}
              className={`min-h-9 rounded-lg px-3 text-xs font-semibold ${year === value ? "bg-white shadow-sm" : "text-slate-500"}`}
              key={value}
              onClick={() => setYear(value)}
              type="button"
            >
              {value}
            </button>
          ))}
        </div>
      </div>
      <div className="mt-6 grid grid-cols-[2rem_1fr] gap-3">
        <div aria-hidden="true" className="flex h-52 flex-col justify-between pb-6 text-[10px] text-slate-500">
          {[max, Math.round(max * 0.75), Math.round(max * 0.5), Math.round(max * 0.25), 0].map((tick) => (
            <span key={tick}>{tick}</span>
          ))}
        </div>
        <div className="relative">
          <div aria-hidden="true" className="absolute inset-0 mb-6 flex flex-col justify-between">
            {[0, 1, 2, 3, 4].map((row) => <span className="border-t border-dashed border-[#dededb]" key={row} />)}
          </div>
          <div className="relative grid h-52 grid-cols-12 items-end gap-1 sm:gap-2">
            {current.map((value, index) => {
              const height = Math.max(3, (value / max) * 100);
              const isSelected = activeMonth === index;
              return (
                <button
                  aria-label={`${MONTHS[index]} ${year}: ${value} checks`}
                  aria-pressed={isSelected}
                  className="group relative flex h-full flex-col items-center justify-end focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-black"
                  key={MONTHS[index]}
                  onClick={() => setActiveMonth(isSelected ? null : index)}
                  title={`${MONTHS[index]} ${year}: ${value} checks run · demo data`}
                  type="button"
                >
                  {isSelected && (
                    <span className="absolute bottom-[calc(100%-1rem)] z-10 w-32 -translate-y-2 rounded-lg bg-[#171717] p-2 text-left text-[10px] leading-4 text-white shadow-lg">
                      <strong>{MONTHS[index]} {year}</strong><br />
                      Checks: {value}<br />
                      Revisions: {(value / AOV[scope]).toFixed(0)}<br />
                      vs last year: {value - previous[index] >= 0 ? "+" : ""}{value - previous[index]}
                    </span>
                  )}
                  <span
                    className={`w-full max-w-8 rounded-t-md transition-colors ${
                      year === 2026
                        ? isSelected ? "bg-black" : "bg-[repeating-linear-gradient(135deg,#d0d0cc_0,#d0d0cc_2px,#f5f5f3_2px,#f5f5f3_5px)] group-hover:bg-black"
                        : "bg-[#c6c6c2]"
                    }`}
                    style={{ height: `${height}%` }}
                  />
                  <span className="mt-2 text-[9px] text-slate-500 sm:text-[10px]">{MONTHS[index]}</span>
                </button>
              );
            })}
          </div>
          <div className="pointer-events-none absolute left-0 right-0 top-[calc(100%-2.15rem)] border-t border-dashed border-[#777]">
            <span className="absolute right-0 -top-3 rounded bg-white px-1 text-[9px] text-slate-500">
              avg {average.toFixed(1)}
            </span>
          </div>
        </div>
      </div>
      <p aria-live="polite" className="sr-only">
        {activeMonth === null ? "" : `${MONTHS[activeMonth]} ${year}: ${current[activeMonth]} checks run.`}
      </p>
    </section>
  );
}

function ActivityHeatmap({ scope }: { scope: Scope }) {
  const grid = combinedHeat(scope);
  const max = Math.max(...grid.flat());
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const periods = ["12 AM – 8 AM", "8 AM – 12 PM", "12 PM – 4 PM", "4 PM – 12 AM"];
  return (
    <section className="rounded-[1.5rem] bg-white p-5 sm:p-7" aria-labelledby="heat-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold" id="heat-title">
            <InfoLabel explanation="Sample check and paper activity for the last four weeks.">
              Activity by time
            </InfoLabel>
          </h2>
          <p className="mt-1 text-xs text-slate-500">When you run checks and open papers, last 4 weeks.</p>
        </div>
        <div aria-label="Check activity scale" className="flex items-center gap-1 text-[10px] text-slate-500">
          <span>0</span>
          {["#eee", "#d0d0ce", "#aaa", "#777", "#171717"].map((color, level) => (
            <span aria-hidden="true" className="h-3 w-3 rounded-[3px]" key={level} style={{ backgroundColor: color }} />
          ))}
          <span>{max}+</span>
        </div>
      </div>
      <div className="mt-5 grid grid-cols-[6rem_repeat(7,minmax(0,1fr))] gap-1.5 sm:gap-2">
        <span />
        {days.map((day) => <span className="pb-1 text-center text-[10px] text-slate-500" key={day}>{day}</span>)}
        {grid.map((row, rowIndex) => (
          <div className="contents" key={periods[rowIndex]}>
            <span className="flex items-center text-[9px] text-slate-500 sm:text-[10px]">{periods[rowIndex]}</span>
            {row.map((count, colIndex) => {
              const shade = count === 0 ? "#eeeeec" : `rgb(${Math.max(20, 230 - count * 16)}, ${Math.max(20, 230 - count * 16)}, ${Math.max(20, 226 - count * 16)})`;
              return (
                <button
                  aria-label={`${days[colIndex]}, ${periods[rowIndex]}: ${count} checks`}
                  className="h-8 rounded-lg border border-black/[0.03] focus-visible:outline focus-visible:outline-2 focus-visible:outline-black sm:h-9"
                  key={`${rowIndex}-${colIndex}`}
                  style={{ backgroundColor: shade }}
                  title={`${days[colIndex]}, ${periods[rowIndex]}: ${count} checks · demo data`}
                  type="button"
                />
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}

function RuleResults({ scope }: { scope: Scope }) {
  const data = ruleSplit(scope);
  const circumference = 2 * Math.PI * 45;
  let offset = 0;
  return (
    <section className="rounded-[1.5rem] bg-white p-5 sm:p-7" aria-labelledby="rule-results-title">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold" id="rule-results-title">
          <InfoLabel explanation="Results of all demo rule checks this term.">Rule results</InfoLabel>
        </h2>
        <span className="text-[10px] font-semibold text-slate-500">
          +{(data.delta * 100).toFixed(1)}% demo data
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">Results of all rule checks this term.</p>
      <div className="mt-5 flex items-center gap-5">
        <svg aria-label={`${data.total} rule results, demo data`} className="h-28 w-28 shrink-0 -rotate-90" role="img" viewBox="0 0 120 120">
          <circle cx="60" cy="60" r="45" fill="none" stroke="#eee" strokeWidth="13" />
          {data.parts.map((part) => {
            const length = (part.value / data.total) * circumference;
            const segmentOffset = offset;
            offset += length;
            return (
              <circle
                cx="60"
                cy="60"
                fill="none"
                key={part.label}
                r="45"
                stroke={part.color}
                strokeDasharray={`${length} ${circumference - length}`}
                strokeDashoffset={-segmentOffset}
                strokeWidth="13"
              />
            );
          })}
          <text fill="#171717" fontSize="18" fontWeight="700" textAnchor="middle" transform="rotate(90 60 60)" x="60" y="65">
            {data.total}
          </text>
        </svg>
        <ul className="min-w-0 flex-1 space-y-3">
          {data.parts.map((part) => (
            <li className="flex items-center justify-between gap-3 text-xs" key={part.label}>
              <span className="flex items-center gap-2">
                <span aria-hidden="true" className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: part.color }} />
                {part.label}
              </span>
              <span className="font-semibold tabular-nums">{part.value}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-4 border-t border-dashed border-[#d6d6d2] pt-3 text-[11px] leading-5 text-slate-500">
        Cannot check means the tool was unsure. It is never counted as passing.
      </p>
    </section>
  );
}

function ScopeSwitcher({ scope, onChange }: { scope: Scope; onChange: (scope: Scope) => void }) {
  return (
    <div aria-label="Project scope" className="grid grid-cols-3 gap-1 rounded-xl bg-[#dededb] p-1" role="group">
      {SCOPES.map((item) => (
        <button
          aria-pressed={scope === item.id}
          className={`min-h-10 rounded-lg px-3 text-xs font-medium transition sm:px-4 ${
            scope === item.id ? "bg-white text-[#171717] shadow-sm" : "text-slate-600 hover:text-black"
          }`}
          key={item.id}
          onClick={() => onChange(item.id)}
          type="button"
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

function DashboardOverview({
  scope,
  setScope,
  onRevisions,
  onChecklist,
  revisions,
}: {
  scope: Scope;
  setScope: (scope: Scope) => void;
  onRevisions: () => void;
  onChecklist: () => void;
  revisions: Revision[];
}) {
  const kpi = KPI[scope];
  const [year, setYear] = useState<Year>(2026);
  const openExport = () => {
    const rows = [
      ["ANVAY (demo data)"],
      ["Scope", scope],
      ["Year", String(YEAR)],
      ["Metric", "Value"],
      ["Revisions uploaded", String(kpi.active)],
      ["Checklist items resolved", String(kpi.units)],
      ["Rules passing", `${Math.round(kpi.conv * 100)}%`],
    ];
    const content = rows.map((row) => row.map((cell) => `"${cell.replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const objectUrl = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = `anvay-${scope}-${YEAR}.csv`;
    link.click();
    URL.revokeObjectURL(objectUrl);
  };

  return (
    <div className="space-y-5">
      <header className="flex flex-col gap-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">Your study workspace</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Dashboard</h1>
          </div>
          <p className="self-start text-xs text-slate-500 sm:self-auto">
            <span className="tabular-nums">12</span> checks today · demo data
          </p>
        </div>
        <div className="flex flex-col gap-3 border-b border-[#d8d8d5] pb-4 sm:flex-row sm:items-center sm:justify-between">
          <ScopeSwitcher onChange={setScope} scope={scope} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 text-xs text-slate-500">
              <Clock3 aria-hidden="true" size={15} />
              December {YEAR}, month to date
            </span>
            <div className="flex gap-2">
              <button
                className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-[#d7d7d3] bg-white px-4 text-xs font-semibold hover:bg-[#f5f5f3]"
                onClick={onRevisions}
                type="button"
              >
                <FileText aria-hidden="true" size={15} />
                Open revisions
              </button>
              <button
                className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-[#171717] px-4 text-xs font-semibold text-white hover:bg-[#333]"
                onClick={openExport}
                type="button"
              >
                <Download aria-hidden="true" size={15} />
                Export
              </button>
            </div>
          </div>
        </div>
      </header>

      <div className="dashboard-kpi-grid">
        <KpiTile
          caption="vs last month"
          chart="bars"
          delta={kpi.activeD}
          label="Revisions uploaded"
          onClick={onRevisions}
          tip="Report versions you uploaded this term. Demo data."
          tone="dark"
          value={String(kpi.active)}
        />
        <KpiTile
          caption="vs last month"
          chart="spark"
          delta={(combinedMonths(scope, 2026)[MONTH] - combinedMonths(scope, 2026)[MONTH - 1]) / Math.max(1, combinedMonths(scope, 2026)[MONTH - 1])}
          label="Checks this month"
          onClick={onRevisions}
          tip="Rule checks run in the current month. Demo data."
          tone="light"
          value={String(combinedMonths(scope, 2026)[MONTH])}
        />
        <KpiTile
          caption="vs last month"
          chart="ring"
          delta={kpi.unitsD}
          label="Checklist resolved"
          onClick={onChecklist}
          ringProgress={(kpi.units / UNIT_TARGET[scope]) * 100}
          tip="Guide comments resolved, out of all demo items."
          tone="mid"
          value={String(kpi.units)}
        />
        <KpiTile
          caption="vs last month"
          chart="equalizer"
          delta={kpi.convD}
          label="Rules passing"
          onClick={onRevisions}
          tip="Share of rule results that pass in latest demo checks."
          tone="mid"
          value={`${Math.round(kpi.conv * 100)}%`}
        />
      </div>

      <section className="grid gap-4 rounded-[1.6rem] bg-[#151515] p-5 text-white sm:grid-cols-2 sm:items-center sm:p-7" aria-labelledby="readiness-title">
        <div className="sm:col-span-2">
          <h2 className="flex items-center gap-2 text-sm font-semibold" id="readiness-title">
            <InfoLabel explanation="A score out of 100: the share of format rules passing in your latest demo check. Advisory only.">
              Format readiness
            </InfoLabel>
          </h2>
        </div>
        <Gauge score={kpi.score} />
        <div className="max-w-md">
          <p className="text-sm font-semibold">{kpi.note[0]}</p>
          <p className="mt-2 text-xs leading-5 text-white/65">{kpi.note[1]}</p>
          <button
            className="mt-4 inline-flex min-h-10 items-center gap-2 text-xs font-semibold underline underline-offset-4 hover:text-white/70"
            onClick={onRevisions}
            type="button"
          >
            See what to fix <ArrowRight aria-hidden="true" size={14} />
          </button>
        </div>
      </section>

      <ChecksChart scope={scope} setYear={setYear} year={year} />

      <div className="grid gap-4 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <RuleResults scope={scope} />
        <ActivityHeatmap scope={scope} />
      </div>

      <RecentRevisions onOpen={onRevisions} revisions={revisions} />
    </div>
  );
}

function RecentRevisions({ onOpen, revisions }: { onOpen: () => void; revisions: Revision[] }) {
  const recent = revisions.slice(0, 3);
  return (
    <section className="rounded-[1.5rem] bg-white p-5 sm:p-7" aria-labelledby="recent-revisions-title">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold" id="recent-revisions-title">Recent revisions</h2>
          <p className="mt-1 text-xs text-slate-500">Sample report activity · demo data</p>
        </div>
        <button         className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-[#dededb] px-3 text-xs font-semibold hover:bg-[#f5f5f3]" onClick={onOpen} type="button">
          All revisions <ArrowRight aria-hidden="true" size={14} />
        </button>
      </div>
      <ul className="mt-4 divide-y divide-[#ececea]">
        {recent.map((revision) => {
          const counts = revisionCounts(revision);
          return (
            <li className="flex flex-wrap items-center justify-between gap-2 py-3" key={revision.id}>
              <span className="flex min-w-0 items-center gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-[#efefed] text-xs font-semibold">{revision.projectCode}</span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{revision.project} · Rev {revision.id.split("-")[1]}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">{relativeTime(revision.placed)} · {STATUS_LABEL[revision.status]}</span>
                </span>
              </span>
              <span className="text-xs text-slate-600">{counts.pass} of 10 rules pass</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function StatusTag({ status }: { status: RevStatus }) {
  return (
    <span className="text-[11px] font-semibold text-slate-600">
      {STATUS_LABEL[status]}
    </span>
  );
}

function RuleStatusText({ status }: { status: RuleStatus }) {
  const Icon = status === "pass" ? CheckCircle2 : status === "fail" ? Flag : Info;
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
      <Icon aria-hidden="true" size={14} />
      {RULE_STATUS_LABEL[status]}
    </span>
  );
}

function RevisionsView({
  revisions,
  onSelect,
}: {
  revisions: Revision[];
  onSelect: (id: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sourceFilter, setSourceFilter] = useState("all");
  const filtered = revisions.filter((revision) => {
    const query = search.trim().toLowerCase();
    const matchesText =
      !query ||
      `${revision.id} ${revision.project} ${revision.rules.map((rule) => `${rule.code} ${rule.name}`).join(" ")}`
        .toLowerCase()
        .includes(query);
    return (
      matchesText &&
      (statusFilter === "all" || revision.status === statusFilter) &&
      (sourceFilter === "all" || revision.source === sourceFilter)
    );
  });
  const openCount = revisions.filter((revision) => ["uploaded", "checked", "fixed"].includes(revision.status)).length;
  const readyCount = revisions.filter((revision) => revision.status === "fixed").length;
  const recentCount = revisions.filter((revision) => revision.placed < 7 * 24 * 60).length;
  const avgPass = revisions.reduce((total, revision) => total + revisionCounts(revision).pass, 0) / revisions.length;

  return (
    <section className="space-y-5" data-testid="revisions-view">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">Report tools · Demo data</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Revisions</h1>
          <p className="mt-2 text-sm text-slate-600">Every sample upload and check, with rule results saved by revision.</p>
        </div>
        <button className="inline-flex min-h-11 items-center gap-2 self-start rounded-xl bg-[#171717] px-4 text-xs font-semibold text-white hover:bg-[#333]" onClick={() => onSelect("F-4")} type="button">
          <Upload aria-hidden="true" size={15} /> Open latest revision
        </button>
      </header>

      <div className="dashboard-kpi-grid dashboard-revision-stats">
        <RevisionStat label="Open revisions" value={String(openCount)} explanation="Not shared with a guide yet." />
        <RevisionStat label="Ready to share" value={String(readyCount)} explanation="Fixed and re-checked." />
        <RevisionStat label="Checks, last 7 days" value={String(recentCount)} explanation={`${recentCount} sample revisions in the last seven days.`} />
        <RevisionStat label="Average rules passing" value={avgPass.toFixed(1)} explanation="Out of 10, across sample revisions." />
      </div>

      <div className="rounded-[1.5rem] bg-white p-4 sm:p-6">
        <div className="flex flex-col gap-3 border-b border-[#e8e8e5] pb-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-1">
            {["all", ...FLOW].map((status) => (
              <button
                aria-pressed={statusFilter === status}
                className={`min-h-9 rounded-lg px-3 text-xs font-medium ${statusFilter === status ? "bg-[#171717] text-white" : "text-slate-600 hover:bg-[#f1f1ef]"}`}
                key={status}
                onClick={() => setStatusFilter(status)}
                type="button"
              >
                {status === "all" ? "All" : STATUS_LABEL[status as RevStatus]}
              </button>
            ))}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <label className="relative">
              <span className="sr-only">Search revisions</span>
              <Search aria-hidden="true" className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" size={15} />
              <input
                className="min-h-10 w-full rounded-xl border border-[#dededb] pl-9 pr-3 text-xs sm:w-56"
                onChange={(event) => setSearch(event.currentTarget.value)}
                placeholder="Revision, project or rule"
                value={search}
              />
            </label>
            <label className="relative">
              <span className="sr-only">Filter by source</span>
              <select
                className="min-h-10 w-full appearance-none rounded-xl border border-[#dededb] bg-white px-3 pr-8 text-xs sm:w-auto"
                onChange={(event) => setSourceFilter(event.currentTarget.value)}
                value={sourceFilter}
              >
                <option value="all">All sources</option>
                <option value="upload">Uploaded by you</option>
                <option value="fix">Made by the fixer</option>
              </select>
              <ChevronDown aria-hidden="true" className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2" size={13} />
            </label>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="py-12 text-center">
            <p className="text-sm font-semibold">No revisions here</p>
            <p className="mt-1 text-xs text-slate-500">Try another status or clear the search.</p>
          </div>
        ) : (
          <>
            <div className="mt-2 space-y-2 md:hidden">
              {filtered.map((revision) => <RevisionCard key={revision.id} revision={revision} onSelect={onSelect} />)}
            </div>
            <div className="hidden overflow-x-auto md:block">
              <table className="mt-2 w-full min-w-[46rem] border-collapse text-left">
                <thead>
                  <tr className="border-b border-[#e8e8e5] text-[10px] uppercase tracking-wide text-slate-500">
                    <th className="py-3 pr-3 font-semibold">Revision</th>
                    <th className="px-3 py-3 font-semibold">Project</th>
                    <th className="px-3 py-3 font-semibold">Uploaded</th>
                    <th className="px-3 py-3 font-semibold">Source</th>
                    <th className="px-3 py-3 text-right font-semibold">Rules passing</th>
                    <th className="px-3 py-3 font-semibold">Result</th>
                    <th className="pl-3 py-3 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((revision) => {
                    const counts = revisionCounts(revision);
                    return (
                      <tr
                        aria-label={`Revision ${revision.id}, ${revision.project}, ${STATUS_LABEL[revision.status]}`}
                        className="cursor-pointer border-b border-[#efefed] text-xs hover:bg-[#fafaf9]"
                        key={revision.id}
                        onClick={() => onSelect(revision.id)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") onSelect(revision.id);
                        }}
                        tabIndex={0}
                      >
                        <td className="py-4 pr-3 font-semibold">{revision.id}</td>
                        <td className="px-3 py-4">
                          <span className="flex items-center gap-2">
                            <span className="grid h-8 w-8 place-items-center rounded-full bg-[#efefed] font-semibold">{revision.projectCode}</span>
                            <span><strong className="block font-semibold">{revision.project}</strong><small className="mt-0.5 block text-slate-500">{revision.profile}</small></span>
                          </span>
                        </td>
                        <td className="px-3 py-4 text-slate-600">{relativeTime(revision.placed)}</td>
                        <td className="px-3 py-4 text-slate-600">
                          <span className="inline-flex items-center gap-1.5">
                            {revision.source === "upload" ? <FileUp aria-hidden="true" size={14} /> : <Wrench aria-hidden="true" size={14} />}
                            {revision.source === "upload" ? "Upload" : "Fixer"}
                          </span>
                        </td>
                        <td className="px-3 py-4 text-right font-semibold tabular-nums">{counts.pass} of 10</td>
                        <td className="px-3 py-4 text-slate-600">{counts.fail ? `${counts.fail} to fix` : "All pass"}</td>
                        <td className="pl-3 py-4"><StatusTag status={revision.status} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

function RevisionStat({ label, value, explanation }: { label: string; value: string; explanation: string }) {
  return (
    <article className="rounded-2xl bg-white p-4 sm:p-5">
      <p className="text-xs text-slate-600"><InfoLabel explanation={`${explanation} Demo data.`}>{label}</InfoLabel></p>
      <p className="mt-3 text-2xl font-semibold tabular-nums">{value}</p>
      <p className="mt-1 text-[10px] text-slate-500">{explanation}</p>
    </article>
  );
}

function RevisionCard({ revision, onSelect }: { revision: Revision; onSelect: (id: string) => void }) {
  const counts = revisionCounts(revision);
  return (
    <button
      aria-label={`Revision ${revision.id}, ${revision.project}, ${STATUS_LABEL[revision.status]}`}
      className="flex min-h-20 w-full items-center justify-between gap-3 rounded-xl border border-[#e8e8e5] p-3 text-left hover:bg-[#fafaf9]"
      onClick={() => onSelect(revision.id)}
      type="button"
    >
      <span className="min-w-0">
        <span className="flex items-center gap-2 text-sm font-semibold">{revision.id} <StatusTag status={revision.status} /></span>
        <span className="mt-1 block truncate text-xs text-slate-600">{revision.project} · {relativeTime(revision.placed)}</span>
        <span className="mt-1 block text-[11px] text-slate-500">{counts.pass} of 10 rules pass · {counts.fail ? `${counts.fail} to fix` : "All pass"}</span>
      </span>
      <ArrowRight aria-hidden="true" className="shrink-0 text-slate-500" size={17} />
    </button>
  );
}

function RevisionDialog({
  revision,
  onClose,
  onAdvance,
}: {
  revision: Revision | undefined;
  onClose: () => void;
  onAdvance: (revision: Revision) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (revision && !dialog.open) dialog.showModal();
    else if (!revision && dialog.open) dialog.close();
  }, [revision]);

  if (!revision) {
    return <dialog aria-label="Revision details" className="hidden" ref={dialogRef} />;
  }
  const counts = revisionCounts(revision);
  const canAdvance = ["uploaded", "checked", "fixed"].includes(revision.status);
  const action = revision.status === "uploaded" ? "Run check" : revision.status === "checked" ? "Fix safe issues" : revision.status === "fixed" ? "Share with guide" : "Done";

  return (
    <dialog
      aria-labelledby="revision-dialog-title"
      className="max-h-[92vh] w-[calc(100%-1.5rem)] max-w-2xl overflow-y-auto rounded-[1.5rem] border border-[#d9d9d5] bg-[#f4f4f2] p-0 text-[#171717] shadow-2xl backdrop:bg-black/40"
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      onClose={onClose}
      ref={dialogRef}
    >
      <div className="p-4 sm:p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold" id="revision-dialog-title">Revision {revision.id}</h2>
            <p className="mt-1 text-xs text-slate-600">
              <StatusTag status={revision.status} /> <span className="ml-2">Uploaded {relativeTime(revision.placed)} · {revision.source === "upload" ? "Upload" : "Fixer"}</span>
            </p>
          </div>
          <button aria-label="Close revision details" className="grid h-11 w-11 shrink-0 place-items-center rounded-full hover:bg-white" onClick={onClose} type="button"><X size={18} /></button>
        </div>

        <ol aria-label="Revision progress" className="mt-5 flex items-center gap-1 overflow-x-auto pb-2">
          {FLOW.map((status, index) => (
            <li className="flex min-w-0 flex-1 items-center gap-1" key={status}>
              <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-[10px] font-semibold ${
                index <= FLOW.indexOf(revision.status) ? "bg-[#171717] text-white" : "bg-[#e1e1de] text-slate-600"
              }`}>
                {index < FLOW.indexOf(revision.status) ? <Check aria-hidden="true" size={13} /> : index + 1}
              </span>
              <span className="truncate text-[9px] text-slate-600 sm:text-[10px]">{STATUS_LABEL[status]}</span>
              {index < FLOW.length - 1 && <span aria-hidden="true" className="h-px min-w-2 flex-1 bg-[#d1d1cd]" />}
            </li>
          ))}
        </ol>

        <section className="mt-5 rounded-2xl bg-white p-4" aria-labelledby="rule-detail-title">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold" id="rule-detail-title">Rule results</h3>
            <span className="text-[10px] text-slate-500">Sample check · demo data</span>
          </div>
          <ul className="mt-3 divide-y divide-[#eeeeeb]">
            {revision.rules.map((rule) => (
              <li className="flex items-start justify-between gap-3 py-3" key={rule.code}>
                <span className="flex min-w-0 items-start gap-3">
                  <span className="grid h-8 w-10 shrink-0 place-items-center rounded-lg bg-[#f0f0ee] text-[10px] font-semibold">{rule.code}</span>
                  <span className="min-w-0">
                    <span className="block text-xs font-semibold">{rule.name}</span>
                    <span className="mt-1 block text-[10px] leading-4 text-slate-500">{rule.detail}</span>
                  </span>
                </span>
                <RuleStatusText status={rule.status} />
              </li>
            ))}
          </ul>
          <dl className="mt-3 space-y-2 border-t border-dashed border-[#ddd] pt-3 text-xs">
            <div className="flex justify-between"><dt>Passing</dt><dd className="font-semibold">{counts.pass}</dd></div>
            <div className="flex justify-between"><dt>Failing</dt><dd className="font-semibold">{counts.fail}</dd></div>
            <div className="flex justify-between"><dt>Cannot check</dt><dd className="font-semibold">{counts.cannot}</dd></div>
            <div className="flex justify-between border-t border-[#eee] pt-2 text-sm font-semibold"><dt>Rules checked</dt><dd>10</dd></div>
          </dl>
          <p className="mt-3 text-[10px] text-slate-500">Advisory. A passing check does not replace your guide's review.</p>
        </section>

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <section className="rounded-2xl bg-white p-4">
            <h3 className="text-xs font-semibold">Project</h3>
            <p className="mt-2 text-sm">{revision.project}</p>
            <p className="mt-1 text-[10px] text-slate-500">{revision.profile}</p>
          </section>
          <section className="rounded-2xl bg-white p-4">
            <h3 className="text-xs font-semibold">Guide</h3>
            <p className="mt-2 text-sm">{revision.guide}</p>
          </section>
        </div>

        <section className="mt-4 rounded-2xl bg-white p-4" aria-labelledby="revision-history-title">
          <h3 className="text-xs font-semibold" id="revision-history-title">Activity</h3>
          <ol className="mt-3 space-y-3">
            {revision.history.map((item, index) => (
              <li className="flex items-start justify-between gap-3 text-xs" key={`${item.text}-${index}`}>
                <span><strong className="font-medium">{item.text}</strong><span className="ml-1 text-slate-500">by {item.by}</span></span>
                <time className="shrink-0 text-[10px] text-slate-500">{relativeTime(item.minutes)}</time>
              </li>
            ))}
          </ol>
        </section>

        <div className="mt-5 flex flex-col-reverse justify-between gap-2 sm:flex-row">
          <a className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-[#ddd] bg-white px-4 text-xs font-semibold hover:bg-[#fafaf9]" download={`anvay-${revision.id}.docx`} href={`data:application/vnd.openxmlformats-officedocument.wordprocessingml.document,ANVAY%20demo%20revision%20${revision.id}`}>
            <Download aria-hidden="true" size={14} /> Download original
          </a>
          <button
            className="min-h-11 rounded-xl bg-[#171717] px-5 text-xs font-semibold text-white hover:bg-[#333]"
            onClick={() => canAdvance && onAdvance(revision)}
            type="button"
          >
            {action}
          </button>
        </div>
      </div>
    </dialog>
  );
}

function LockedView({ id }: { id: ViewId }) {
  const page = PAGES.find((item) => item.id === id);
  if (!page) return null;
  const roadmap = page.roadmap ?? false;
  const Icon = page.icon;
  return (
    <section className="mx-auto max-w-3xl space-y-6 py-6" data-testid="dashboard-preview">
      <div className="rounded-[1.5rem] bg-white p-6 sm:p-9">
        <p className="flex items-center gap-2 text-sm font-medium text-slate-600">
          <LockKeyhole aria-hidden="true" size={14} />
          {roadmap ? "Roadmap: not in this demo" : "Preview: built as its own screen"}
        </p>
        <div className="mt-7 flex items-start gap-4">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-[#f0f0ee]"><Icon size={22} /></span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{page.label}</p>
            <h1 className="mt-1 text-2xl font-semibold">{roadmap ? "What this page will hold" : "What this page holds"}</h1>
          </div>
        </div>
        <p className="mt-5 text-sm leading-6 text-slate-600">
          {roadmap
            ? `${page.label} is planned for ANVAY and is not available in this demo. Here is what it will do:`
            : `${page.label} is part of ANVAY. Here is what it does:`}
        </p>
        <ul className="mt-5 space-y-3">
          {(FULL[id] ?? []).map((item) => (
            <li className="flex items-start gap-3 text-sm leading-6" key={item}>
              <CheckCircle2 aria-hidden="true" className="mt-1 shrink-0 text-slate-600" size={16} />
              <span>{item}</span>
            </li>
          ))}
        </ul>
        <p className="mt-6 border-t border-[#ececea] pt-4 text-xs text-slate-500">All dashboard examples use demo data.</p>
      </div>
    </section>
  );
}

type SettingTab = "profile" | "project" | "notifications" | "team";
type NotifyKey = "checks" | "comments" | "resolved" | "weekly" | "news";
const NOTIFY: { id: NotifyKey; label: string; description: string }[] = [
  { id: "checks", label: "Check finished", description: "When a rule check on a revision completes." },
  { id: "comments", label: "New guide comments", description: "When your guide adds feedback." },
  { id: "resolved", label: "Checklist updates", description: "When an item resolves after a re-check." },
  { id: "weekly", label: "Weekly summary", description: "Checks, passing rules and open items, every Monday at 8 AM." },
  { id: "news", label: "Product news", description: "New ANVAY features, about once a month." },
];

function SettingsView({
  dark,
  setDark,
  onToast,
}: {
  dark: boolean;
  setDark: (dark: boolean) => void;
  onToast: (message: string) => void;
}) {
  const [tab, setTab] = useState<SettingTab>("profile");
  const [name, setName] = useState("Arjun Kulkarni");
  const [email, setEmail] = useState("arjun@demo.local");
  const [finalTitle, setFinalTitle] = useState("Campus search and report checker");
  const [miniTitle, setMiniTitle] = useState("Library seat tracker");
  const [guideEmail, setGuideEmail] = useState("rao@demo.local");
  const [invite, setInvite] = useState("");
  const [notify, setNotify] = useState<Record<NotifyKey, boolean>>({
    checks: true, comments: true, resolved: true, weekly: false, news: false,
  });

  const save = () => {
    onToast("Settings saved");
  };
  const sendInvite = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!invite.includes("@")) {
      onToast("Check the highlighted field");
      return;
    }
    onToast(`Invite sent to ${invite}`);
    setInvite("");
  };

  return (
    <section className="space-y-5">
      <header>
        <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-500">Workspace preferences</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">Settings</h1>
        <p className="mt-2 text-sm text-slate-600">Manage the details used on your reports and in the dashboard demo.</p>
      </header>
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Settings sections">
        {([
          ["profile", "Profile"],
          ["project", "Project"],
          ["notifications", "Notifications"],
          ["team", "People"],
        ] as [SettingTab, string][]).map(([id, label]) => (
          <button
            aria-selected={tab === id}
            className={`min-h-10 rounded-lg px-4 text-xs font-semibold ${tab === id ? "bg-[#171717] text-white" : "bg-white text-slate-600"}`}
            key={id}
            onClick={() => setTab(id)}
            role="tab"
            type="button"
          >
            {label}
          </button>
        ))}
      </div>
      <div className="space-y-4">
        {tab === "profile" && (
          <section className="rounded-[1.5rem] bg-white p-5 sm:p-7" aria-labelledby="profile-settings-title">
            <h2 className="text-base font-semibold" id="profile-settings-title">Profile</h2>
            <p className="mt-1 text-xs text-slate-500">How you appear to your guide and in comments.</p>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <label className="text-xs font-medium">Full name<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] px-3 text-sm" onChange={(event) => setName(event.currentTarget.value)} value={name} /></label>
              <label className="text-xs font-medium">Email<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] px-3 text-sm" onChange={(event) => setEmail(event.currentTarget.value)} type="email" value={email} /></label>
              <label className="text-xs font-medium">Role<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] bg-[#f5f5f3] px-3 text-sm" readOnly value="Student" /><span className="mt-1 block text-[10px] text-slate-500">Roles are set by the department.</span></label>
            </div>
            <h3 className="mt-7 text-sm font-semibold">Appearance</h3>
            <p className="mt-1 text-xs text-slate-500">Monochrome interface.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button aria-pressed={dark} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-[#ddd] px-3 text-xs" onClick={() => setDark(!dark)} type="button"><Moon size={14} /> Dark theme</button>
            </div>
          </section>
        )}
        {tab === "project" && (
          <>
            <section className="rounded-[1.5rem] bg-white p-5 sm:p-7">
              <h2 className="text-base font-semibold">Project details</h2>
              <p className="mt-1 text-xs text-slate-500">Used on your reports and revisions.</p>
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <label className="text-xs font-medium">Default report format<select className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] bg-white px-3 text-sm"><option>Final-year project report v1</option></select></label>
                <label className="text-xs font-medium">Time zone<select className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] bg-white px-3 text-sm"><option>India, IST (UTC+05:30)</option></select></label>
              </div>
            </section>
            <section className="grid gap-4 sm:grid-cols-2">
              <ProjectSettings title="Final-year project" reportTitle={finalTitle} setReportTitle={setFinalTitle} format="Final-year project report v1" guideEmail={guideEmail} setGuideEmail={setGuideEmail} />
              <ProjectSettings title="Mini project" reportTitle={miniTitle} setReportTitle={setMiniTitle} format="Mini project report v1" guideEmail="guide2@demo.local" />
            </section>
          </>
        )}
        {tab === "notifications" && (
          <section className="rounded-[1.5rem] bg-white p-5 sm:p-7">
            <h2 className="text-base font-semibold">Email me about</h2>
            <div className="mt-4 divide-y divide-[#ececea]">
              {NOTIFY.map((item) => (
                <label className="flex min-h-16 items-center justify-between gap-4 py-3" key={item.id}>
                  <span><span className="block text-sm font-medium">{item.label}</span><span className="mt-1 block text-xs text-slate-500">{item.description}</span></span>
                  <input aria-label={item.label} checked={notify[item.id]} className="h-5 w-5 accent-black" onChange={(event) => setNotify((current) => ({ ...current, [item.id]: event.currentTarget.checked }))} type="checkbox" />
                </label>
              ))}
            </div>
          </section>
        )}
        {tab === "team" && (
          <section className="rounded-[1.5rem] bg-white p-5 sm:p-7">
            <h2 className="text-base font-semibold">People</h2>
            <p className="mt-1 text-xs text-slate-500">4 of 10 people on your projects · 1 pending · demo data</p>
            <div className="mt-4 flex items-center justify-between border-b border-[#ececea] py-3 text-sm"><span>Arjun Kulkarni</span><span className="text-xs text-slate-500">Owner</span></div>
            <div className="mt-4 flex flex-wrap gap-2">
              <form className="flex min-w-0 flex-1 gap-2" onSubmit={sendInvite}>
                <label className="min-w-0 flex-1 text-xs font-medium">Invite a guide by email<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] px-3 text-sm" onChange={(event) => setInvite(event.currentTarget.value)} placeholder="name@college.edu" type="email" value={invite} /></label>
                <button className="mt-5 min-h-11 rounded-xl bg-[#171717] px-4 text-xs font-semibold text-white" type="submit">Invite</button>
              </form>
            </div>
            <p className="mt-3 text-xs text-slate-500">Your projects allow 10 people.</p>
          </section>
        )}
        <div className="flex justify-end gap-2">
          <button className="min-h-11 rounded-xl border border-[#ddd] bg-white px-4 text-xs font-semibold" onClick={() => onToast("Changes discarded")} type="button">Discard</button>
          <button className="min-h-11 rounded-xl bg-[#171717] px-5 text-xs font-semibold text-white hover:bg-[#333]" onClick={save} type="button">Save changes</button>
        </div>
      </div>
    </section>
  );
}

function ProjectSettings({
  title,
  reportTitle,
  setReportTitle,
  format,
  guideEmail,
  setGuideEmail,
}: {
  title: string;
  reportTitle: string;
  setReportTitle: (value: string) => void;
  format: string;
  guideEmail: string;
  setGuideEmail?: (value: string) => void;
}) {
  return (
    <fieldset className="rounded-[1.5rem] bg-white p-5">
      <legend className="px-1 text-sm font-semibold">{title}</legend>
      <label className="mt-2 block text-xs font-medium">Report title<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] px-3 text-sm" onChange={(event) => setReportTitle(event.currentTarget.value)} value={reportTitle} /></label>
      <label className="mt-4 block text-xs font-medium">Report format<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] bg-[#f5f5f3] px-3 text-sm" readOnly value={format} /></label>
      <label className="mt-4 block text-xs font-medium">Guide email<input className="mt-2 min-h-11 w-full rounded-xl border border-[#ddd] px-3 text-sm" onChange={(event) => setGuideEmail?.(event.currentTarget.value)} readOnly={!setGuideEmail} value={guideEmail} /></label>
    </fieldset>
  );
}

function DashboardHeader({
  view,
  moreOpen,
  setMoreOpen,
  notificationsOpen,
  setNotificationsOpen,
  onView,
}: {
  view: ViewId;
  moreOpen: boolean;
  setMoreOpen: (open: boolean) => void;
  notificationsOpen: boolean;
  setNotificationsOpen: (open: boolean) => void;
  onView: (id: ViewId) => void;
}) {
  const activePage = PAGES.find((page) => page.id === view);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!moreOpen) return;
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (event.target instanceof Node && !menuRef.current?.contains(event.target)) {
        setMoreOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMoreOpen(false);
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [moreOpen, setMoreOpen]);

  return (
    <div className="mb-4 flex min-h-11 items-center justify-end gap-2 sm:mb-5">
      <span className="hidden text-xs font-medium text-slate-500 sm:inline">{activePage?.label ?? "Dashboard"}</span>
      <div aria-label="People on this project: 4" className="hidden items-center -space-x-2 sm:flex">
        {[
          ["AK", "Arjun Kulkarni"],
          ["DR", "Dr. Rao"],
          ["MN", "Meera Nair"],
          ["KS", "Kiran Shetty"],
          ["SI", "Sana Iyer"],
        ].map(([initials, name], index) => (
          <span aria-label={name} className={`grid h-8 w-8 place-items-center rounded-full border-2 border-[#f3f3f1] text-[9px] font-bold text-white ${["bg-[#333]", "bg-[#676767]", "bg-[#969692]", "bg-[#525252]", "bg-[#b2b2ad]"][index]}`} key={initials} title={name}>{initials}</span>
        ))}
        <span className="ml-3 grid h-8 w-8 place-items-center rounded-full bg-white text-[10px] font-semibold">+2</span>
      </div>
      <div className="relative" ref={menuRef}>
        <button
          aria-controls="dashboard-more-menu"
          aria-expanded={moreOpen}
          aria-label="More options"
          className="grid h-10 w-10 place-items-center rounded-xl text-slate-600 hover:bg-white"
          onClick={() => {
            setMoreOpen(!moreOpen);
            setNotificationsOpen(false);
          }}
          type="button"
        >
          <MoreHorizontal aria-hidden="true" size={19} />
        </button>
        <MoreMenu onView={onView} open={moreOpen} />
      </div>
      <div className="relative">
        <button aria-expanded={notificationsOpen} aria-label="Notifications" className="relative grid h-10 w-10 place-items-center rounded-xl text-slate-600 hover:bg-white" onClick={() => { setNotificationsOpen(!notificationsOpen); setMoreOpen(false); }} type="button">
          <Bell size={18} />
          <span aria-hidden="true" className="absolute right-2 top-2 h-2 w-2 rounded-full bg-[#171717]" />
        </button>
        {notificationsOpen && (
          <div className="absolute right-0 top-12 z-40 w-[min(22rem,calc(100vw-2rem))] rounded-2xl border border-[#e0e0dc] bg-white p-3 text-[#171717] shadow-xl">
            <div className="flex items-center justify-between px-2 py-1"><h2 className="text-sm font-semibold">Notifications</h2><button aria-label="Close notifications" className="grid h-9 w-9 place-items-center rounded-xl text-[#171717] hover:bg-[#f0f0ee]" onClick={() => setNotificationsOpen(false)} type="button"><X size={15} /></button></div>
            {NOTICES.map((notice) => {
              const Icon = notice.icon;
              return <div className="flex gap-3 border-t border-[#eee] px-2 py-3" key={notice.text}><Icon aria-hidden="true" className="mt-0.5 shrink-0 text-slate-500" size={16} /><p className="min-w-0 text-xs leading-5">{notice.text}<span className="mt-0.5 block text-[10px] text-slate-500">{notice.by} ago · demo</span></p></div>;
            })}
          </div>
        )}
      </div>
      <button aria-label="Open profile settings" className="grid h-10 w-10 place-items-center rounded-xl border border-[#ddd] bg-white text-[10px] font-bold text-[#171717]" onClick={() => onView("settings")} type="button">AK</button>
    </div>
  );
}

function MoreMenu({ open, onView }: { open: boolean; onView: (id: ViewId) => void }) {
  if (!open) return null;
  return (
    <div
      className="dashboard-menu absolute right-0 top-full z-40 mt-2 max-h-[70vh] w-[min(22rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl border border-[#ddd] bg-white p-3 text-[#171717] shadow-xl"
      id="dashboard-more-menu"
      role="menu"
      aria-label="More options"
    >
      <p className="px-2 pb-2 text-[10px] font-semibold uppercase tracking-wide text-slate-500">Dashboard</p>
      <div className="grid grid-cols-2 gap-1">
        {([
          ["revisions", "Revisions", FileText],
          ["settings", "Dashboard settings", Settings],
        ] as [ViewId, string, typeof LayoutDashboard][]).map(([id, label, Icon]) => (
          <button className="dashboard-menu-item flex min-h-11 items-center gap-2 rounded-xl px-2 text-left text-xs" key={id} onClick={() => onView(id)} role="menuitem" type="button">
            <Icon aria-hidden="true" size={15} /><span>{label}</span>
          </button>
        ))}
      </div>
      <p className="px-2 pb-2 pt-3 text-[10px] font-semibold uppercase tracking-wide text-slate-500">App</p>
      <div className="grid grid-cols-2 gap-1">
        {[
          { label: "Find papers", to: "/", icon: Search },
          { label: "Report check", to: "/check", icon: FileUp },
          { label: "Projects", to: "/projects", icon: ListChecks },
          { label: "Account", to: "/account", icon: Settings },
        ].map(({ label, to, icon: Icon }) => (
          <Link className="dashboard-menu-item flex min-h-11 items-center gap-2 rounded-xl px-2 text-left text-xs" key={to} onClick={() => onView("dashboard")} role="menuitem" to={to}>
            <Icon aria-hidden="true" size={15} /><span>{label}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const { dark, setDark } = useOutletContext<AppShellOutletContext>();
  const [view, setView] = useState<ViewId>("dashboard");
  const [scope, setScope] = useState<Scope>("all");
  const [moreOpen, setMoreOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [revisions, setRevisions] = useState(INITIAL_REVISIONS);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const currentRevision = revisions.find((revision) => revision.id === selectedId);
  const activePage = PAGES.find((item) => item.id === view);

  const openView = (id: ViewId) => {
    setMoreOpen(false);
    setNotificationsOpen(false);
    if (id === "products") {
      navigate("/");
      return;
    }
    setView(id);
  };

  const advanceRevision = (revision: Revision) => {
    const currentIndex = FLOW.indexOf(revision.status);
    const next = FLOW[currentIndex + 1];
    if (!next) return;
    setRevisions((items) =>
      items.map((item) =>
        item.id === revision.id
          ? {
              ...item,
              status: next,
              guide: next === "shared" || next === "reviewed" ? "Dr. Rao" : item.guide,
              history: [{ text: STATUS_LABEL[next] === "Checked" ? "Checked" : next === "fixed" ? "Safe fixes applied (text unchanged)" : "Shared with guide", by: next === "checked" ? "ANVAY check" : next === "fixed" ? "ANVAY fix" : "You", minutes: 1 }, ...item.history],
            }
          : item,
      ),
    );
    setToast(`Revision ${revision.id} moved to ${STATUS_LABEL[next]} · demo only`);
  };

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  return (
    <div className={`anvay-dashboard ${dark ? "dashboard-dark" : ""}`}>
      <DashboardHeader
        moreOpen={moreOpen}
        notificationsOpen={notificationsOpen}
        onView={openView}
        setMoreOpen={setMoreOpen}
        setNotificationsOpen={setNotificationsOpen}
        view={view}
      />
      <div className="dashboard-width-container space-y-5">
        {view === "dashboard" && (
          <DashboardOverview
            onChecklist={() => openView("customers")}
            onRevisions={() => openView("revisions")}
            revisions={revisions}
            scope={scope}
            setScope={setScope}
          />
        )}
        {view === "revisions" && (
          <RevisionsView onSelect={setSelectedId} revisions={revisions} />
        )}
        {view === "settings" && (
          <SettingsView dark={dark} onToast={setToast} setDark={setDark} />
        )}
        {view !== "dashboard" && view !== "revisions" && view !== "settings" && (
          <LockedView id={view} />
        )}
        {activePage?.roadmap && view !== "dashboard" && (
          <p className="sr-only">This is a roadmap page.</p>
        )}
      </div>

      <RevisionDialog
        onAdvance={advanceRevision}
        onClose={() => setSelectedId(null)}
        revision={currentRevision}
      />

      {toast && (
        <div className="fixed left-1/2 top-20 z-50 flex -translate-x-1/2 items-center gap-2 rounded-xl bg-[#171717] px-4 py-3 text-xs font-medium text-white shadow-xl" role="status">
          <CheckCircle2 aria-hidden="true" size={15} /> {toast}
        </div>
      )}
    </div>
  );
}
