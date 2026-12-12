"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  OperatorAdminShell,
  OperatorPanel,
  OperatorSectionHeader,
  OperatorState,
  operatorButtonClass,
} from "@/components/shared";
import { adminAPI } from "@/utils/api/endpoints";
import type { UserStatsResponse } from "@/utils/api/types";

const statItems = (stats: UserStatsResponse) => [
  { label: "总用户数", value: stats.total_users, href: "/admin/users" },
  {
    label: "活跃用户",
    value: stats.active_users,
    href: "/admin/users?status=approved",
  },
  {
    label: "待审批",
    value: stats.pending_approval,
    href: "/admin/users?status=pending",
    tone: "amber" as const,
  },
  {
    label: "暂停用户",
    value: stats.suspended_users,
    href: "/admin/users?status=suspended",
    tone: "red" as const,
  },
  {
    label: "管理员",
    value: stats.admin_users,
    href: "/admin/users?role=admin",
    tone: "blue" as const,
  },
  {
    label: "最近注册",
    value: stats.recent_registrations,
    tone: "green" as const,
  },
];

export default function AdminStatsPage() {
  const [stats, setStats] = useState<UserStatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await adminAPI.getUserStats();
      if (response.success && response.data) setStats(response.data);
      else setError(response.error || "获取统计数据失败");
    } catch (err) {
      console.error("加载统计数据失败:", err);
      setError("网络错误，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStats();
  }, []);

  return (
    <OperatorAdminShell title="统计数据" subtitle="用户和审批运行概览">
      <div className="space-y-4">
        <OperatorPanel>
          <OperatorSectionHeader
            title="用户统计"
            subtitle="账号、审批和权限分布"
            action={
              <button
                type="button"
                onClick={() => void loadStats()}
                className={operatorButtonClass("secondary")}
              >
                刷新
              </button>
            }
          />
          {loading ? (
            <div className="p-4">
              <OperatorState title="加载统计数据..." />
            </div>
          ) : null}
          {error ? (
            <div className="p-4">
              <OperatorState title={error} tone="red" />
            </div>
          ) : null}
          {stats ? (
            <div className="grid gap-3 p-4 md:grid-cols-3">
              {statItems(stats).map((item) => {
                const card = (
                  <div className="rounded-xl border border-gray-200 p-5">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs text-gray-500">
                        {item.label}
                      </span>
                      {item.href && (
                        <span className="text-blue-600" aria-hidden="true">
                          →
                        </span>
                      )}
                    </div>
                    <div className="mt-3 text-3xl font-semibold tabular-nums text-gray-950">
                      {item.value.toLocaleString()}
                    </div>
                  </div>
                );
                return item.href ? (
                  <Link
                    key={item.label}
                    href={item.href}
                    className="block hover:opacity-90"
                  >
                    {card}
                  </Link>
                ) : (
                  <div key={item.label}>{card}</div>
                );
              })}
            </div>
          ) : null}
        </OperatorPanel>
      </div>
    </OperatorAdminShell>
  );
}
