"use client";

import { useStudioCreation } from "@/hooks/useStudioCreation";
import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  operatorInputClass,
  OperatorShell,
  operatorButtonClass,
} from "@/components/shared";
import { useStories, type UseStoriesOptions } from "@/hooks/useStories";
import { useListPagination } from "@/hooks/useListPagination";
import type { SingleVideoProjectResponse } from "@/utils/api/types";
import { episodeWorkspaceHref } from "@/utils/routes";
import { SingleVideoProjectModal } from "./SingleVideoProjectModal";
import { StoryGenerateForm } from "./StoryGenerateForm";
import { StoryListSection } from "./StoryListSection";

export function StoryProductionBoard({
  showAlert,
}: {
  showAlert: UseStoriesOptions["showAlert"];
}) {
  const router = useRouter();
  const [showSingleVideoForm, setShowSingleVideoForm] = useState(false);
  const [role, setRole] = useState("");
  const [query, setQuery] = useState("");
  useStudioCreation("video", (id) => {
    setRole(id);
    setShowSingleVideoForm(true);
  });
  const state = useStories({ showAlert });
  const {
    stories,
    virtualIPs,
    loading,
    generating,
    showGenerateForm,
    generateForm,
    setGenerateForm,
    promptPreview,
    showPromptPreview,
    useAsync,
    setUseAsync,
    selectedGenre,
    setSelectedGenre,
    selectedStatus,
    setSelectedStatus,
    handleGenerateStory,
    handleSaveStorySeed,
    handleDeleteStory,
    handleCharacterToggle,
    handlePreviewPrompt,
    openGenerateForm,
    closeGenerateForm,
    navigateToVirtualIP,
  } = state;
  const filtered = stories.filter((story) =>
    story.title.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const pagination = useListPagination(filtered);
  const openSingleVideoProject = (project: SingleVideoProjectResponse) => {
    router.push(
      episodeWorkspaceHref(project.episode_id, {
        tab: "script",
        extraParams: project.task_id ? { taskId: project.task_id } : undefined,
      }),
    );
  };

  return (
    <OperatorShell title="视频项目">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <input
            type="search"
            aria-label="搜索项目"
            placeholder="搜索项目名称"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              pagination.resetPage();
            }}
            className={operatorInputClass("h-10! w-full sm:w-72 text-sm!")}
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={openGenerateForm}
              className={operatorButtonClass("secondary", "h-10!")}
            >
              创建系列故事
            </button>
            <button
              type="button"
              onClick={() => setShowSingleVideoForm(true)}
              className={operatorButtonClass("primary", "h-10!")}
            >
              ＋ 新建视频
            </button>
          </div>
        </div>
        <StoryListSection
          stories={pagination.items}
          searching={Boolean(query.trim() || selectedGenre || selectedStatus)}
          loading={loading}
          selectedGenre={selectedGenre}
          onSelectedGenreChange={(value) => {
            setSelectedGenre(value);
            pagination.resetPage();
          }}
          selectedStatus={selectedStatus}
          onSelectedStatusChange={(value) => {
            setSelectedStatus(value);
            pagination.resetPage();
          }}
          onDelete={handleDeleteStory}
          pagination={pagination}
        />
      </div>

      <StoryGenerateForm
        open={showGenerateForm}
        onClose={closeGenerateForm}
        virtualIPs={virtualIPs}
        generateForm={generateForm}
        setGenerateForm={setGenerateForm}
        promptPreview={promptPreview}
        showPromptPreview={showPromptPreview}
        useAsync={useAsync}
        setUseAsync={setUseAsync}
        generating={generating}
        onCharacterToggle={handleCharacterToggle}
        onPreviewPrompt={handlePreviewPrompt}
        onSubmit={handleGenerateStory}
        onSaveDraft={handleSaveStorySeed}
        onNavigateToVirtualIP={navigateToVirtualIP}
      />
      <SingleVideoProjectModal
        open={showSingleVideoForm}
        roles={virtualIPs}
        loading={loading}
        initialRole={role}
        onClose={() => {
          setShowSingleVideoForm(false);
          setRole("");
        }}
        onCreated={openSingleVideoProject}
      />
    </OperatorShell>
  );
}
