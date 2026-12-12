"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { storyAPI, virtualIPAPI } from "@/utils/api/endpoints";
import { fetchAllPages } from "@/utils/api/pagination";
import type { Story, VirtualIP } from "@/utils/api/types";
import { OperatorShellNavIcon } from "./OperatorShellNavIcon";
import { studioResults } from "./studioNavigation";

function useSearchIndex(enabled: boolean) {
  const [roles, setRoles] = useState<VirtualIP[]>([]);
  const [stories, setStories] = useState<Story[]>([]);
  const [status, setStatus] = useState("正在查找角色和项目…");
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    const timer = setTimeout(async () => {
      const [characters, projects] = await Promise.allSettled([
        fetchAllPages((skip, limit) =>
          virtualIPAPI.getVirtualIPs({ skip, limit }),
        ),
        fetchAllPages((skip, limit) => storyAPI.getStories({ skip, limit })),
      ]);
      if (!active) return;
      if (characters.status === "fulfilled") setRoles(characters.value);
      if (projects.status === "fulfilled") setStories(projects.value);
      setStatus(
        characters.status === "rejected" || projects.status === "rejected"
          ? "部分数据加载失败，请重新打开搜索重试"
          : "",
      );
    }, 180);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [enabled]);
  return { roles, stories, status };
}

function SearchContent({ close }: { close: () => void }) {
  const [query, setQuery] = useState("");
  const searching = Boolean(query.trim());
  const { roles, stories, status } = useSearchIndex(searching);
  const results = studioResults(query, roles, stories);
  return (
    <>
      <div className="flex items-center gap-3 border-b border-gray-200 px-5">
        <input
          type="search"
          autoFocus
          aria-label="搜索角色、项目或页面"
          placeholder="搜索角色、项目或页面"
          className="h-14 min-w-0 flex-1 text-base outline-none"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.nativeEvent.isComposing) {
              e.currentTarget.closest("dialog")?.querySelector("a")?.click();
            }
          }}
        />
        <button className="text-sm text-gray-500" onClick={close}>
          关闭
        </button>
      </div>
      <div className="max-h-[60dvh] overflow-y-auto p-2">
        {results.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            onClick={close}
            className="flex items-center gap-3 rounded-lg px-3 py-3 text-sm hover:bg-blue-50 focus:bg-blue-50"
          >
            <OperatorShellNavIcon
              name={item.icon}
              className="size-5 shrink-0 text-blue-600"
            />
            <span className="min-w-0 flex-1 truncate">{item.label}</span>
            <span className="text-xs text-gray-500">{item.kind}</span>
          </Link>
        ))}
        {searching && (status || !results.length) ? (
          <p role="status" className="p-4 text-sm text-gray-500">
            {status || "没有匹配的角色或项目"}
          </p>
        ) : null}
      </div>
    </>
  );
}

export function StudioSearch() {
  const ref = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const show = () => {
    setOpen(true);
    ref.current?.showModal();
  };
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k")
        return;
      if (document.querySelector("dialog[open], [aria-modal=true]")) return;
      event.preventDefault();
      show();
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  return (
    <>
      <button
        type="button"
        onClick={show}
        aria-label="搜索角色、项目或页面"
        aria-keyshortcuts="Control+k Meta+k"
        className="flex h-9 items-center gap-2 rounded-lg border border-gray-200 bg-white px-2 text-sm text-gray-500 hover:border-blue-400 sm:w-72 sm:px-3"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="size-4"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        >
          <circle cx="10" cy="10" r="7" />
          <path d="m15 15 6 6" />
        </svg>
        <span className="hidden sm:inline">搜索角色、项目或页面</span>
        <kbd className="ml-auto hidden rounded border border-gray-200 px-1.5 text-xs sm:inline">
          ⌘ K
        </kbd>
      </button>
      <dialog
        ref={ref}
        aria-label="工作室搜索"
        onClose={() => setOpen(false)}
        onKeyDown={(event) => {
          // A native search input consumes Escape to clear the query first.
          if (event.key === "Escape" && !event.nativeEvent.isComposing) {
            event.preventDefault();
            event.currentTarget.close();
          }
        }}
        onClick={(e) => {
          if (e.target === e.currentTarget) ref.current?.close();
        }}
        className="mx-auto mt-[12dvh] w-[min(94vw,540px)] rounded-2xl bg-white text-gray-950 shadow-xl backdrop:bg-slate-900/35"
      >
        {open && (
          <div>
            <SearchContent close={() => ref.current?.close()} />
          </div>
        )}
      </dialog>
    </>
  );
}
