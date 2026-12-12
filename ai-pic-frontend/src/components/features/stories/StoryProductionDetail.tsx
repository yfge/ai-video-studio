"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  isSingleVideoProject,
  projectHref,
  singleVideoProjectEpisodeId,
} from "@/utils/singleVideoProject";
import { useEffect, useState } from "react";
import {
  OperatorPanel,
  OperatorInspector,
  OperatorMainCanvas,
  OperatorSectionHeader,
  OperatorState,
  OperatorWorkspace,
  StatusPill,
  operatorButtonClass,
} from "@/components/shared";
import { useAlertModal } from "@/components/shared/modals/AlertModalProvider";
import { StoryNovelExportPanel } from "@/components/features/story-detail/StoryNovelExportPanel";
import { StoryNovelWorkflowPanel } from "@/components/features/story-detail/StoryNovelWorkflowPanel";
import { StoryReadinessPanel } from "@/components/features/story-detail/StoryReadinessPanel";
import { StoryMemoryHealthCard } from "@/components/features/story-detail/StoryMemoryHealthCard";
import { useStoryDetail } from "@/hooks/useStoryDetail";
import {
  formatStoryTime,
  hasStoryboard,
  hasTimeline,
  latestScript,
  storyDisplayText,
  storyStatus,
  storyGenre,
} from "./StoryProductionModel";
// prettier-ignore
import { CharacterChip, StoryEnvironmentCoverage, StoryOutlineSection } from "./StoryProductionDetailParts";
import { useEpisodeGenerationAnchor } from "./useEpisodeGenerationAnchor";
import { StoryDetailEpisodeGeneration } from "./StoryDetailEpisodeGeneration";
import { StoryEpisodeProductionRow } from "./StoryEpisodeProductionRow";
export function StoryProductionDetail({ storyKey }: { storyKey: string }) {
  const { showAlert } = useAlertModal();
  const state = useStoryDetail({ storyKey, showAlert });
  const {
    story,
    episodes,
    scriptsByEpisode,
    timelinesByEpisode,
    loading,
    loadingScripts,
    setGenOpen,
    refresh,
    readiness,
    readinessLoading,
    readinessError,
    quickFixLoading,
    checkReadiness,
    runQuickFix,
    storyEnvironmentLinks,
  } = state;
  const openEpisodeGeneration = useEpisodeGenerationAnchor(setGenOpen);
  const [novelTaskLocked, setNovelTaskLocked] = useState(false);
  const router = useRouter();
  const redirectTo =
    story && isSingleVideoProject(story) && singleVideoProjectEpisodeId(story)
      ? projectHref(story)
      : null;
  useEffect(() => {
    if (redirectTo) router.replace(redirectTo);
  }, [router, redirectTo]);
  if (loading || redirectTo) {
    return <OperatorState title="加载故事详情..." />;
  }
  if (!story) {
    return <OperatorState title="故事不存在或无权访问。" tone="red" />;
  }

  const linkedCharacters = story.story_characters || story.characters || [];

  return (
    <OperatorWorkspace
      variant="main-inspector"
      main={
        <OperatorMainCanvas className="space-y-5">
          <OperatorPanel className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <h2 className="text-lg font-semibold text-gray-950">
                    {story.title}
                  </h2>
                  <StatusPill
                    tone={story.status === "published" ? "green" : "gray"}
                  >
                    {storyStatus(story.status)}
                  </StatusPill>
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-gray-500">
                  <span>{storyGenre(story.genre)}</span>
                  {story.theme ? <span>{story.theme}</span> : null}
                  {story.duration_minutes ? (
                    <span>{story.duration_minutes} 分钟</span>
                  ) : null}
                  <span>更新 {formatStoryTime(story.updated_at)}</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {story.workflow_mode !== "novel_adaptation_v1" ? (
                  <button
                    type="button"
                    onClick={openEpisodeGeneration}
                    className={operatorButtonClass(
                      "primary",
                      "whitespace-nowrap",
                    )}
                  >
                    生成剧集
                  </button>
                ) : (
                  <a
                    href="#novel-workflow"
                    className={operatorButtonClass("primary")}
                  >
                    小说与改编
                  </a>
                )}
                <Link
                  className={operatorButtonClass("secondary")}
                  href="/stories"
                >
                  返回项目列表
                </Link>
              </div>
            </div>
            <p className="mt-4 line-clamp-6 max-w-3xl text-sm leading-6 text-gray-700">
              {storyDisplayText(story.synopsis, story.premise)}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {linkedCharacters.length ? (
                linkedCharacters.map((character) => (
                  <CharacterChip key={character.id} character={character} />
                ))
              ) : (
                <span className="rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-xs text-amber-700">
                  暂未关联 IP
                </span>
              )}
              <StoryEnvironmentCoverage links={storyEnvironmentLinks} />
            </div>
          </OperatorPanel>

          <OperatorPanel>
            <OperatorSectionHeader
              title="剧集"
              action={
                <span className="text-xs text-gray-500">
                  {loadingScripts ? "剧本加载中" : `共 ${episodes.length} 集`}
                </span>
              }
            />
            <div className="divide-y divide-gray-100">
              {!episodes.length && (
                <p className="p-5 text-sm text-gray-500">
                  {story.workflow_mode === "novel_adaptation_v1"
                    ? "完成改编计划后，剧集会出现在这里。"
                    : "从故事大纲生成第一集后，就可以开始写剧本。"}
                </p>
              )}
              {episodes.map((episode) => {
                const script = latestScript(scriptsByEpisode[episode.id] || []);
                const timelineReady = hasTimeline(
                  episode,
                  script,
                  timelinesByEpisode[episode.id] || [],
                );
                const storyboardReady = hasStoryboard(script);
                return (
                  <StoryEpisodeProductionRow
                    key={episode.id}
                    episode={episode}
                    script={script}
                    timelineReady={timelineReady}
                    storyboardReady={storyboardReady}
                  />
                );
              })}
            </div>
          </OperatorPanel>
          <StoryOutlineSection
            story={story}
            locked={novelTaskLocked}
            onChanged={refresh}
          />
          {story.workflow_mode === "novel_adaptation_v1" ? (
            <StoryNovelWorkflowPanel
              story={story}
              onEpisodesApplied={refresh}
              onTaskLockChange={setNovelTaskLocked}
            />
          ) : (
            <>
              <StoryNovelExportPanel story={story} />
              <StoryDetailEpisodeGeneration state={state} />
            </>
          )}
        </OperatorMainCanvas>
      }
      inspector={
        <OperatorInspector title="制作准备">
          <div className="mt-4">
            <StoryReadinessPanel
              readiness={readiness}
              loading={readinessLoading}
              error={readinessError}
              quickFixLoading={quickFixLoading}
              onRefreshReadiness={checkReadiness}
              onQuickFix={runQuickFix}
            />
          </div>
          {story.memory_mode === "story_scoped_memory_v1" ? (
            <div className="mt-5">
              <StoryMemoryHealthCard storyId={story.business_id} />
            </div>
          ) : null}
        </OperatorInspector>
      }
    />
  );
}
