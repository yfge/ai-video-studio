"use client";
import { useState, useEffect } from "react";
import { readMedia, mediaPath, audioPeaks } from "./mvMedia";
import type { TimelineClip } from "@/utils/api/types";

export function usePlayback(path: string) {
  const [result, setResult] = useState({ path: "", url: "", error: "" });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    let url = "";
    readMedia(path, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        url = URL.createObjectURL(blob);
        setResult({ path, url, error: "" });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setResult({ path, url: "", error: error.message });
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [path]);
  return result.path === path ? result : { path, url: "", error: "" };
}

export function usePosters(clips: TimelineClip[]) {
  const [images, setImages] = useState<Record<string, string>>({});
  useEffect(() => {
    const controller = new AbortController();
    const urls: string[] = [];
    const queue = clips.map((c) => mediaPath(c.asset_ref?.url)).filter(Boolean);
    async function load() {
      while (queue.length && !controller.signal.aborted) {
        const path = queue.shift()!;
        try {
          const blob = await readMedia(path, controller.signal, true);
          if (controller.signal.aborted) return;
          const url = URL.createObjectURL(blob);
          urls.push(url);
          setImages((prev) => ({ ...prev, [path]: url }));
        } catch {
          // Thumbnails are optional. Keep seeking and playback usable.
        }
      }
    }
    void load();
    void load();
    void load();
    return () => {
      controller.abort();
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [clips]);
  return images;
}

export function useWaveform(path: string) {
  const [peaks, setPeaks] = useState<number[]>([]);
  useEffect(() => {
    if (!path || typeof OfflineAudioContext === "undefined") return;
    const controller = new AbortController();
    async function load() {
      const blob = await readMedia(path, controller.signal);
      if (controller.signal.aborted || blob.size > 96 * 1024 * 1024) return;
      const audio = await new OfflineAudioContext(1, 1, 12000).decodeAudioData(
        await blob.arrayBuffer(),
      );
      if (!controller.signal.aborted)
        setPeaks(audioPeaks(audio.getChannelData(0), 280));
    }
    void load().catch(() => {
      /* A codec without browser support can still render on the server. */
    });
    return () => controller.abort();
  }, [path]);
  return peaks;
}
