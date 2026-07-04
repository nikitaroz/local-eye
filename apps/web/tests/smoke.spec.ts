import { expect, test } from "@playwright/test";

test("dashboard shell loads", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Housing and zoning decisions/i })).toBeVisible();
  await expect(page.getByTestId("api-status")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Your quick briefing/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Active radar/i })).toBeVisible();
});
