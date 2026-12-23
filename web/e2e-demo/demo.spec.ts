import { expect, test } from "@playwright/test";

test("the demo works from saved files alone", async ({ page, request }) => {
  const problems: string[] = [];
  page.on("response", (reply) => reply.status() >= 400 && problems.push(reply.url()));
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("request", (r) => (r.url().includes("/api/") || r.method() !== "GET") && problems.push(r.url()));

  await page.goto("/");
  await expect(page.getByText("Read-only demo")).toBeVisible();
  await expect(page.getByRole("button")).toHaveCount(0);
  await page.getByRole("link", { name: "#1", exact: true }).click();
  await expect(page.locator(".counts")).toHaveText("45 passed, 0 failed");

  // the replay starts empty and ends with the real result
  await page.getByRole("button", { name: /Replay/ }).click();
  await expect(page.locator(".counts")).toContainText("to go");
  await expect(page.locator(".counts")).toHaveText("45 passed, 0 failed", { timeout: 20_000 });

  await page.goto("/#/groups/2");
  await expect(page.locator(".line.first")).toHaveCount(2);
  await expect(page.locator(".diff .added").first()).toBeVisible();
  for (const button of await page.locator(".tests button").all()) {
    await button.click();
    await expect(page.locator(".line.first")).toHaveCount(2);
  }
  await expect(page.getByLabel("Owner")).toBeDisabled();
  await expect(page.getByRole("button", { name: /Mark|Ask/ })).toHaveCount(0);

  await page.getByRole("link", { name: /^run/ }).first().click();
  const log = await page.locator(".tile.fail a").first().getAttribute("href");
  expect(await (await request.get("/" + log)).text()).toContain("ERROR");
  expect(problems).toEqual([]);
});
