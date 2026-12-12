"use client";

import { useParams } from "next/navigation";
import { AuthGuard, OperatorShell } from "@/components/shared";
import { StoryProductionDetail } from "@/components/features/stories/StoryProductionDetail";

function StoryDetailPageContent() {
  const params = useParams();
  const storyKey = params?.id?.toString() || "";

  return (
    <OperatorShell title="项目详情">
      <StoryProductionDetail storyKey={storyKey} />
    </OperatorShell>
  );
}

export default function StoryDetailPage() {
  return (
    <AuthGuard>
      <StoryDetailPageContent />
    </AuthGuard>
  );
}
