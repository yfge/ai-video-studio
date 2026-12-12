import { useCallback, useEffect, useMemo, useState } from "react";

import { aiAPI } from "@/utils/api/endpoints";
import type { ApiResponse, AvailableModelsResponse } from "@/utils/api/types";

interface UseAvailableModelsOptions {
  modelType?: string;
  fetcher?: () => Promise<ApiResponse<AvailableModelsResponse>>;
  enabled?: boolean;
  cacheKey?: string;
}

interface UseAvailableModelsState {
  models: AvailableModelsResponse["models"];
  defaultModel: string;
  loading: boolean;
  error: string | null;
}

const modelCache = new Map<string, AvailableModelsResponse>();

const buildCacheKey = (baseKey: string, modelType?: string) => {
  return modelType ? `${baseKey}:${modelType} ` : baseKey;
};

const studioModelDefaults: Record<string, string> = {
  image: "codex:gpt-image-2.6-sunburst",
  text_to_image: "codex:gpt-image-2.6-sunburst",
  video: "volcengine:doubao-seedance-2-0-260128",
  text_to_video: "volcengine:doubao-seedance-2-0-260128",
  image_to_video: "volcengine:seedance-2.0-i2v",
  i2v: "volcengine:seedance-2.0-i2v",
  img2vid: "volcengine:seedance-2.0-i2v",
};

export function useAvailableModels(options: UseAvailableModelsOptions = {}) {
  const { modelType = "text", fetcher, enabled = true, cacheKey } = options;

  const effectiveKey = useMemo(() => {
    if (cacheKey) {
      return cacheKey;
    }
    if (fetcher) {
      return buildCacheKey("custom", modelType);
    }
    return buildCacheKey("global", modelType);
  }, [cacheKey, fetcher, modelType]);

  const cached = useMemo(() => modelCache.get(effectiveKey), [effectiveKey]);

  const [state, setState] = useState<UseAvailableModelsState>(() => ({
    models: cached?.models ?? [],
    defaultModel: cached?.default ?? "",
    loading: !cached && enabled,
    error: null,
  }));

  const load = useCallback(async () => {
    if (!enabled) {
      return;
    }
    setState((prev) => ({ ...prev, loading: true, error: null }));

    try {
      const response = fetcher
        ? await fetcher()
        : await aiAPI.getAvailableModels({ type: modelType });

      if (!response.success || !response.data) {
        throw new Error(response.error || "获取模型列表失败");
      }

      // Deduplicate models by model_id or id to prevent duplicates in dropdown
      const rawModels = response.data.models ?? [];
      const seen = new Set<string>();
      const deduplicatedModels = rawModels.filter((model) => {
        const key = model.model_id || model.id || "";
        if (!key || seen.has(key)) {
          return false;
        }
        seen.add(key);
        return true;
      });

      const preferred = studioModelDefaults[modelType];
      const selected =
        response.data.default || (seen.has(preferred) ? preferred : "");
      const deduplicatedData = {
        ...response.data,
        models: deduplicatedModels,
        default: selected,
      };
      modelCache.set(effectiveKey, deduplicatedData);
      setState({
        models: deduplicatedModels,
        defaultModel: selected,
        loading: false,
        error: null,
      });
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "获取模型列表失败";
      setState((prev) => ({ ...prev, loading: false, error: message }));
    }
  }, [effectiveKey, enabled, fetcher, modelType]);

  useEffect(() => {
    if (!enabled) {
      return;
    }
    if (modelCache.has(effectiveKey)) {
      const payload = modelCache.get(effectiveKey)!;
      setState({
        models: payload.models ?? [],
        defaultModel: payload.default ?? "",
        loading: false,
        error: null,
      });
      return;
    }
    void load();
  }, [effectiveKey, enabled, load]);

  return {
    ...state,
    refresh: load,
  };
}

export function clearAvailableModelsCache(prefix?: string) {
  if (!prefix) {
    modelCache.clear();
    return;
  }
  Array.from(modelCache.keys()).forEach((key) => {
    if (key.startsWith(prefix)) {
      modelCache.delete(key);
    }
  });
}
