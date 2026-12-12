import { expect, test, type Page } from "@playwright/test";

const role = { id: 5, business_id: "ip-5", name: "北辰", tags: ["歌手"] };

async function openStudio(page: Page) {
  const requests: unknown[] = [];
  const keys: string[] = [];
  await page.addInitScript(() => {
    if (location.origin !== "http://127.0.0.1:3197") return;
    localStorage.setItem("auth_token", "studio-test-only");
    localStorage.setItem(
      "user_info",
      JSON.stringify({ id: 1, username: "studio" }),
    );
  });
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === "/api/v1/stories/single-video") {
      requests.push(request.postDataJSON());
      keys.push(request.headers()["idempotency-key"]);
      return route.fulfill({
        status: 503,
        json: {
          error: "EXTERNAL_SERVICE_ERROR",
          message: "当前没有可用的文本提供方",
        },
      });
    }
    if (path === "/api/v1/workbench/summary")
      return route.fulfill({ json: { recent_episodes: [], task_queue: [] } });
    if (path === "/api/v1/virtual-ips/") return route.fulfill({ json: [role] });
    return route.fulfill({ json: [] });
  });
  await page.goto("/");
  return { requests, keys };
}

for (const width of [1440, 390]) {
  test(`角色跨入口与视频创建失败恢复 · ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const { requests, keys } = await openStudio(page);
    const portrait = page.getByRole("link", { name: "查看角色 北辰" });
    const capture = async (name: string) => {
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      await page.screenshot({ path: testInfo.outputPath(name + ".png") });
    };
    await expect(portrait).toHaveAttribute("href", "/virtual-ip/ip-5");
    await capture("workbench");
    await page.getByRole("button", { name: "搜索角色、项目或页面" }).click();
    const search = page.getByRole("dialog", { name: "工作室搜索" });
    await search.getByRole("searchbox").fill("歌手");
    await expect(search.getByRole("link", { name: /北辰/ })).toHaveAttribute(
      "href",
      "/virtual-ip/ip-5",
    );
    await page.keyboard.press("Escape");
    await expect(search).toBeHidden();
    await page.getByRole("link", { name: "查看全部虚拟角色" }).click();
    await expect(page).toHaveURL(/\/virtual-ip$/);
    await expect(portrait).toHaveAttribute("href", "/virtual-ip/ip-5");
    await capture("characters");
    await page.getByRole("link", { name: "用北辰新建视频" }).click();
    const prompt = page.getByLabel("视频描述", { exact: true });
    await expect(page.getByLabel("出镜角色")).toHaveValue("5");
    await expect(page).toHaveURL(/\/stories$/);
    await prompt.fill("北辰在海边试唱新歌");
    const seconds = width === 390 ? 15 : 30;
    await page.getByLabel("视频时长").selectOption(String(seconds));
    const submit = page.getByRole("button", { name: "创建并生成剧本" });
    await expect(submit).toBeEnabled();
    await submit.click();
    await expect(page.getByText("当前没有可用的文本提供方")).toBeVisible();
    await expect(prompt).toHaveValue("北辰在海边试唱新歌");
    await capture("create-error");
    await submit.click();
    await expect.poll(() => keys.length).toBe(2);
    expect(keys[0]).toMatch(/^[0-9a-f]{32}$/);
    expect(keys[1]).toBe(keys[0]);
    expect(requests[1]).toEqual(requests[0]);
    await prompt.fill("北辰在剧院排练");
    await submit.click();
    await expect.poll(() => keys.length).toBe(3);
    expect(keys[2]).not.toBe(keys[0]);
    await page.getByRole("button", { name: "取消", exact: true }).click();
    await expect(prompt).toHaveCount(0);
    await page.reload();
    await expect(page.getByText("项目列表", { exact: true })).toBeVisible();
    await expect(prompt).toHaveCount(0);
    expect(requests[0]).toEqual(
      expect.objectContaining({
        virtual_ip_id: 5,
        duration_seconds: seconds,
        prompt: "北辰在海边试唱新歌",
      }),
    );
    expect(errors).toEqual([]);
  });
}
