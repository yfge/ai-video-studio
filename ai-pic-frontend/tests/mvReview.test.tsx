import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";
import React from "react";
import { JSDOM } from "jsdom";
import MvReview from "../src/components/features/episode/mv/MvReview";
import {
  audioPeaks,
  clipIndex,
  finalCut,
  mediaPath,
  readMedia,
  timecode,
} from "../src/components/features/episode/mv/mvMedia";
import type {
  TimelineResponse,
  TimelineRenderJobResponse,
} from "../src/utils/api/types";

const dom = new JSDOM("<!doctype html><html><body></body></html>", {
  url: "http://localhost/",
});
Object.assign(globalThis, {
  window: dom.window,
  self: dom.window,
  document: dom.window.document,
  HTMLElement: dom.window.HTMLElement,
  localStorage: dom.window.localStorage,
});
dom.window.HTMLElement.prototype.scrollIntoView = () => {};

const prefix = "/api/v1/mv-assets/";
const source = prefix + "a".repeat(32) + "/";
const output = prefix + "renders/" + "f".repeat(32) + ".mp4";
const clips = ["远景", "特写"].map((text, i) => ({
  clip_id: "c" + i,
  track_type: "video",
  start_ms: i * 2500,
  end_ms: (i + 1) * 2500,
  asset_ref: { url: source + String(i).repeat(32) + ".mp4" },
  text,
}));
const stamp = { created_at: "", updated_at: "" };
const version = { episode_id: 2, script_id: 3, version: 4 };
const timeline: TimelineResponse = {
  ...stamp,
  ...version,
  id: 11,
  business_id: "cut",
  title: "测试剪辑",
  status: "draft",
  spec: {
    ...version,
    spec_version: "1",
    fps: 24,
    resolution: "1920x1080",
    tracks: [{ track_type: "video", clips }],
  },
};
const job: TimelineRenderJobResponse = {
  ...stamp,
  id: 23,
  business_id: "job",
  timeline_id: timeline.id,
  timeline_version: timeline.version,
  render_type: "final",
  preset_hash: "",
  preset: {},
  status: "succeeded",
  progress: 100,
  output_asset: {
    ...stamp,
    id: 29,
    business_id: "master",
    asset_type: "video",
    origin: "generated",
    file_url: output,
    metadata: { render_probe: { frame_count: 120, has_audio: true } },
  },
};
const originalFetch = globalThis.fetch;
const requests: { url: string; init?: RequestInit }[] = [];

describe("MV review", () => {
  beforeEach(() => {
    localStorage.setItem("auth_token", "test-only");
    requests.length = 0;
    globalThis.fetch = async (url, init) => {
      requests.push({ url: String(url), init });
      return new Response("synthetic media");
    };
  });

  afterEach(async () => {
    const { cleanup } = await import("@testing-library/react");
    cleanup();
    localStorage.clear();
    globalThis.fetch = originalFetch;
  });

  it("only uses a completed final job for this exact timeline and version", () => {
    assert.equal(finalCut(timeline, job), output);
    assert.equal(finalCut(timeline, null), "");
    for (const patch of [
      { timeline_id: 12 },
      { timeline_version: 3 },
      { status: "running" },
      { status: "failed" },
      { render_type: "proxy" },
      { output_asset: null },
      {
        output_asset: {
          ...job.output_asset!,
          file_url: "https://other.invalid/video.mp4",
        },
      },
    ]) {
      assert.equal(finalCut(timeline, { ...job, ...patch }), "");
    }
  });

  it("rejects unsafe asset URLs and missing credentials before fetching", async () => {
    const signal = new AbortController().signal;
    for (const path of [
      "https://other.invalid" + output,
      "//other.invalid" + output,
      output + "?token=x",
      output + "#fragment",
      output + ".html",
      source + "../secret.mp4",
      "/uploads/raw.mp4",
      "data:video/mp4,",
    ]) {
      assert.equal(mediaPath(path), "");
      await assert.rejects(readMedia(path, signal));
    }
    localStorage.clear();
    await assert.rejects(readMedia(output, signal), /登录/);
    assert.equal(requests.length, 0);
  });

  it("requests a protected poster without redirects, URL credentials or cache", async () => {
    const signal = new AbortController().signal;
    const path = clips[0].asset_ref.url;
    await readMedia(path, signal, true);
    assert.equal(requests.length, 1);
    const { url, init } = requests[0];
    assert.ok(url.endsWith(path + "?poster=1"));
    assert.equal(
      new Headers(init?.headers).get("Authorization"),
      "Bearer test-only",
    );
    assert.equal(init?.signal, signal);
    assert.equal(init?.redirect, "error");
    assert.equal(init?.cache, "no-store");
  });

  it("cuts at exact end times and keeps the last shot selected when playback ends", () => {
    assert.deepEqual(
      [-1, 0, 2499, 2500, 5000, 5010].map((ms) => clipIndex(clips, ms)),
      [0, 0, 0, 1, 1, 1],
    );
    assert.equal(timecode(61999), "01:01");
    assert.deepEqual(
      audioPeaks(new Float32Array([0, -1, 0.5, 0]), 2),
      [100, 50],
    );
    assert.deepEqual(audioPeaks(new Float32Array(4), 2), [0, 0]);
  });

  it("navigates source shots, queues export and shows the running and failed states", async () => {
    const { render, fireEvent, waitFor } = await import(
      "@testing-library/react"
    );
    let exports = 0;
    const props = {
      timeline,
      busy: false,
      error: null,
      render: () => exports++,
    };
    const view = render(<MvReview {...props} job={null} />);
    const next = view.getByRole("button", { name: /下一镜/ });
    assert.ok(
      view.getByRole("button", { name: /上一镜/ }).hasAttribute("disabled"),
    );
    fireEvent.click(next);
    assert.ok(next.hasAttribute("disabled"));
    assert.equal(
      view.getByLabelText("跳到镜头 2").getAttribute("aria-pressed"),
      "true",
    );
    await waitFor(() =>
      assert.ok(view.getByLabelText("播放所选镜头").getAttribute("src")),
    );
    assert.ok(requests.some((r) => r.url.endsWith(clips[1].asset_ref.url)));
    fireEvent.click(view.getByText("导出成片"));
    assert.equal(exports, 1);
    const running = { ...job, status: "running", progress: 43 };
    view.rerender(<MvReview {...props} job={running} />);
    assert.match(view.getByRole("status").textContent ?? "", /43%/);
    assert.equal(view.queryByText("导出成片"), null);
    assert.equal(view.queryByRole("link"), null);
    view.rerender(
      <MvReview {...props} job={{ ...running, status: "failed" }} />,
    );
    assert.match(view.getByRole("alert").textContent ?? "", /渲染失败/);
    fireEvent.click(view.getByText("导出成片"));
    assert.equal(exports, 2);
    for (const stale of [
      { timeline_version: 1 },
      { timeline_id: 12 },
      { render_type: "proxy" },
    ]) {
      const other = { ...running, ...stale };
      view.rerender(<MvReview {...props} job={other} />);
      assert.equal(view.queryByRole("status"), null);
      assert.ok(view.getByText("导出成片"));
    }
  });

  it("seeks the master, tracks playback and downloads only the authenticated blob", async () => {
    const { render, fireEvent } = await import("@testing-library/react");
    let rerenders = 0;
    const props = { timeline, job, busy: false, error: null };
    const view = render(<MvReview {...props} render={() => rerenders++} />);
    const link = await view.findByRole("link", { name: /下载成片/ });
    const player = view.getByLabelText("播放成片") as HTMLVideoElement;
    assert.match(player.src, /^blob:/);
    assert.equal(link.getAttribute("href"), player.src);
    assert.equal(link.getAttribute("download"), timeline.title + ".mp4");
    assert.ok(view.getByText("120"));
    assert.ok(view.getByText("已检测"));
    fireEvent.click(view.getByLabelText("跳到镜头 2"));
    assert.equal(player.currentTime, 2.5);
    player.currentTime = 0.1;
    fireEvent.timeUpdate(player);
    assert.equal(
      view.getByLabelText("跳到镜头 1").getAttribute("aria-pressed"),
      "true",
    );
    fireEvent.click(view.getByText("重新渲染"));
    assert.equal(rerenders, 1);
  });
});
