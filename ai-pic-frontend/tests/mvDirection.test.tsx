import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import React from "react";
import { JSDOM } from "jsdom";
import MvCreate from "../src/components/features/episode/mv/MvCreate";
import type { MvProduction, MvDirectionPlan } from "../src/utils/api/endpoints";

const dom = new JSDOM("<!doctype html><html><body></body></html>", {
  url: "http://localhost/",
});
Object.assign(globalThis, {
  window: dom.window,
  self: dom.window,
  document: dom.window.document,
  localStorage: dom.window.localStorage,
  HTMLElement: dom.window.HTMLElement,
});
dom.window.HTMLDialogElement.prototype.showModal ??= function () {
  this.open = true;
};
const originalFetch = globalThis.fetch;
const props = {
  episodeId: 1,
  scriptId: 2,
  selectedId: 7,
  onSelect: () => assert.fail(),
};
const plan: MvDirectionPlan = {
  characters: [
    { name: "乐手", prompt: "蓝色外套" },
    { name: "乘客", prompt: "浅色长裙" },
  ],
  scenes: [
    { name: "车站", prompt: "雨中的月台" },
    { name: "天桥", prompt: "金属护栏" },
    { name: "车厢", prompt: "车窗倒影" },
  ],
  shots: Array.from({ length: 8 }, (_, i) => ({
    name: "镜名" + (i + 1),
    scene: i % 3,
    cast: i === 0 ? [] : [1, 0],
    prompt: "镜头横移" + (i + 1),
  })),
  reference_prompt: "低饱和，暖色逆光",
};
const task: MvProduction = {
  plan,
  task_id: 18,
  status: "processing",
  step: "文字分镜已保存",
  total_shots: 8,
  completed_shots: 0,
  timeline_id: null,
  render_job_id: null,
  reference_url: null,
  error: null,
};

describe("MV direction", () => {
  afterEach(async () => {
    const { cleanup } = await import("@testing-library/react");
    cleanup();
    globalThis.fetch = originalFetch;
  });

  it("displays ordered four-shot pages and named bindings before there are pictures", async () => {
    const { render, fireEvent } = await import("@testing-library/react");
    const requests: string[] = [];
    globalThis.fetch = async (url) => {
      requests.push(String(url));
      return Response.json(task);
    };
    const view = render(<MvCreate {...props} />);
    fireEvent.click(await view.findByText(/生成中/));
    assert.equal(view.getAllByRole("listitem").length, 4);
    assert.ok(view.getByText("车站 · 空镜"));
    assert.ok(view.getByText("天桥 · 乘客、乐手"));
    assert.ok(view.getByText("上一页").hasAttribute("disabled"));
    assert.equal(view.queryByText("镜名5"), null);
    fireEvent.click(view.getByText("下一页"));
    assert.ok(view.getByText("镜头 5–8 / 8"));
    assert.ok(view.getByText("镜头横移8"));
    assert.ok(view.getByText("下一页").hasAttribute("disabled"));
    fireEvent.click(view.getByText("角色与场景"));
    for (const item of [...plan.characters, ...plan.scenes]) {
      assert.ok(view.getByText(item.name));
      assert.ok(view.getByText(item.prompt));
    }
    assert.ok(view.getByText(plan.reference_prompt));
    fireEvent.click(view.getByText("已生成图片"));
    assert.ok(view.getByText(/暂无图片/));
    assert.equal(view.queryByRole("img"), null);
    fireEvent.click(view.getByText("文字分镜"));
    assert.ok(view.getByText("镜名5"));
    fireEvent.click(view.getByText("上一页"));
    assert.ok(view.getByText("镜名1"));
    assert.deepEqual(requests, [
      "/api/v1/episodes/1/mv-productions/latest?script_id=2",
    ]);
  });

  for (const status of ["failed", "completed"] as const) {
    it(
      "retains text and only fetches authentic images when requested after " +
        status,
      async () => {
        const { render, fireEvent } = await import("@testing-library/react");
        const url =
          "/api/v1/mv-assets/" + "a".repeat(32) + "/" + "b".repeat(32) + ".png";
        const requests: string[] = [];
        localStorage.setItem("auth_token", "mock-only");
        globalThis.fetch = async (input) => {
          requests.push(String(input));
          if (String(input) === url) return new Response("test");
          return Response.json({
            ...task,
            status,
            timeline_id: status === "completed" ? 7 : null,
            assets: [{ kind: "grid", name: "第一张", url }],
          });
        };
        const view = render(<MvCreate {...props} />);
        fireEvent.click(await view.findByText(/生成失败|制作素材/));
        assert.ok(view.getByText("镜头横移1"));
        assert.equal(requests.length, 1);
        fireEvent.click(view.getByText("已生成图片"));
        assert.ok(await view.findByLabelText("放大第一张"));
        assert.equal(requests[1], url);
        fireEvent.click(view.getByText("文字分镜"));
        assert.ok(view.getByText("镜头 1–4 / 8"));
        localStorage.clear();
      },
    );
  }
});
