"use client";

import {
  OperatorPanel,
  OperatorPagination,
  OperatorSectionHeader,
  OperatorState,
  type OperatorPaginationModel,
  operatorSelectClass,
} from "@/components/shared";
import { GENRES, STATUSES } from "@/hooks/useStories";
import type { Story } from "@/utils/api/types";
import { StoryProjectCard } from "./StoryProjectCard";

interface StoryListSectionProps {
  stories: Story[];
  searching?: boolean;
  loading: boolean;
  selectedGenre: string;
  onSelectedGenreChange: (value: string) => void;
  selectedStatus: string;
  onSelectedStatusChange: (value: string) => void;
  onDelete: (businessId: string) => void;
  pagination?: OperatorPaginationModel;
}

export function StoryListSection({
  stories,
  searching,
  loading,
  selectedGenre,
  onSelectedGenreChange,
  selectedStatus,
  onSelectedStatusChange,
  onDelete,
  pagination,
}: StoryListSectionProps) {
  return (
    <OperatorPanel>
      <OperatorSectionHeader
        title="项目列表"
        subtitle={`${pagination?.total ?? stories.length} 个项目`}
        action={
          <StoryFilters
            selectedGenre={selectedGenre}
            onSelectedGenreChange={onSelectedGenreChange}
            selectedStatus={selectedStatus}
            onSelectedStatusChange={onSelectedStatusChange}
          />
        }
      />

      {loading ? (
        <div className="p-4">
          <OperatorState title="正在加载视频项目…" />
        </div>
      ) : stories.length === 0 && searching ? (
        <p className="p-6 text-sm text-gray-500">
          没有匹配的项目，请调整搜索词或筛选条件。
        </p>
      ) : stories.length === 0 ? (
        <div className="p-4">
          <OperatorState
            title="暂无视频项目"
            detail="选择「新建视频」制作短片，或创建系列故事。"
          />
        </div>
      ) : (
        <>
          <div className="grid gap-3 p-4 md:grid-cols-2 min-[1360px]:grid-cols-3">
            {stories.map((story) => (
              <StoryProjectCard
                key={story.business_id || story.id}
                story={story}
                onDelete={onDelete}
              />
            ))}
          </div>
          {pagination ? (
            <OperatorPagination {...pagination} itemLabel="项目" />
          ) : null}
        </>
      )}
    </OperatorPanel>
  );
}

function StoryFilters({
  selectedGenre,
  onSelectedGenreChange,
  selectedStatus,
  onSelectedStatusChange,
}: {
  selectedGenre: string;
  onSelectedGenreChange: (value: string) => void;
  selectedStatus: string;
  onSelectedStatusChange: (value: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      <select
        value={selectedGenre}
        onChange={(event) => onSelectedGenreChange(event.target.value)}
        className={operatorSelectClass("w-32")}
        aria-label="按类型筛选故事"
      >
        <option value="">全部类型</option>
        {GENRES.map((genre) => (
          <option key={genre.value} value={genre.value}>
            {genre.label}
          </option>
        ))}
      </select>
      <select
        value={selectedStatus}
        onChange={(event) => onSelectedStatusChange(event.target.value)}
        className={operatorSelectClass("w-32")}
        aria-label="按状态筛选故事"
      >
        {STATUSES.map((status) => (
          <option key={status.value} value={status.value}>
            {status.label}
          </option>
        ))}
      </select>
    </div>
  );
}
