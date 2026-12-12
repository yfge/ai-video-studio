"use client";

import { useState } from "react";
import { OperatorAuthFrame, operatorButtonClass } from "@/components/shared";
import { authAPI } from "@/utils/api/endpoints";
import { isAuthenticated } from "@/utils/auth";

export default function TestAuth() {
  const [status, setStatus] = useState("检查当前登录状态和账号接口。");
  const [busy, setBusy] = useState(false);
  async function verify() {
    if (!isAuthenticated()) {
      setStatus("尚未登录，请先登录。");
      return;
    }
    setBusy(true);
    try {
      const response = await authAPI.getCurrentUser();
      setStatus(
        response.success && response.data
          ? "当前会话有效。"
          : "会话不可用，请重新登录。",
      );
    } catch {
      setStatus("暂时无法连接账号服务。");
    } finally {
      setBusy(false);
    }
  }
  return (
    <OperatorAuthFrame
      title="认证诊断"
      switchLabel="返回"
      switchHref="/login"
      switchText="登录页"
    >
      <p role="status" className="mb-4 text-sm text-gray-600">
        {status}
      </p>
      <button
        type="button"
        disabled={busy}
        onClick={verify}
        className={operatorButtonClass("primary", "w-full")}
      >
        {busy ? "检查中…" : "检查当前会话"}
      </button>
    </OperatorAuthFrame>
  );
}
