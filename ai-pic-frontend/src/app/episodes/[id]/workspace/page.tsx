"use client";
import { WorkspaceNavigation } from "@/components/features/episode/WorkspaceNavigation";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import {
  EpisodeWorkspaceHeader,
  WorkspaceActiveTabContent,
  type WorkflowStatus,
} from "@/components/features/episode";
import { AuthGuard, OperatorShell, OperatorState } from "@/components/shared";
import { useAlertModal } from "@/components/shared/modals/AlertModalProvider";
import { useEpisodeDetail } from "@/hooks/useEpisodeDetail";
import { useEpisodeWorkspaceController } from "@/hooks/episode/useEpisodeWorkspaceController";
import { useEpisodeWorkspaceUrlState } from "@/hooks/episode/useEpisodeWorkspaceUrlState";
import { useTimelineResolvedVideos } from "@/components/features/episode/useTimelineResolvedVideos";
import { isSingleVideoProject } from "@/utils/singleVideoProject";

export default function EpisodeWorkspacePage() {
  return (
    <AuthGuard>
      <EpisodeWorkspacePageContent />
    </AuthGuard>
  );
}

function EpisodeWorkspacePageContent() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const episodeKey = params?.id?.toString() || "";
  const { showAlert } = useAlertModal();
  const state = useEpisodeDetail({ episodeKey, showAlert });
  const {
    episode,
    scripts,
    loading,
    selectedScriptId,
    setSelectedScriptId,
    normalizedScenes,
    selectedAudioTimeline,
    selectedTimelineSpec,
    timelineSpecLoading,
    setSelectedTimelineSpec,
    selectedStoryboard,
    timingModel,
    setTimingModel,
    setGenerating,
    useAsync,
    setUseAsync,
    generateForm,
    setGenerateForm,
    setScripts,
    selectedScript,
  } = state;

  const {
    initialTab,
    urlScriptId,
    initialSelectedClipId,
    initialScriptTaskId,
  } = useEpisodeWorkspaceUrlState(searchParams, scripts.length > 0);
  const {
    resolvedVideos,
    error: resolvedVideosError,
    reloadResolvedVideos,
  } = useTimelineResolvedVideos({
    selectedTimelineSpec,
    refreshKey: selectedTimelineSpec
      ? `${selectedTimelineSpec.id}:${selectedTimelineSpec.version}`
      : null,
  });
  const workflowStatus: WorkflowStatus = {
    script: scripts.length > 0 ? "ready" : "pending",
    timeline:
      selectedTimelineSpec || selectedAudioTimeline ? "ready" : "pending",
    storyboard: selectedStoryboard ? "ready" : "pending",
  };

  const {
    activeTab,
    orderedScripts,
    regenerating,
    scriptTask,
    handleTabChange,
    handleScriptChange,
    handleNavigateBack,
    handleGenerateScript,
    handleGenerateTimeline,
    handleOpenStoryboard,
    handleRegenerateScript,
    storyboardActionLabel,
  } = useEpisodeWorkspaceController({
    episodeKey,
    router,
    initialTab,
    urlScriptId,
    initialScriptTaskId: loading ? null : initialScriptTaskId,
    initialSelectedClipId,
    episode,
    scripts,
    selectedTimelineSpec,
    selectedScriptId,
    setSelectedScriptId,
    setScripts,
    generateForm,
    useAsync,
    setGenerating,
    showAlert,
    regenerateScriptId: selectedScript?.id ?? null,
  });

  if (
    loading ||
    !episode ||
    (timelineSpecLoading && initialTab === "timeline")
  ) {
    const missing = !loading && !episode;
    return (
      <OperatorShell title="视频编辑" compactNavigation>
        <OperatorState
          title={missing ? "剧集不存在" : "加载剧集工作台…"}
          tone={missing ? "red" : "neutral"}
          action={
            missing ? (
              <button onClick={handleNavigateBack}>返回项目</button>
            ) : null
          }
        />
      </OperatorShell>
    );
  }
  return (
    <OperatorShell
      title="视频编辑"
      rightSlot={
        <WorkspaceNavigation
          active={activeTab}
          select={handleTabChange}
          back={handleNavigateBack}
        />
      }
      compactNavigation
    >
      <div className="space-y-3">
        <EpisodeWorkspaceHeader
          episode={episode}
          script={selectedScript}
          scripts={orderedScripts}
          selectedScriptId={selectedScriptId}
          workflowStatus={workflowStatus}
          resolvedVideos={resolvedVideos}
          activeTab={activeTab}
          onTabChange={handleTabChange}
          onGenerateTimeline={handleGenerateTimeline}
          onSelectScript={handleScriptChange}
          storyboardActionLabel={storyboardActionLabel}
          onOpenStoryboard={handleOpenStoryboard}
          singleVideoProject={isSingleVideoProject(episode)}
        />
        <WorkspaceActiveTabContent
          activeTab={activeTab}
          episode={episode}
          episodeKey={episodeKey}
          orderedScripts={orderedScripts}
          selectedScriptId={selectedScriptId}
          selectedScript={selectedScript}
          scriptSceneCount={selectedScript?.scenes?.length}
          selectedTimelineSpec={selectedTimelineSpec}
          onTimelineUpdated={setSelectedTimelineSpec}
          resolvedVideos={resolvedVideos}
          resolvedVideosError={resolvedVideosError}
          reloadResolvedVideos={reloadResolvedVideos}
          initialSelectedClipId={initialSelectedClipId}
          selectedAudioTimeline={selectedAudioTimeline}
          selectedStoryboard={selectedStoryboard}
          normalizedScenes={normalizedScenes}
          timingModel={timingModel}
          setTimingModel={setTimingModel}
          generateForm={generateForm}
          setGenerateForm={setGenerateForm}
          formats={state.formats}
          languages={state.languages}
          useAsync={useAsync}
          setUseAsync={setUseAsync}
          promptPreview={state.promptPreview}
          setPromptPreview={state.setPromptPreview}
          generating={state.generating}
          regenerating={regenerating}
          scriptTask={scriptTask}
          hasStoryboard={workflowStatus.storyboard === "ready"}
          showAlert={showAlert}
          onGenerateScript={handleGenerateScript}
          onRegenerateScript={
            selectedScript ? handleRegenerateScript : undefined
          }
        />
      </div>
    </OperatorShell>
  );
}
