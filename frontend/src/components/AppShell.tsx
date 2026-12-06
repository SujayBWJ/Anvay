import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ClipboardCheck,
  FileText,
  FolderKanban,
  GraduationCap,
  LayoutDashboard,
  Lightbulb,
  ListChecks,
  MoreHorizontal,
  ShieldCheck,
  Upload,
  UserRound,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import type { Me } from "../api/types";
import { demoProject, subjects } from "../mocks/fixtures";

interface AppShellProps {
  user: Me;
}

export interface AppShellOutletContext {
  dark: boolean;
  setDark: (dark: boolean) => void;
}

interface NavigationItem {
  label: string;
  to: string;
  icon: typeof BookOpen;
}

const primaryItems: NavigationItem[] = [
  { label: "Find", to: "/", icon: BookOpen },
  { label: "Report check", to: "/check", icon: ClipboardCheck },
  { label: "Projects", to: "/projects", icon: FolderKanban },
  { label: "Insights", to: `/subjects/${subjects[0].id}/insights`, icon: Lightbulb },
  { label: "Drafts", to: `/projects/${demoProject.id}/drafts`, icon: FileText },
  { label: "Contribute", to: "/contribute", icon: Upload },
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
];

const accountItem: NavigationItem = {
  label: "Account",
  to: "/account",
  icon: UserRound,
};

const guideItem: NavigationItem = {
  label: "Guide workspace",
  to: "/guide",
  icon: GraduationCap,
};

const adminItems: NavigationItem[] = [
  { label: "Report profiles", to: "/admin/profiles", icon: ListChecks },
  { label: "Moderation", to: "/admin/moderation", icon: ShieldCheck },
];

function NavigationLink({
  item,
  onNavigate,
}: {
  item: NavigationItem;
  onNavigate?: () => void;
}) {
  const Icon = item.icon;

  return (
    <NavLink
      aria-label={item.label}
      className={({ isActive }) =>
        `flex min-h-11 min-w-0 items-center gap-2 rounded-lg px-3 text-xs font-medium transition-colors ${
          isActive
            ? "bg-[#171717] text-white"
            : "text-slate-600 hover:bg-[#f3f3f1] hover:text-ink"
        }`
      }
      onClick={onNavigate}
      to={item.to}
    >
      <Icon aria-hidden="true" className="shrink-0" size={18} strokeWidth={1.8} />
      <span className="truncate">{item.label}</span>
    </NavLink>
  );
}

export function AppShell({ user }: AppShellProps) {
  const isGuide = user.roles.includes("guide");
  const isAdmin = user.roles.includes("admin");
  const [dark, setDark] = useState(
    () => window.localStorage.getItem("anvay-theme") === "dark",
  );
  const [moreOpen, setMoreOpen] = useState(false);
  const navigationRef = useRef<HTMLElement>(null);

  useEffect(() => {
    window.localStorage.setItem("anvay-theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    if (!moreOpen) return;

    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMoreOpen(false);
    };
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (
        event.target instanceof Node &&
        !navigationRef.current?.contains(event.target)
      ) {
        setMoreOpen(false);
      }
    };

    document.addEventListener("keydown", closeOnEscape);
    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => {
      document.removeEventListener("keydown", closeOnEscape);
      document.removeEventListener("pointerdown", closeOnOutsideClick);
    };
  }, [moreOpen]);

  const moreItems = [
    ...primaryItems.slice(3, 6),
    ...(isGuide ? [guideItem] : []),
    ...(isAdmin ? adminItems : []),
  ];
  const floatingItems = [
    primaryItems[0],
    primaryItems[1],
    primaryItems[2],
    primaryItems[6],
    accountItem,
  ];

  return (
    <div
      className={`min-h-screen ${dark ? "app-theme-dark" : "bg-paper text-ink"}`}
    >
      <header className="sticky top-0 z-30 flex min-h-16 items-center border-b border-line bg-white px-4 sm:px-6">
        <NavLink aria-label="ANVAY home" className="flex items-center gap-2" to="/">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-[#171717] text-white">
            <LayoutDashboard aria-hidden="true" size={18} />
          </span>
          <span className="text-sm font-bold tracking-[0.16em]">ANVAY</span>
        </NavLink>
      </header>

      <main className="mx-auto max-w-screen-2xl px-4 pb-32 pt-6 sm:px-6 lg:px-6 lg:pt-9">
        <Outlet context={{ dark, setDark } satisfies AppShellOutletContext} />
      </main>

      <nav
        aria-label="Primary navigation"
        className="app-floating-nav relative grid grid-cols-6 gap-0.5 rounded-2xl border border-line bg-white/95 p-1.5 shadow-[0_8px_32px_rgba(0,0,0,0.12)] backdrop-blur"
        ref={navigationRef}
      >
        {moreOpen && (
          <div className="absolute bottom-[calc(100%+0.75rem)] right-0 z-50 w-[min(22rem,calc(100vw-1.5rem))] rounded-2xl border border-line bg-white p-2 text-ink shadow-xl">
            <nav aria-label="More navigation" className="grid gap-1">
              {moreItems.map((item) => (
                <NavigationLink
                  item={item}
                  key={item.to}
                  onNavigate={() => setMoreOpen(false)}
                />
              ))}
            </nav>
          </div>
        )}
        {floatingItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              aria-label={item.label}
              className={({ isActive }) =>
                `flex min-h-12 min-w-0 flex-col items-center justify-center gap-1 rounded-lg px-1 text-[9px] font-medium transition-colors ${
                  isActive
                    ? "bg-[#171717] text-white"
                    : "text-slate-600 hover:bg-[#f3f3f1] hover:text-ink"
                }`
              }
              key={item.to}
              onClick={() => setMoreOpen(false)}
              to={item.to}
            >
              <Icon aria-hidden="true" size={18} strokeWidth={1.8} />
              <span className="truncate">{item.label === "Report check" ? "Check" : item.label}</span>
            </NavLink>
          );
        })}
        <button
          aria-expanded={moreOpen}
          aria-haspopup="true"
          className={`flex min-h-12 min-w-0 flex-col items-center justify-center gap-1 rounded-lg px-1 text-[9px] font-medium transition-colors ${
            moreOpen
              ? "bg-[#171717] text-white"
              : "text-slate-600 hover:bg-[#f3f3f1] hover:text-ink"
          }`}
          onClick={() => setMoreOpen((open) => !open)}
          type="button"
        >
          <MoreHorizontal aria-hidden="true" size={18} strokeWidth={1.8} />
          <span>More</span>
        </button>
      </nav>
    </div>
  );
}
