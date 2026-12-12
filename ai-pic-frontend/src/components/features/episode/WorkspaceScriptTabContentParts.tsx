"use client";

import {
  ModelSelector,
  OperatorModalFrame,
  OperatorTabs,
  OperatorToolbar,
  operatorButtonClass,
} from "@/components/shared";

import type { Script } from "@/utils/api/types";
import {
  SCRIPT_TABS,
  type ScriptTabId as ScriptSubTab,
} from "@/hooks/scriptTabs";

function downloadScript(script: Script) {
  const file = new Blob([script.content ?? ""], {
    type: "text/plain;charset=utf-8",
  });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = (script.title || "剧本") + ".txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export function ScriptTabToolbar({
  script,
  activeSubTab,
  setActiveSubTab,
  onOpenRegenerate,
  regenerating,
  canRegenerate,
}: {
  script: Script;
  activeSubTab: ScriptSubTab;
  setActiveSubTab: (tab: ScriptSubTab) => void;
  onOpenRegenerate: () => void;
  regenerating?: boolean;
  canRegenerate: boolean;
}) {
  return (
    <OperatorToolbar>
      <OperatorTabs
        tabs={SCRIPT_TABS.map((tab) => ({ key: tab.id, label: tab.name }))}
        active={activeSubTab}
        onChange={setActiveSubTab}
      />
      <div className="flex flex-wrap gap-2">
        <button
          className={operatorButtonClass("secondary")}
          disabled={!script.content}
          title={
            script.content ? "下载当前版本" : "当前版本没有可下载的剧本文本"
          }
          onClick={() => downloadScript(script)}
        >
          下载 TXT
        </button>
        {canRegenerate ? (
          <button
            type="button"
            onClick={onOpenRegenerate}
            disabled={regenerating}
            className={operatorButtonClass("secondary")}
          >
            {regenerating ? "重新生成中..." : "重新生成剧本"}
          </button>
        ) : null}
      </div>
    </OperatorToolbar>
  );
}

export function ScriptRegenerateModal({
  open,
  model,
  setModel,
  regenerating,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  model: string;
  setModel: (model: string) => void;
  regenerating?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  if (!open) return null;
  return (
    <OperatorModalFrame
      title="重新生成剧本"
      subtitle="会生成新版本，可能产生模型费用。"
      footer={
        <>
          <button
            type="button"
            onClick={onCancel}
            className={operatorButtonClass("secondary")}
          >
            取消
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={regenerating}
            className={operatorButtonClass("primary")}
          >
            确认重新生成
          </button>
        </>
      }
    >
      <ModelSelector
        value={model}
        onChange={setModel}
        label="选择模型"
        helperText="留空使用原有模型设置"
        allowAuto
        autoLabel="使用原有模型"
        modelType="text"
      />
    </OperatorModalFrame>
  );
}
