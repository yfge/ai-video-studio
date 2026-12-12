"use client";

import { useParams } from "next/navigation";
import { OperatorShell } from "@/components/shared";
import { StoryMemoryWorkspace } from "@/components/features/story-memory/StoryMemoryWorkspace";

export default function StoryMemoryPage() {
  const params = useParams();
  const storyId = String(params?.id || "");
  return (
    <OperatorShell title="叙事记忆" subtitle="本项目的事件、角色成长与审核记录">
      <StoryMemoryWorkspace storyId={storyId} />
    </OperatorShell>
  );
}
