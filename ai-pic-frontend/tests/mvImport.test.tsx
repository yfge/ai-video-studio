import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import React from "react";
import { JSDOM } from "jsdom";
import MvImport from "../src/components/features/episode/mv/MvImport";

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
function file(name: string) {
  return new File(["clip"], name);
}

describe("MV import", () => {
  afterEach(async () => {
    const { cleanup } = await import("@testing-library/react");
    cleanup();
    globalThis.fetch = originalFetch;
  });

  it("requires a script and leaves existing edits alone on cancellation", async () => {
    const { render, fireEvent } = await import("@testing-library/react");
    const view = render(
      <MvImport
        episodeId={4}
        scriptId={null}
        onImported={() => assert.fail()}
      />,
    );
    assert.ok(view.getByText("导入 MV").hasAttribute("disabled"));
    const requests: string[] = [];
    globalThis.fetch = async (url) => {
      requests.push(String(url));
      return new Response();
    };
    view.rerender(
      <MvImport episodeId={4} scriptId={2} onImported={() => assert.fail()} />,
    );
    fireEvent.click(view.getByText("导入 MV"));
    fireEvent.change(view.getByLabelText("添加视频"), {
      target: { files: [file("track.srt")] },
    });
    assert.match(view.getByRole("alert").textContent ?? "", /mp4/);
    assert.ok(view.getByText("创建新时间轴").hasAttribute("disabled"));
    fireEvent.click(view.getByText("取消"));
    assert.equal(view.queryByRole("dialog"), null);
    assert.equal(requests.length, 0);
  });

  it("uploads ordered shots with anonymous filenames, no duration overrides and optional audio and captions", async () => {
    const { render, fireEvent, waitFor } = await import(
      "@testing-library/react"
    );
    let imported = 0;
    const calls: Array<{ url: string; init?: RequestInit }> = [];
    globalThis.fetch = async (url, init) => {
      calls.push({ url: String(url), init });
      return Response.json({ id: 7, title: "MV" });
    };
    const view = render(
      <MvImport
        episodeId={9}
        scriptId={42}
        onImported={(timeline) => {
          imported = timeline.id;
        }}
      />,
    );
    fireEvent.click(view.getByText("导入 MV"));
    fireEvent.change(view.getByLabelText("添加视频"), {
      target: {
        files: [
          file("private-01.mp4"),
          file("private-02.MOV"),
          file("remove.m4v"),
        ],
      },
    });
    fireEvent.click(view.getByLabelText("移除镜头 3"));
    fireEvent.click(view.getByLabelText("上移镜头 2"));
    fireEvent.change(view.getByLabelText("镜头 1 显示名"), {
      target: { value: "远景" },
    });
    fireEvent.change(view.getByLabelText("音乐母带"), {
      target: { files: [file("private-audio.WAV")] },
    });
    fireEvent.change(view.getByLabelText("字幕 SRT"), {
      target: { files: [file("private-caption.srt")] },
    });
    assert.equal(view.container.textContent?.includes("private"), false);
    assert.equal(calls.length, 0);
    fireEvent.click(view.getByText("创建新时间轴"));
    await waitFor(() => assert.equal(imported, 7));
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, "/api/v1/episodes/9/timelines/import-mv");
    const request = calls[0].init!;
    assert.equal(request.method, "POST");
    assert.equal(new Headers(request.headers).has("content-type"), false);
    const body = request.body as FormData;
    assert.equal(body.get("script_id"), "42");
    assert.deepEqual(JSON.parse(String(body.get("manifest"))), {
      fps: 24,
      resolution: "1920x1080",
      shots: [{ name: "远景" }, { name: "镜头 01" }],
    });
    assert.deepEqual(
      body.getAll("clips").map((f) => (f as File).name),
      ["shot-1.mov", "shot-2.mp4"],
    );
    assert.equal((body.get("music") as File).name, "audio.wav");
    assert.equal((body.get("captions") as File).name, "lyrics.srt");
  });

  it("keeps the cut editable after subtitle validation fails", async () => {
    const { render, fireEvent } = await import("@testing-library/react");
    globalThis.fetch = async () =>
      Response.json(
        { detail: "Invalid or overlapping SRT cue" },
        { status: 422 },
      );
    const view = render(
      <MvImport episodeId={9} scriptId={42} onImported={() => assert.fail()} />,
    );
    fireEvent.click(view.getByText("导入 MV"));
    fireEvent.change(view.getByLabelText("添加视频"), {
      target: { files: [file("file.mp4")] },
    });
    fireEvent.change(view.getByLabelText("字幕 SRT"), {
      target: { files: [file("lyrics.srt")] },
    });
    fireEvent.click(view.getByText("创建新时间轴"));
    assert.match((await view.findByRole("alert")).textContent ?? "", /UTF-8/);
    fireEvent.click(view.getByLabelText("移除字幕 SRT"));
    assert.ok(view.getByLabelText("镜头 1 显示名"));
    assert.equal(view.queryByRole("alert"), null);
  });
});
