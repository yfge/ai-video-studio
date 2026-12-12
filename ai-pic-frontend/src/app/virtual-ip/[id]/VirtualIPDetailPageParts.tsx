import Link from "next/link";
import type { Dispatch, SetStateAction } from "react";

import {
  OperatorInspector,
  StatusPill,
  operatorButtonClass,
  operatorInputClass,
} from "@/components/shared";
import { CollapsibleText } from "@/components/ui";
import type { EditFormState } from "@/hooks/useVirtualIPDetail";
import type { VirtualIP } from "@/utils/api/types";
import { resolveCreatorLabel } from "@/utils/creator";

export function VirtualIPProductionNotice({
  roleId,
  editing,
  editFormId,
  setEditing,
}: {
  roleId: number;
  editing: boolean;
  editFormId: string;
  setEditing: (editing: boolean) => void;
}) {
  return (
    <div className="sticky top-14 z-20 -mt-4 border-b border-gray-200 bg-background py-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link href="/virtual-ip" className={operatorButtonClass("ghost")}>
          ← 虚拟角色
        </Link>
        <div className="flex flex-wrap gap-2">
          {editing ? (
            <>
              <button
                onClick={() => setEditing(false)}
                className={operatorButtonClass("secondary")}
              >
                取消编辑
              </button>
              <button
                type="submit"
                form={editFormId}
                className={operatorButtonClass("primary")}
              >
                保存角色
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => setEditing(true)}
                className={operatorButtonClass("secondary")}
              >
                编辑角色
              </button>
              <Link
                href={"/stories?create=video&role=" + roleId}
                className={operatorButtonClass("primary")}
              >
                新建视频
              </Link>
            </>
          )}
        </div>
      </div>
      <nav
        aria-label="角色内容"
        className="mt-2 flex gap-1 overflow-x-auto text-sm font-medium"
      >
        {Object.entries({
          profile: "资料",
          voice: "音色",
          environments: "场景",
          images: "形象",
          memory: "公共记忆",
        }).map(([id, label]) => (
          <a
            key={id}
            className="whitespace-nowrap rounded-lg px-3 py-2 hover:bg-blue-100 hover:text-blue-700"
            href={"#ip-" + id}
          >
            {label}
          </a>
        ))}
      </nav>
    </div>
  );
}

export function VirtualIPBackgroundStorySection({
  virtualIP,
  editing,
  editForm,
  setEditForm,
}: {
  virtualIP: VirtualIP;
  editing: boolean;
  editForm: EditFormState;
  setEditForm: Dispatch<SetStateAction<EditFormState>>;
}) {
  if (!editing && !virtualIP.background_story) return null;
  return (
    <div className="border-b border-gray-100 p-5">
      <h3 className="mb-3 text-sm font-semibold text-gray-950">背景故事</h3>
      {editing ? (
        <textarea
          value={editForm.background_story}
          onChange={(event) =>
            setEditForm({ ...editForm, background_story: event.target.value })
          }
          className={operatorInputClass("h-auto min-h-36 w-full py-2 text-sm")}
          rows={6}
        />
      ) : virtualIP.background_story ? (
        <CollapsibleText text={virtualIP.background_story} collapsedLines={4} />
      ) : (
        <p className="text-sm text-gray-400">未填写</p>
      )}
    </div>
  );
}

export function VirtualIPMetaStrip({ virtualIP }: { virtualIP: VirtualIP }) {
  return (
    <div className="bg-gray-50/60 p-5">
      <div className="grid gap-3 text-xs text-gray-600 md:grid-cols-3">
        <MetaItem
          label="创建者"
          value={resolveCreatorLabel(virtualIP.creator)}
        />
        <MetaItem label="创建时间" value={formatDate(virtualIP.created_at)} />
        <MetaItem
          label="更新时间"
          value={virtualIP.updated_at ? formatDate(virtualIP.updated_at) : "-"}
        />
      </div>
    </div>
  );
}

function ReadinessRow({ label, ready }: { label: string; ready: boolean }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-gray-600">{label}</span>
      <StatusPill tone={ready ? "green" : "amber"}>
        {ready ? "已通过" : "待补充"}
      </StatusPill>
    </div>
  );
}

export function VirtualIPInspectorPanel({
  virtualIP,
  linkedEnvironmentCount,
  onDelete,
}: {
  virtualIP: VirtualIP;
  linkedEnvironmentCount: number;
  onDelete: () => void;
}) {
  return (
    <OperatorInspector title="制作准备" className="xl:sticky xl:top-44">
      <div className="space-y-5">
        <section>
          <div className="mt-3 space-y-3 text-sm">
            <ReadinessRow label="角色资料" ready={Boolean(virtualIP.name)} />
            <ReadinessRow
              label="背景故事"
              ready={Boolean(virtualIP.background_story)}
            />
            <ReadinessRow
              label="声音"
              ready={Boolean(virtualIP.voice_config?.voice_id)}
            />
            <ReadinessRow
              label="形象素材"
              ready={Boolean(virtualIP.default_avatar_url)}
            />
            <ReadinessRow label="关联场景" ready={linkedEnvironmentCount > 0} />
          </div>
        </section>
        <section className="border-t border-gray-200 pt-4">
          <div>
            <button
              type="button"
              onClick={onDelete}
              className="h-8 rounded-md px-2 text-xs font-medium text-red-600 hover:bg-red-50"
            >
              删除角色
            </button>
          </div>
        </section>
      </div>
    </OperatorInspector>
  );
}

const formatDate = (value: string) => new Date(value).toLocaleString("zh-CN");

function MetaItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span className="font-medium">{label}：</span>
      {value}
    </div>
  );
}
