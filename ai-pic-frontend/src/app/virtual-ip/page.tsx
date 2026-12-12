"use client";

import { useStudioCreation } from "@/hooks/useStudioCreation";
import { useRouter } from "next/navigation";
import { AuthGuard, OperatorShell } from "@/components/shared";
import { useAlertModal } from "@/components/shared/modals/AlertModalProvider";
import {
  VirtualIPCreateModal,
  VirtualIPListSection,
} from "@/components/features";
import { useVirtualIPCreateForm } from "@/hooks/useVirtualIPCreateForm";
import { useVirtualIPList } from "@/hooks/useVirtualIPList";
import { useListPagination } from "@/hooks/useListPagination";
import type { VirtualIP } from "@/utils/api/types";

function VirtualIPListContent() {
  const router = useRouter();
  const { showAlert } = useAlertModal();
  const {
    virtualIPs,
    loading,
    searchTerm,
    setSearchTerm,
    selectedTags,
    toggleTag,
    allTags,
    handleDeleteIP,
    prependVirtualIP,
  } = useVirtualIPList({ showAlert });
  const pagination = useListPagination(virtualIPs);
  const handleCreated = (virtualIP: VirtualIP) => {
    prependVirtualIP(virtualIP);
    router.push("/virtual-ip/" + virtualIP.business_id);
  };

  const {
    showCreateForm,
    setShowCreateForm,
    aiGenerating,
    aiBrief,
    setAiBrief,
    formState,
    setFormState,
    handleCreateIP,
    addTag,
    removeTag,
    runGenerateAllAI,
    handleCloseCreateForm,
  } = useVirtualIPCreateForm({ showAlert, onCreated: handleCreated });

  useStudioCreation("role", () => setShowCreateForm(true));

  return (
    <OperatorShell title="虚拟角色">
      <VirtualIPListSection
        loading={loading}
        virtualIPs={pagination.items}
        searchTerm={searchTerm}
        onSearchTermChange={(value) => {
          setSearchTerm(value);
          pagination.resetPage();
        }}
        allTags={allTags}
        selectedTags={selectedTags}
        onToggleTag={(tag) => {
          toggleTag(tag);
          pagination.resetPage();
        }}
        onOpenCreate={() => setShowCreateForm(true)}
        onDelete={handleDeleteIP}
        pagination={pagination}
      />

      <VirtualIPCreateModal
        open={showCreateForm}
        onClose={handleCloseCreateForm}
        onSubmit={handleCreateIP}
        showAlert={showAlert}
        aiBrief={aiBrief}
        setAiBrief={setAiBrief}
        aiGenerating={aiGenerating}
        onGenerateAI={runGenerateAllAI}
        formState={formState}
        setFormState={setFormState}
        addTag={addTag}
        removeTag={removeTag}
      />
    </OperatorShell>
  );
}

export default function VirtualIPList() {
  return (
    <AuthGuard>
      <VirtualIPListContent />
    </AuthGuard>
  );
}
