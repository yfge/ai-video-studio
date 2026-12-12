"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import {
  AuthGuard,
  OperatorShell,
  OperatorState,
  operatorButtonClass,
} from "@/components/shared";
import { scriptAPI } from "@/utils/api/endpoints";
import { scriptWorkspaceHref } from "@/utils/routes";

function ScriptRedirect() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    async function open() {
      try {
        const result = await scriptAPI.getScript(id);
        if (!active) return;
        if (!result.success || !result.data?.episode_id) {
          setError(result.error || "未找到剧本对应的剧集");
          return;
        }
        router.replace(scriptWorkspaceHref(result.data, params.get("clipId")));
      } catch {
        if (active) setError("暂时无法加载剧本");
      }
    }
    void open();
    return () => {
      active = false;
    };
  }, [id, router, params]);
  return (
    <OperatorShell title="剧本">
      {error ? (
        <OperatorState
          title={error}
          tone="red"
          action={
            <Link href="/stories" className={operatorButtonClass("secondary")}>
              返回视频项目
            </Link>
          }
        />
      ) : (
        <OperatorState title="正在打开剧本…" />
      )}
    </OperatorShell>
  );
}

export default function ScriptDetailPage() {
  return (
    <AuthGuard>
      <ScriptRedirect />
    </AuthGuard>
  );
}
