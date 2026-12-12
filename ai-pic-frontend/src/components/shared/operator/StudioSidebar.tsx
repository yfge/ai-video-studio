import Link from "next/link";
import { OperatorShellNavIcon } from "./OperatorShellNavIcon";
import {
  adminNavItems,
  productionNavItems,
  isActivePage,
  type OperatorNavItem,
} from "./studioNavigation";

export function StudioMark() {
  return (
    <span
      aria-hidden="true"
      className="grid size-8 shrink-0 rotate-12 place-items-center rounded-[9px] bg-blue-600 text-white shadow-sm"
    >
      <svg
        className="size-5 -rotate-12"
        viewBox="0 0 24 24"
        fill="currentColor"
      >
        <path d="M7 5.8c0-1.5 1.6-2.4 2.9-1.6l10 6.2a1.9 1.9 0 0 1 0 3.2l-10 6.2A1.9 1.9 0 0 1 7 18.2Z" />
      </svg>
    </span>
  );
}

type SidebarProps = {
  path: string;
  admin: boolean;
  compact?: boolean;
  username: string;
  logout: () => void;
  close?: () => void;
};

function NavLink({
  item,
  active,
  compact,
  close,
}: {
  item: OperatorNavItem;
  active: boolean;
  compact?: boolean;
  close?: () => void;
}) {
  return (
    <Link
      href={item.href}
      title={item.label}
      aria-label={item.label}
      aria-current={active ? "page" : undefined}
      onClick={close}
      className={`flex h-11 items-center gap-3 rounded-lg text-sm font-medium transition-colors ${
        compact ? "justify-center" : "px-4"
      } ${
        active
          ? "bg-blue-100 text-blue-700"
          : "text-slate-700 hover:bg-gray-100"
      }`}
    >
      <OperatorShellNavIcon
        aria-hidden="true"
        className="size-5 shrink-0"
        name={item.icon}
      />
      {!compact && item.label}
    </Link>
  );
}

export function StudioSidebar({
  path,
  admin,
  compact,
  username,
  logout,
  close,
}: SidebarProps) {
  const items = admin ? adminNavItems : productionNavItems;
  const name = admin ? "管理控制台" : "虚拟 IP 工作室";
  return (
    <div
      className={`flex h-full flex-col overflow-y-auto bg-white ${
        compact ? "px-1.5" : "px-3"
      }`}
    >
      <div
        className={`flex items-center ${
          compact ? "justify-center py-3" : "px-3 py-6"
        }`}
      >
        <Link
          href="/"
          onClick={close}
          aria-label="返回工作台"
          className="flex items-center gap-3 text-lg font-bold"
        >
          <StudioMark />
          {!compact && name}
        </Link>
        {close && (
          <button
            className="ml-auto size-8 text-xl"
            onClick={close}
            aria-label="关闭导航"
          >
            ×
          </button>
        )}
      </div>
      <nav className="space-y-1 py-2" aria-label={name}>
        {items.map((item) => (
          <div key={item.href}>
            {item.href === "/virtual-ip" && (
              <div className="mx-2 mt-5 mb-2 border-t border-gray-200 pt-4">
                {!compact && (
                  <span className="px-2 text-xs font-medium text-slate-500">
                    素材库
                  </span>
                )}
              </div>
            )}
            <NavLink
              item={item}
              active={isActivePage(path, item.href)}
              compact={compact}
              close={close}
            />
          </div>
        ))}
      </nav>
      <div className="mt-auto space-y-2 border-t border-gray-200 py-4">
        <div
          className="flex items-center gap-3 px-1.5 text-sm font-semibold"
          title={username}
        >
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-blue-100 text-blue-700">
            {username.slice(0, 1).toUpperCase()}
          </span>
          {!compact && <span className="truncate">{username}</span>}
        </div>
        <button
          onClick={logout}
          title="退出登录"
          aria-label="退出登录"
          className="flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm text-slate-600 hover:bg-gray-100"
        >
          <svg
            aria-hidden="true"
            className="size-5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M11 3H4v18h7M9 12h12m-4-4 4 4-4 4" />
          </svg>
          {!compact && "退出登录"}
        </button>
      </div>
    </div>
  );
}
