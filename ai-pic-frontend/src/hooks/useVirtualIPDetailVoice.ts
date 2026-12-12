"use client";

import { useCallback, useEffect, useState } from "react";
import { voiceAPI } from "@/utils/api/endpoints";
import type { VirtualIP, VoiceConfig } from "@/utils/api/types";
import {
  hexToAudioUrl,
  mergeVoiceSettings,
} from "./useVirtualIPDetailVoiceUtils";

import { useVoiceConfigOptions } from "./useVoiceConfigOptions";

type ShowAlert = (opts: {
  message: string;
  variant: "success" | "error" | "warning" | "info";
  title?: string;
  confirmText?: string;
  onConfirm?: () => void;
}) => void;

type UseVirtualIPDetailVoiceOptions = {
  showAlert: ShowAlert;
  virtualIPName?: string | null;
};

export function useVirtualIPDetailVoice({
  showAlert,
  virtualIPName,
}: UseVirtualIPDetailVoiceOptions) {
  const [voiceSettings, setVoiceSettings] = useState<VoiceConfig>({
    provider: undefined,
    model: undefined,
    voice_type: "system",
    voice_id: undefined,
  });
  const [voicePreviewText, setVoicePreviewText] = useState("");

  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewAudioUrl, setPreviewAudioUrl] = useState<string | null>(null);

  const {
    voiceEnums,
    voiceTypeFilter,
    setVoiceTypeFilter,
    voiceOptions,
    voiceLoading,
  } = useVoiceConfigOptions({
    voiceConfig: voiceSettings,
    setVoiceConfig: setVoiceSettings,
  });

  const syncVirtualIPVoice = useCallback((virtualIP: VirtualIP) => {
    setVoiceSettings((prev) =>
      mergeVoiceSettings(prev, {}, virtualIP.voice_config),
    );
    setVoicePreviewText("你好，我是" + virtualIP.name + "，很高兴认识你。");
  }, []);

  const handlePreviewVoice = async () => {
    const fallbackModel =
      voiceSettings.model ||
      voiceEnums?.defaults?.tts_model ||
      voiceEnums?.tts_models?.[0]?.value;
    const fallbackVoiceId =
      voiceSettings.voice_id ||
      voiceEnums?.defaults?.voice_id ||
      voiceOptions[0]?.value;
    const fallbackProvider =
      voiceSettings.provider || voiceEnums?.providers?.[0]?.value;

    if (!fallbackProvider) {
      showAlert({ message: "请先选择服务商", variant: "error" });
      return;
    }
    if (!fallbackModel) {
      showAlert({ message: "请先选择语音模型", variant: "error" });
      return;
    }

    if (
      fallbackModel !== voiceSettings.model ||
      fallbackVoiceId !== voiceSettings.voice_id ||
      fallbackProvider !== voiceSettings.provider
    ) {
      setVoiceSettings((prev) => ({
        ...prev,
        provider: fallbackProvider,
        model: fallbackModel,
        voice_id: fallbackVoiceId,
      }));
    }

    const text =
      voicePreviewText ||
      `你好，我是${virtualIPName || "角色"}，很高兴认识你。`;
    setPreviewLoading(true);
    try {
      const res = await voiceAPI.preview({
        text,
        model: fallbackModel,
        voice_id: fallbackVoiceId,
        provider: fallbackProvider,
        output_format: "url",
      });
      if (res.success && res.data) {
        const audioUrl =
          res.data.audio_url ||
          (res.data.audio_hex ? hexToAudioUrl(res.data.audio_hex) : null);
        if (audioUrl) {
          setPreviewAudioUrl(audioUrl);
        }
        showAlert({ message: "试听已生成", variant: "success" });
      } else {
        showAlert({
          message: `试听失败：${res.error || "未知错误"}`,
          variant: "error",
        });
      }
    } catch (error) {
      console.error("Preview failed", error);
      showAlert({ message: "试听失败，请稍后重试", variant: "error" });
    } finally {
      setPreviewLoading(false);
    }
  };

  useEffect(
    () => () => {
      if (previewAudioUrl?.startsWith("blob:"))
        URL.revokeObjectURL(previewAudioUrl);
    },
    [previewAudioUrl],
  );

  return {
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
    syncVirtualIPVoice,
    handlePreviewVoice,
  };
}
