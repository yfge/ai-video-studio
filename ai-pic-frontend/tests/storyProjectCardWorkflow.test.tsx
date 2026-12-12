import assert from "node:assert/strict";
import { afterEach, describe, it } from "node:test";
import { cleanup, render } from "@testing-library/react";
import { JSDOM } from "jsdom";
import React from "react";

import { StoryProjectCard } from "../src/components/features/stories/StoryProjectCard";
import type { Story } from "../src/utils/api/types";

const dom = new JSDOM("<!doctype html><html><body></body></html>", {
  url: "http://localhost",
});
(globalThis as any).window = dom.window;
(globalThis as any).self = dom.window;
(globalThis as any).document = dom.window.document;
(globalThis as any).HTMLElement = dom.window.HTMLElement;

describe("StoryProjectCard workflow entry", () => {
  afterEach(() => cleanup());

  for (const mode of ["direct", "novel_adaptation_v1"] as const) {
    it("uses one project entry for " + mode, () => {
      const utils = renderCard(mode);
      const links = utils.getAllByRole("link");
      assert.equal(links.length, 1);
      assert.equal(links[0].getAttribute("href"), "/stories/story-1");
      assert.equal(links[0].textContent, "打开项目");
    });
  }
});

function renderCard(workflowMode: Story["workflow_mode"]) {
  return render(
    <StoryProjectCard
      story={{
        id: 1,
        business_id: "story-1",
        title: "入口边界",
        genre: "drama",
        workflow_mode: workflowMode,
        status: "draft",
        is_public: false,
        created_at: "2026-07-24T00:00:00Z",
        updated_at: "2026-07-24T00:00:00Z",
      }}
      onDelete={() => undefined}
    />,
    { container: dom.window.document.body },
  );
}
