"use client";

import {
  LayoutGrid,
  Home,
  LogOut,
  Megaphone,
  Menu,
  MessageSquare,
  MessagesSquare,
  CalendarCheck,
  FileText,
  FilePenLine,
  NotebookPen,
  UserRound,
  Search,
  ShieldCheck,
  Users,
  UserPlus,
  X,
  type LucideIcon,
  ChartNoAxesColumn,
  Share2,
  Sparkles,
  History,
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";
import { usePathname } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { Logo } from "@/components/site/Logo";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { cn } from "@/lib/cn";

import { logout } from "@/lib/auth";
import { Avatar } from "./ui";
import { useWorkspace } from "./WorkspaceContext";
import { useWorkspaceSearch } from "./WorkspaceSearch";

type NavItem = { href: string; label: string; icon: LucideIcon; show: boolean; badge?: number; mention?: boolean };

const subscribe = () => () => {};
const isMac = () => /Mac|iPhone|iPad/.test(navigator.platform);

function useNav(): NavItem[][] {
  const { boot, request } = useWorkspace();
  const caps = boot?.capabilities;
  // Personal accounts have no team, so team features are not offered
  const org = boot?.workspace.kind !== "solo";
  // New team messages since the rooms were last opened, shown beside Team chat
  const [unread, setUnread] = useState({ unread: 0, mentions: 0 });
  useEffect(() => {
    if (!boot || !org) return;
    let stop = false;
    const check = () => {
      if (document.visibilityState !== "visible") return;
      request<{ unread: number; mentions: number }>("/rooms/unread/").then((r) => !stop && setUnread(r)).catch(() => undefined);
    };
    check();
    const timer = window.setInterval(check, 20_000);
    return () => {
      stop = true;
      window.clearInterval(timer);
    };
  }, [boot, org, request]);
  return [
    [
      { href: "/workspace", label: "Overview", icon: LayoutGrid, show: true },
      { href: "/workspace/chat", label: "AI chat", icon: MessageSquare, show: true },
      { href: "/workspace/team", label: "Team chat", icon: MessagesSquare, show: org, badge: unread.unread, mention: unread.mentions > 0 },
      { href: "/workspace/documents", label: "Documents", icon: FileText, show: true },
      { href: "/workspace/shared", label: "Shared with me", icon: Share2, show: true },
    ],
    [
      { href: "/workspace/notes", label: "Notes", icon: NotebookPen, show: true },
      { href: "/workspace/announcements", label: "Announcements", icon: Megaphone, show: org },
      { href: "/workspace/forms", label: "Forms and letters", icon: FilePenLine, show: true },
      { href: "/workspace/attendance", label: "Attendance", icon: CalendarCheck, show: org },
    ],
    [
      { href: "/workspace/account", label: "Account", icon: UserRound, show: true },
      { href: "/workspace/activity", label: "My activity", icon: History, show: true },
      { href: "/workspace/members", label: "Members", icon: UserPlus, show: org && !!(caps?.manage_members || caps?.invite_members) },
      { href: "/workspace/people", label: "People and roles", icon: Users, show: org && !!(caps?.manage_members || caps?.manage_roles || caps?.manage_departments) },
      { href: "/workspace/ai-settings", label: "AI settings", icon: Sparkles, show: !!caps?.manage_ai },
      { href: "/workspace/usage", label: "Usage", icon: ChartNoAxesColumn, show: !!caps?.view_usage },
      { href: "/workspace/audit", label: "Activity", icon: ShieldCheck, show: !!caps?.view_audit },
    ],
  ].map((group) => group.filter((item) => item.show)).filter((group) => group.length);
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const groups = useNav();
  const root = useRef<HTMLDivElement>(null);
  const [mark, setMark] = useState<{ top: number; height: number } | null>(null);

  const isActive = (href: string) => (href === "/workspace" ? pathname === href : pathname === href || pathname.startsWith(`${href}/`));

  // A soft block slides to the current page
  useLayoutEffect(() => {
    const el = root.current?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!el || !root.current) return setMark(null);
    // Measured from the whole list, because the links sit inside separate groups
    setMark({ top: el.getBoundingClientRect().top - root.current.getBoundingClientRect().top, height: el.offsetHeight });
  }, [pathname, groups.length]);

  return (
    <nav aria-label="Workspace" ref={root} className="relative grid content-start gap-5">
      {mark && (
        <span
          aria-hidden="true"
          className="absolute inset-x-0 top-0 rounded-[10px] bg-raised transition-[transform,height] duration-500 ease-soft"
          style={{ height: mark.height, transform: `translateY(${mark.top}px)` }}
        />
      )}
      {groups.map((group, i) => (
        <ul key={i} className={cn("relative grid gap-0.5", i > 0 && "border-t border-line pt-5")}>
          {group.map((item) => (
            <li key={item.href}>
              <TransitionLink
                href={item.href}
                onClick={onNavigate}
                aria-current={isActive(item.href) ? "page" : undefined}
                className="relative flex h-10 items-center gap-3 rounded-[10px] px-3 text-[14px] text-ink-2 transition-colors duration-150 hover:text-ink aria-[current=page]:font-medium aria-[current=page]:text-ink"
              >
                <item.icon className="size-[18px] shrink-0" strokeWidth={1.5} />
                {item.label}
                {!!item.badge && !isActive(item.href) && (
                  <span className="ml-auto min-w-5 rounded-full bg-ink px-1.5 text-center text-[12px] font-medium leading-5 text-on-ink" aria-label={`${item.badge} new`}>
                    {item.mention ? "@ " : ""}
                    {item.badge > 99 ? "99+" : item.badge}
                  </span>
                )}
              </TransitionLink>
            </li>
          ))}
        </ul>
      ))}
    </nav>
  );
}

function Account() {
  const { boot } = useWorkspace();
  const user = boot?.user;
  return (
    <div className="flex items-center gap-3 rounded-[12px] p-2">
      <Avatar name={user?.display_name ?? "Admin"} className="size-9" />
      <div className="min-w-0 flex-1 leading-tight">
        <p className="truncate text-[14px] font-medium">{user?.display_name ?? "Administrator"}</p>
        <p className="truncate text-[12px] text-ink-3">{user ? user.role.name : "Full control"}</p>
      </div>
      <button
        type="button"
        aria-label="Sign out"
        title="Sign out"
        onClick={() => {
          // A full page load, so no transition or session state from the workspace is carried to the sign-in page
          void logout().finally(() => window.location.replace("/login"));
        }}
        className="grid size-9 place-items-center rounded-[10px] text-ink-2 transition-colors hover:bg-hover hover:text-ink"
      >
        <LogOut className="size-[18px]" strokeWidth={1.5} />
      </button>
    </div>
  );
}

function Gate({ children }: { children: ReactNode }) {
  const { status } = useWorkspace();
  const { go } = useTransitionRouter();
  useEffect(() => {
    if (status === "out") go("/login", { replace: true });
    if (status === "change") go("/change-password", { replace: true });
  }, [status, go]);
  if (status !== "in") return <div className="grid min-h-dvh place-items-center" aria-busy="true" />;
  return <>{children}</>;
}

function Frame({ children }: { children: ReactNode }) {
  const { openSearch } = useWorkspaceSearch();
  const { error, refresh } = useWorkspace();
  const [drawer, setDrawer] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("docutrust.sidebar") === "closed";
    } catch {
      return false;
    }
  });
  const toggleSidebar = () =>
    setCollapsed((value) => {
      try {
        window.localStorage.setItem("docutrust.sidebar", value ? "open" : "closed");
      } catch {
        /* storage unavailable: the choice lasts until the page is reloaded */
      }
      return !value;
    });
  const mac = useSyncExternalStore(subscribe, isMac, () => false);

  return (
    <div className={cn("grid h-dvh grid-rows-[minmax(0,1fr)] lg:grid-rows-1", collapsed ? "lg:grid-cols-[minmax(0,1fr)]" : "lg:grid-cols-[272px_1fr]")}>
      <aside className={cn("hidden flex-col gap-8 border-r border-line bg-deep px-4 py-5", !collapsed && "lg:flex")} aria-hidden={collapsed}>
        <div className="px-2 pt-1">
          <Logo href="/" />
        </div>
        <div className="flex-1 overflow-y-auto">
          <Navigation />
        </div>
        <Account />
      </aside>

      <Modal open={drawer} onClose={() => setDrawer(false)} label="Menu" className="inset-y-0 left-0 m-0 h-dvh w-[min(320px,86vw)]">
        <div className="flex h-dvh flex-col gap-8 border-r border-line-strong bg-deep px-4 py-5">
          <div className="flex items-center justify-between px-2">
            <Logo href="/" />
            <button type="button" aria-label="Close menu" onClick={() => setDrawer(false)} className="grid size-9 place-items-center rounded-[10px] text-ink-2 hover:bg-hover">
              <X className="size-[18px]" strokeWidth={1.5} />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto">
            <Navigation onNavigate={() => setDrawer(false)} />
          </div>
          <Account />
        </div>
      </Modal>

      <div className="flex min-h-0 min-w-0 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line px-4 sm:px-8">
          <button
            type="button"
            aria-label="Open menu"
            onClick={() => setDrawer(true)}
            className="grid size-10 place-items-center rounded-[10px] text-ink-2 hover:bg-hover lg:hidden"
          >
            <Menu className="size-[18px]" strokeWidth={1.5} />
          </button>
          <button
            type="button"
            aria-label={collapsed ? "Show the menu" : "Hide the menu"}
            title={collapsed ? "Show the menu" : "Hide the menu"}
            aria-expanded={!collapsed}
            onClick={toggleSidebar}
            className="hidden size-10 shrink-0 place-items-center rounded-[10px] text-ink-2 transition-colors hover:bg-hover hover:text-ink lg:grid"
          >
            {collapsed ? <PanelLeftOpen className="size-[18px]" strokeWidth={1.5} /> : <PanelLeftClose className="size-[18px]" strokeWidth={1.5} />}
          </button>
          <button
            type="button"
            onClick={openSearch}
            className="flex h-10 min-w-0 max-w-[520px] flex-1 items-center gap-3 rounded-[10px] border border-line-strong px-3 text-left text-[14px] text-ink-3 transition-colors hover:bg-hover hover:text-ink"
          >
            <Search className="size-4 shrink-0" strokeWidth={1.5} />
            <span className="min-w-0 flex-1 truncate">Search documents, notes and announcements</span>
            <span className="kbd hidden sm:inline-flex" aria-hidden="true">
              {mac ? "⌘K" : "Ctrl K"}
            </span>
          </button>
          <div className="ml-auto flex items-center gap-1">
            <TransitionLink
              href="/"
              aria-label="Back to home page"
              title="Home"
              className="inline-flex h-10 items-center gap-2 rounded-[10px] px-3 text-[14px] text-ink-2 transition-colors hover:bg-hover hover:text-ink"
            >
              <Home className="size-[18px]" strokeWidth={1.5} />
              <span className="hidden sm:inline">Home</span>
            </TransitionLink>
            <ThemeToggle />
          </div>
        </header>
        {error && (
          <div role="alert" className="flex flex-wrap items-center gap-3 border-b border-line bg-danger-soft px-5 py-2.5 text-[14px] text-danger sm:px-8">
            <span className="min-w-0 flex-1">{error}</span>
            <Button size="sm" variant="secondary" onClick={refresh}>
              Try again
            </Button>
          </div>
        )}
        <main id="main" tabIndex={-1} className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain">
          {children}
        </main>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  return (
    <Gate>
      <Frame>{children}</Frame>
    </Gate>
  );
}
