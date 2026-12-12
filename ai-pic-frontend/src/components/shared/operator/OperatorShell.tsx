"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { StudioSidebar } from "./StudioSidebar";
import { StudioSearch } from "./StudioSearch";
import {
  operatorShellActionsClass,
  operatorShellHeaderClass,
  operatorShellMainClass,
} from "./OperatorShellLayout";

export { productionNavItems, type OperatorNavItem } from "./studioNavigation";

type ShellProps = {
  children: ReactNode;
  title?: string;
  subtitle?: string;
  breadcrumb?: string[];
  mode?: "production" | "admin";
  compactNavigation?: boolean;
  showGlobalSearch?: boolean;
  rightSlot?: ReactNode;
  userLabel?: string;
  onLogout?: () => void;
};

function useAccount(userLabel?: string, onLogout?: () => void) {
  const router = useRouter();
  const [username, setUsername] = useState("用户");
  useEffect(() => {
    try {
      const account = JSON.parse(localStorage.getItem("user_info") || "{}");
      if (typeof account?.username === "string" && account.username)
        setUsername(account.username);
    } catch {
      /* A missing profile does not prevent signing out. */
    }
  }, []);
  const logout = () => {
    if (onLogout) return onLogout();
    localStorage.removeItem("auth_token");
    localStorage.removeItem("user_info");
    router.push("/login");
  };
  return { username: userLabel || username, logout };
}

function ShellHeader({
  title,
  subtitle,
  breadcrumb,
  rightSlot,
  showGlobalSearch = true,
  mode,
  compactNavigation: compact = false,
  onMenu,
}: Omit<ShellProps, "children"> & { onMenu: () => void }) {
  const last = breadcrumb?.at(-1);
  const heading = title || last || "工作台";
  const detail =
    breadcrumb && breadcrumb.length > 2 && last !== title && !compact
      ? last
      : subtitle;
  return (
    <header className={operatorShellHeaderClass(compact)}>
      <button
        type="button"
        className="mr-2 grid size-8 shrink-0 place-items-center rounded-md hover:bg-gray-100 lg:hidden"
        onClick={onMenu}
        aria-label="打开导航"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="size-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        >
          <path d="M3 5h18M3 12h18M3 19h18" />
        </svg>
      </button>
      <div
        className={
          "mr-auto min-w-0 flex-1 " +
          (compact && rightSlot ? "max-sm:sr-only" : "")
        }
      >
        <h1
          className={`truncate font-semibold tracking-tight ${
            compact ? "text-sm" : "text-lg"
          }`}
        >
          {heading}
        </h1>
        {detail && (
          <p className="truncate text-xs text-slate-500 max-sm:hidden">
            {detail}
          </p>
        )}
      </div>
      <div className={operatorShellActionsClass(compact)}>
        {rightSlot ??
          (showGlobalSearch && mode !== "admin" ? <StudioSearch /> : null)}
      </div>
    </header>
  );
}

export function OperatorShell({ children, ...props }: ShellProps) {
  const path = usePathname();
  const drawer = useRef<HTMLDialogElement>(null);
  const compact = props.compactNavigation ?? false;
  const account = useAccount(props.userLabel, props.onLogout);
  const sidebar = { path, admin: props.mode === "admin", ...account };
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <aside
        className={`fixed inset-y-0 left-0 z-40 hidden border-r border-gray-200 lg:block ${
          compact ? "w-14" : "w-56"
        }`}
      >
        <StudioSidebar {...sidebar} compact={compact} />
      </aside>
      <dialog
        aria-label="工作室导航"
        ref={drawer}
        onClick={(e) => {
          if (e.target === e.currentTarget) drawer.current?.close();
        }}
        className="m-0 h-dvh max-h-dvh w-72 max-w-[90vw] text-foreground backdrop:bg-slate-950/35"
      >
        <StudioSidebar {...sidebar} close={() => drawer.current?.close()} />
      </dialog>
      <div className={compact ? "lg:pl-14" : "lg:pl-56"}>
        <ShellHeader {...props} onMenu={() => drawer.current?.showModal()} />
        <main className={operatorShellMainClass(compact)}>{children}</main>
      </div>
    </div>
  );
}
