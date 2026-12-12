"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AuthGuard,
  operatorInputClass,
  OperatorShell,
  operatorButtonClass,
} from "@/components/shared";
import {
  EnvironmentCreateOverlay,
  EnvironmentList,
} from "@/components/features";
import { storyStructureAPI } from "@/utils/api/endpoints";
import type { Environment } from "@/utils/api/types";
import { useAlertModal } from "@/components/shared/modals/AlertModalProvider";
import { useListPagination } from "@/hooks/useListPagination";

function EnvironmentsPageContent() {
  const router = useRouter();
  const { showAlert } = useAlertModal();
  const [list, setList] = useState<Environment[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [query, setQuery] = useState("");
  const filtered = list.filter((env) =>
    [env.name, env.category, ...(env.tags || [])]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  const pagination = useListPagination(filtered);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      const res = await storyStructureAPI.listEnvironments();
      if (res.success && res.data) {
        setList(res.data);
      } else {
        showAlert({ message: res.error || "加载环境失败", variant: "error" });
      }
    } catch (e) {
      console.error(e);
      showAlert({ message: "加载环境失败", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [showAlert]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDelete = (env: Environment) => {
    showAlert({
      title: "确认删除环境",
      message: "删除后引用该环境的场景将失去关联，确定删除吗？",
      variant: "warning",
      confirmText: "删除",
      onConfirm: async () => {
        try {
          const res = await storyStructureAPI.deleteEnvironment(env.id);
          if (res.success) {
            setList((prev) => prev.filter((item) => item.id !== env.id));
            showAlert({ message: "删除成功", variant: "success" });
          } else {
            showAlert({ message: res.error || "删除失败", variant: "error" });
          }
        } catch (e) {
          console.error(e);
          showAlert({ message: "删除失败", variant: "error" });
        }
      },
    });
  };

  return (
    <OperatorShell title="场景环境">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <input
          type="search"
          aria-label="搜索场景"
          placeholder="搜索名称、类别或标签"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            pagination.resetPage();
          }}
          className={operatorInputClass("h-10! w-full sm:w-72 text-sm!")}
        />
        <button
          onClick={() => setShowCreateForm(true)}
          className={operatorButtonClass("primary", "h-10!")}
        >
          ＋ 新建场景
        </button>
      </div>
      <EnvironmentList
        searching={!!query.trim()}
        loading={loading}
        list={pagination.items}
        onRefresh={() => void load()}
        onManage={(env) =>
          router.push(`/environments/${env.business_id || env.id}`)
        }
        onDelete={handleDelete}
        pagination={pagination}
      />

      <EnvironmentCreateOverlay
        open={showCreateForm}
        onClose={() => setShowCreateForm(false)}
        onCreated={(env) => {
          setQuery("");
          setList((prev) => [env, ...prev]);
          router.push("/environments/" + (env.business_id || env.id));
        }}
      />
    </OperatorShell>
  );
}

export default function EnvironmentsPage() {
  return (
    <AuthGuard>
      <EnvironmentsPageContent />
    </AuthGuard>
  );
}
