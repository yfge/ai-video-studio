import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";
import React from "react";
import { JSDOM } from "jsdom";
import MvReferenceImage from "../src/components/shared/MvReferenceImage";
import MvCreate from "../src/components/features/episode/mv/MvCreate";
import { mvProductionAPI } from "../src/utils/api/endpoints";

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
const prototype = dom.window.HTMLDialogElement.prototype;
prototype.showModal ??= function () {
  this.open = true;
};
prototype.close ??= function () {
  this.open = false;
  this.dispatchEvent(new dom.window.Event("close"));
};

const originalFetch = globalThis.fetch;
const base = "/api/v1/episodes/4/mv-productions";
const latest = base + "/latest?script_id=2";
const task = {
  task_id: 91,
  status: "processing",
  completed_shots: 1,
  total_shots: 4,
  step: "正在生成镜头",
  timeline_id: null,
  render_job_id: null,
  error: null,
  reference_url: null,
};
const done = {
  ...task,
  status: "completed",
  timeline_id: 11,
  completed_shots: 4,
  step: "已完成",
};
const calls: { url: string; init?: RequestInit }[] = [];
const selected: number[] = [];
const props = {
  episodeId: 4,
  scriptId: 2,
  onSelect: (next: { id: number }) => selected.push(next.id),
};
let responses: unknown[];

describe("MV production", () => {
  beforeEach(() => {
    localStorage.setItem("auth_token", "mock-only");
    selected.length = 0;
    calls.length = 0;
    responses = [];
    globalThis.fetch = async (url, init) => {
      calls.push({ url: String(url), init });
      const value = responses.shift();
      if (value instanceof Response) return value;
      if (value === undefined) throw new Error("Unexpected request");
      return Response.json(value);
    };
  });
  afterEach(async () => {
    const { cleanup } = await import("@testing-library/react");
    cleanup();
    localStorage.clear();
    globalThis.fetch = originalFetch;
  });
  it("requires a script, validates the draft and submits only the four fields and script ID", async () => {
    const { render, fireEvent, waitFor } = await import(
      "@testing-library/react"
    );
    responses = [{ success: true, data: null }, task, done, { id: 11 }];
    const view = render(<MvCreate {...props} scriptId={null} />);
    const entry = view.getByText("从歌词生成 MV");
    assert.ok(entry.hasAttribute("disabled"));
    assert.equal(calls.length, 0);
    view.rerender(<MvCreate {...props} selectedId={8} />);
    fireEvent.click(entry);
    assert.match(view.getByRole("dialog").textContent!, /订阅额度或积分/);
    assert.match(view.getByRole("dialog").textContent!, /M Plan/);
    const submit = view.getByText("确认生成 MV");
    const fill = (label: string, value: string) =>
      fireEvent.change(view.getByLabelText(label), { target: { value } });
    fill("标题", " 夜车 ");
    fill("歌词", "沿着海岸\n驶向黎明");
    fill("画面创意", "车窗映着日出");
    fill("音乐风格", " ");
    assert.ok(submit.hasAttribute("disabled"));
    fill("音乐风格", "民谣");
    await waitFor(() => assert.ok(!submit.hasAttribute("disabled")));
    fill("歌词", "字".repeat(2801));
    assert.ok(submit.hasAttribute("disabled"));
    fill("歌词", "沿着海岸\n驶向黎明");
    assert.deepEqual(
      calls.map((c) => c.url),
      [latest],
    );
    fireEvent.click(submit);
    await view.findByText("正在生成镜头");
    assert.equal(calls[1].url, base);
    assert.equal(calls[1].init?.method, "POST");
    assert.deepEqual(JSON.parse(String(calls[1].init?.body)), {
      script_id: 2,
      title: "夜车",
      lyrics: "沿着海岸\n驶向黎明",
      brief: "车窗映着日出",
      music_prompt: "民谣",
    });
    fireEvent.click(view.getByText("刷新状态"));
    await waitFor(() => assert.deepEqual(selected, [11]));
    assert.deepEqual(
      calls.slice(2).map((c) => c.url),
      [latest, "/api/v1/timelines/11"],
    );
    assert.equal(view.queryByRole("dialog"), null);
  });

  it("recovers failed jobs and resumes only by explicit POST, without a new generation", async () => {
    const { render, fireEvent } = await import("@testing-library/react");
    responses = [{ ...task, status: "failed", error: "音乐权限不足" }, task];
    const view = render(<MvCreate {...props} />);
    fireEvent.click(await view.findByText(/生成失败/));
    assert.ok(view.getByText("音乐权限不足"));
    assert.ok(view.getByText(/消耗订阅额度/));
    assert.equal(calls.length, 1);
    fireEvent.click(view.getByText("重试生成"));
    await view.findByText("后台生成");
    assert.equal(calls[1].url, base + "/91/resume");
    assert.equal(calls[1].init?.method, "POST");
    assert.equal(calls[1].init?.body, undefined);
    fireEvent.click(view.getByText("后台生成"));
    assert.ok(view.getByText(/1\/4 镜/));
    assert.equal(calls.length, 2);
  });

  it("keeps another selected timeline intact on reload, then opens the requested result", async () => {
    const { render, fireEvent, waitFor } = await import(
      "@testing-library/react"
    );
    responses = [done, { id: 11 }];
    const view = render(<MvCreate {...props} selectedId={8} />);
    fireEvent.click(await view.findByText(/生成完成/));
    assert.equal(calls.length, 1);
    assert.deepEqual(selected, []);
    fireEvent.click(view.getByText("打开时间轴"));
    await waitFor(() => assert.deepEqual(selected, [11]));
  });

  it("keeps authenticated grouped previews available on the selected cut and releases blobs", async (context) => {
    const { render, fireEvent } = await import("@testing-library/react");
    const revoke = context.mock.method(URL, "revokeObjectURL");
    const prefix = "/api/v1/mv-assets/" + "a".repeat(32) + "/";
    const assets = ["character", "scene", "grid"].map((kind, index) => ({
      kind,
      name: "素材" + index,
      url: prefix + String(index).repeat(32) + ".png",
    }));
    responses = [
      { ...done, assets, reference_url: prefix + "d".repeat(32) + ".jpg" },
      ...assets.map(() => new Response("media")),
    ];
    const view = render(<MvCreate {...props} selectedId={11} />);
    fireEvent.click(await view.findByText("制作素材"));
    for (const name of ["角色", "场景", "分镜宫格"])
      assert.ok(view.getByRole("region", { name }));
    fireEvent.click(await view.findByLabelText("放大素材0"));
    assert.ok(await view.findByRole("img", { name: "素材0" }));
    assert.deepEqual(
      calls.slice(1).map((c) => c.url),
      assets.map((a) => a.url),
    );
    for (const { init } of calls.slice(1)) {
      assert.equal(init?.redirect, "error");
      assert.equal(init?.cache, "no-store");
      assert.equal(
        new Headers(init?.headers).get("Authorization"),
        "Bearer mock-only",
      );
    }
    fireEvent.click(view.getByLabelText("关闭大图"));
    assert.ok(view.getByRole("dialog"));
    view.unmount();
    assert.equal(revoke.mock.callCount(), 3);
    assert.deepEqual(selected, []);
  });

  it("keeps ordinary library sources unchanged and authenticates only local MV images", async () => {
    const { render } = await import("@testing-library/react");
    const path =
      "/api/v1/mv-assets/" + "a".repeat(32) + "/" + "b".repeat(32) + ".png";
    const renderImage = (src: string) => (
      <MvReferenceImage
        src={src}
        width={96}
        height={96}
        alt="角色照"
        unoptimized
      />
    );
    const publicUrl = "https://other.invalid" + path;
    const view = render(renderImage(publicUrl));
    assert.equal(view.getByAltText("角色照").getAttribute("src"), publicUrl);
    assert.equal(calls.length, 0);
    responses = [new Response("image")];
    view.rerender(renderImage(path));
    const img = await view.findByAltText("角色照");
    assert.match(img.getAttribute("src")!, /^blob:/);
    assert.deepEqual(
      calls.map((c) => c.url),
      [path],
    );
    view.rerender(renderImage(publicUrl));
    assert.equal(view.getByAltText("角色照").getAttribute("src"), publicUrl);
    assert.ok(calls[0].init?.signal?.aborted);
  });

  it("blocks foreign, modified and unauthenticated image requests before fetching", async () => {
    const path =
      "/api/v1/mv-assets/" + "e".repeat(32) + "/" + "f".repeat(32) + ".jpg";
    const signal = new AbortController().signal;
    for (const bad of [
      "https://other.invalid" + path,
      path + "?x",
      path + "#art",
      path + ".svg",
      path.replace("mv-assets", "uploads"),
    ]) {
      await assert.rejects(mvProductionAPI.reference(bad, signal));
    }
    localStorage.clear();
    await assert.rejects(mvProductionAPI.reference(path, signal));
    assert.equal(calls.length, 0);
  });
});
