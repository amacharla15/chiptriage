import { expect, test } from "@playwright/test";

// needs the full stack with the fake LLM from docker-compose.test.yml
test("from a bad commit to an accepted agent report", async ({ page }) => {
  await page.goto("/");
  const option = page.getByRole("option", { name: "Tidy the divider" });
  await page.getByLabel("Commit").selectOption((await option.getAttribute("value"))!);
  await page.getByRole("button", { name: "Run 45 tests" }).click();

  // the grid fills in by itself
  await expect(page.locator(".tile")).toHaveCount(45);
  await expect(page.locator(".counts")).toHaveText("40 passed, 5 failed");
  await expect(page.locator('[data-test="div"]')).toHaveClass("tile fail");

  // two bugs, two groups
  const rows = page.locator("tbody tr");
  await expect(rows).toHaveCount(2);
  const row = rows.filter({ hasText: "wrong value from div" });
  await row.getByRole("link").click();

  await expect(page.getByRole("heading", { level: 1 })).toContainText("wrong value from div");
  await expect(page.locator(".line.first")).toHaveCount(2);
  await expect(page.locator(".diff .added").filter({ hasText: "pcpi_rd <= quotient;" })).toBeVisible();

  await page.getByLabel("Owner").selectOption({ label: "Ben Okafor" });
  await page.getByRole("button", { name: "Mark as fixed" }).click();
  await expect(page.locator(".status")).toHaveText("fixed");
  await page.getByRole("button", { name: "Mark as open" }).click();

  await page.getByRole("button", { name: /^Ask/ }).click();
  await expect(page.getByText("Fake report for tests.")).toBeVisible();
  await expect(page.getByText("1 evidence line(s) removed")).toBeVisible();
  await page.getByRole("button", { name: "Accept" }).click();
  await expect(page.getByText("You accepted this report.")).toBeVisible();

  await page.reload();
  await expect(page.getByText("You accepted this report.")).toBeVisible();
  await expect(page.getByLabel("Owner").locator("option:checked")).toHaveText("Ben Okafor");
  await expect(page.locator(".status")).toHaveText("open");
});
