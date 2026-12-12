"use client";

import { CharacterPortrait } from "./CharacterPortrait";
import Link from "next/link";
import {
  OperatorPanel,
  OperatorPagination,
  OperatorSectionHeader,
  OperatorState,
  type OperatorPaginationModel,
  operatorButtonClass,
  operatorInputClass,
} from "@/components/shared";
import type { VirtualIP } from "@/utils/api/types";
import { resolveCreatorLabel } from "@/utils/creator";

interface VirtualIPListSectionProps {
  loading: boolean;
  virtualIPs: VirtualIP[];
  searchTerm: string;
  onSearchTermChange: (value: string) => void;
  allTags: string[];
  selectedTags: string[];
  onToggleTag: (tag: string) => void;
  onOpenCreate: () => void;
  onDelete: (bizId: string) => void;
  pagination?: OperatorPaginationModel;
}

export function VirtualIPListSection({
  loading,
  virtualIPs,
  searchTerm,
  onSearchTermChange,
  allTags,
  selectedTags,
  onToggleTag,
  onOpenCreate,
  onDelete,
  pagination,
}: VirtualIPListSectionProps) {
  return (
    <div className="space-y-5">
      <OperatorPanel>
        <OperatorSectionHeader
          title="角色库"
          subtitle={`${pagination?.total ?? virtualIPs.length} 个角色`}
          action={
            <button
              type="button"
              onClick={onOpenCreate}
              className={operatorButtonClass("primary")}
            >
              新建角色
            </button>
          }
        />
        <div className="space-y-3 p-4">
          <input
            type="text"
            placeholder="搜索角色名称、标签、创作者"
            value={searchTerm}
            onChange={(event) => onSearchTermChange(event.target.value)}
            className={operatorInputClass("w-full md:w-80")}
          />
          {allTags.length ? (
            <div className="flex flex-wrap gap-2">
              {allTags.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  aria-pressed={selectedTags.includes(tag)}
                  onClick={() => onToggleTag(tag)}
                  className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                    selectedTags.includes(tag)
                      ? "border-blue-200 bg-blue-50 text-blue-700"
                      : "border-gray-200 bg-white text-gray-600 hover:bg-gray-50"
                  }`}
                >
                  {tag}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </OperatorPanel>

      {loading ? (
        <OperatorState title="正在加载角色…" />
      ) : virtualIPs.length === 0 ? (
        <OperatorState
          title="暂无匹配的角色"
          detail="可以新建角色，或调整搜索词和标签。"
        />
      ) : (
        <>
          <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-5">
            {virtualIPs.map((ip) => (
              <IPProjectCard key={ip.business_id} ip={ip} onDelete={onDelete} />
            ))}
          </div>
          {pagination ? (
            <OperatorPagination {...pagination} itemLabel="角色" />
          ) : null}
        </>
      )}
    </div>
  );
}

function IPProjectCard({
  ip,
  onDelete,
}: {
  ip: VirtualIP;
  onDelete: (bizId: string) => void;
}) {
  return (
    <article className="min-w-0">
      <CharacterPortrait ip={ip} />
      <p className="mt-2 truncate text-xs text-slate-500">
        {resolveCreatorLabel(ip.creator)} ·{" "}
        {ip.voice_config?.voice_id ? "已设音色" : "待设音色"}
      </p>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-1">
        <Link
          href={"/stories?create=video&role=" + ip.id}
          aria-label={"用" + ip.name + "新建视频"}
          className={operatorButtonClass("secondary", "px-2!")}
        >
          新建视频
        </Link>
        <button
          type="button"
          onClick={() => onDelete(ip.business_id)}
          aria-label={"删除角色 " + ip.name}
          className="h-8 rounded-md px-1 text-xs text-slate-500 hover:text-red-700"
        >
          删除
        </button>
      </div>
    </article>
  );
}
