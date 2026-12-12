"use client";

import { useParams } from "next/navigation";
import { OperatorShell } from "@/components/shared";
import { VirtualIPMemoryWorkspace } from "@/components/features/virtual-ip-memory/VirtualIPMemoryWorkspace";

export default function VirtualIPMemoriesPage() {
  const params = useParams();
  return (
    <OperatorShell title="角色公共记忆" subtitle="审核可供新项目使用的角色设定">
      <VirtualIPMemoryWorkspace virtualIpId={String(params?.id || "")} />
    </OperatorShell>
  );
}
