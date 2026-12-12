"use client";

import {
  useEffect,
  useMemo,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import { voiceAPI } from "@/utils/api/endpoints";
import type { VoiceConfig, VoiceEnums, VoiceList } from "@/utils/api/types";
import {
  buildDefaultVoiceSettings,
  buildVoiceOptions,
  mergeVoiceSettings,
} from "./useVirtualIPDetailVoiceUtils";

interface Options {
  voiceConfig: VoiceConfig;
  setVoiceConfig: Dispatch<SetStateAction<VoiceConfig>>;
  enabled?: boolean;
}

export function useVoiceConfigOptions({
  voiceConfig,
  setVoiceConfig,
  enabled = true,
}: Options) {
  const [voiceEnums, setVoiceEnums] = useState<VoiceEnums | null>(null);
  const [source, setSource] = useState<{
    key: string;
    list: VoiceList | null;
  } | null>(null);
  const { provider, voice_id: voiceId } = voiceConfig;
  const voiceTypeFilter = voiceConfig.voice_type || "system";
  const key = JSON.stringify([provider, voiceTypeFilter]);
  const voiceLoading = !!(enabled && provider && source?.key !== key);
  const list = enabled && source?.key === key ? source.list : null;

  useEffect(() => {
    if (!enabled || voiceEnums) return;
    let active = true;
    void voiceAPI
      .getEnums()
      .then((res) => {
        if (active && res.success && res.data) setVoiceEnums(res.data);
      })
      .catch((error) => console.error("加载音色配置失败", error));
    return () => {
      active = false;
    };
  }, [enabled, voiceEnums]);

  const configured = Boolean(
    provider || voiceId || voiceConfig.model || voiceConfig.voice_type,
  );
  useEffect(() => {
    if (!voiceEnums || !configured || !enabled) return;
    const defaults = buildDefaultVoiceSettings(voiceEnums);
    setVoiceConfig((prev) => mergeVoiceSettings(prev, defaults));
  }, [configured, enabled, setVoiceConfig, voiceEnums]);

  useEffect(() => {
    if (!enabled || !provider) return;
    let active = true;
    void voiceAPI
      .getVoices({ voice_type: voiceTypeFilter, provider })
      .then((res) => {
        if (active)
          setSource({ key, list: res.success && res.data ? res.data : null });
      })
      .catch(() => {
        if (active) setSource({ key, list: null });
      });
    return () => {
      active = false;
    };
  }, [enabled, key, provider, voiceTypeFilter]);

  const voiceOptions = useMemo(
    () => buildVoiceOptions(list, voiceTypeFilter, voiceEnums?.system_voices),
    [list, voiceTypeFilter, voiceEnums?.system_voices],
  );

  useEffect(() => {
    const first = voiceOptions[0];
    if (!enabled || !provider || voiceId || !first || voiceLoading) return;
    setVoiceConfig((prev) =>
      prev.voice_id ? prev : { ...prev, voice_id: first.value },
    );
  }, [enabled, provider, voiceId, voiceOptions, voiceLoading, setVoiceConfig]);

  function setVoiceTypeFilter(value: string) {
    setVoiceConfig((prev) => ({
      ...prev,
      voice_type: value,
      voice_id: undefined,
      display_name: undefined,
      sample_url: undefined,
    }));
  }

  return {
    voiceEnums,
    voiceTypeFilter,
    setVoiceTypeFilter,
    voiceOptions,
    voiceLoading,
  };
}
