"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import {
  OperatorPanel,
  OperatorMainCanvas,
  OperatorShell,
  OperatorState,
  OperatorWorkspace,
  operatorButtonClass,
} from "@/components/shared";
import { useAlertModal } from "@/components/shared/modals/AlertModalProvider";
import {
  VirtualIPAdditionalInfoSection,
  VirtualIPEnvironmentPanel,
  VirtualIPInfoSection,
  VirtualIPImageManager,
  VoiceSettingsPanel,
} from "@/components/features";
import { VirtualIPReadinessWarnings } from "@/components/features/virtual-ip-detail/VirtualIPReadinessWarnings";
import { VirtualIPMemorySummaryCard } from "@/components/features/virtual-ip-detail/VirtualIPMemorySummaryCard";
import { useVirtualIPDetail } from "@/hooks/useVirtualIPDetail";
import {
  VirtualIPBackgroundStorySection,
  VirtualIPInspectorPanel,
  VirtualIPMetaStrip,
  VirtualIPProductionNotice,
} from "./VirtualIPDetailPageParts";

export default function VirtualIPDetail() {
  const params = useParams();
  const router = useRouter();
  const { showAlert } = useAlertModal();
  const ipKey = params?.id?.toString() || "";
  const editFormId = "virtual-ip-edit-form";
  const [linkedEnvironmentCount, setLinkedEnvironmentCount] = useState(0);
  const state = useVirtualIPDetail({ ipKey, showAlert, router });
  const {
    virtualIP,
    loading,
    editing,
    setEditing,
    editForm,
    setEditForm,
    voiceEnums,
    voiceTypeFilter,
    setVoiceTypeFilter,
    voiceSettings,
    setVoiceSettings,
    voicePreviewText,
    setVoicePreviewText,
    voiceLoading,
    previewLoading,
    previewAudioUrl,
    voiceOptions,
    handleUpdateIP,
    handleDeleteIP,
    addTag,
    removeTag,
    handlePreviewVoice,
  } = state;

  if (loading) {
    return (
      <OperatorShell
        title="角色详情"
        subtitle="加载 IP 资产..."
        breadcrumb={["工作室", "虚拟角色", "加载中"]}
      >
        <OperatorState title="加载 IP 资产..." />
      </OperatorShell>
    );
  }

  if (!virtualIP) {
    return (
      <OperatorShell
        title="角色详情"
        subtitle="角色资料与制作素材"
        breadcrumb={["工作室", "虚拟角色"]}
      >
        <OperatorState
          title="未找到 IP"
          tone="red"
          action={
            <Link
              href="/virtual-ip"
              className={operatorButtonClass("secondary")}
            >
              返回虚拟角色
            </Link>
          }
        />
      </OperatorShell>
    );
  }

  return (
    <OperatorShell
      title="角色详情"
      subtitle="角色资料与制作素材"
      breadcrumb={["工作室", "虚拟角色", virtualIP.name]}
    >
      <div className="space-y-5">
        <VirtualIPProductionNotice
          roleId={virtualIP.id}
          editing={editing}
          setEditing={setEditing}
          editFormId={editFormId}
        />
        <VirtualIPReadinessWarnings readiness={virtualIP.readiness} />

        <OperatorWorkspace
          variant="main-inspector"
          main={
            <OperatorMainCanvas className="space-y-5">
              <OperatorPanel id="ip-profile">
                <VirtualIPInfoSection
                  virtualIP={virtualIP}
                  editing={editing}
                  editForm={editForm}
                  setEditForm={setEditForm}
                  onSubmit={handleUpdateIP}
                  addTag={addTag}
                  removeTag={removeTag}
                  formId={editFormId}
                />
                <VirtualIPBackgroundStorySection
                  virtualIP={virtualIP}
                  editing={editing}
                  editForm={editForm}
                  setEditForm={setEditForm}
                />
                <VirtualIPAdditionalInfoSection
                  virtualIP={virtualIP}
                  editing={editing}
                  editForm={editForm}
                  setEditForm={setEditForm}
                />
                <VirtualIPMetaStrip virtualIP={virtualIP} />
              </OperatorPanel>
              <OperatorPanel id="ip-voice">
                <VoiceSettingsPanel
                  editing={editing}
                  voiceEnums={voiceEnums}
                  voiceTypeFilter={voiceTypeFilter}
                  setVoiceTypeFilter={setVoiceTypeFilter}
                  voiceSettings={voiceSettings}
                  setVoiceSettings={setVoiceSettings}
                  voicePreviewText={voicePreviewText}
                  setVoicePreviewText={setVoicePreviewText}
                  voiceLoading={voiceLoading}
                  previewLoading={previewLoading}
                  previewAudioUrl={previewAudioUrl}
                  voiceOptions={voiceOptions}
                  onPreviewVoice={handlePreviewVoice}
                />
              </OperatorPanel>
              <div>
                <VirtualIPEnvironmentPanel
                  virtualIP={virtualIP}
                  onLinkedCountChange={setLinkedEnvironmentCount}
                />
              </div>
            </OperatorMainCanvas>
          }
          inspector={
            <VirtualIPInspectorPanel
              virtualIP={virtualIP}
              linkedEnvironmentCount={linkedEnvironmentCount}
              onDelete={handleDeleteIP}
            />
          }
        />

        <VirtualIPImageManager virtualIPKey={ipKey} virtualIP={virtualIP} />
        <VirtualIPMemorySummaryCard virtualIpId={virtualIP.business_id} />
      </div>
    </OperatorShell>
  );
}
