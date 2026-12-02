
import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("heading", {
      name: "Market Research AI",
    }),
  ).toBeVisible();
});

test("submits the form through the API proxy and displays results", async ({
  page,
}) => {
  await page.getByLabel("Industry").fill("Support Automation");
  await page.getByLabel("Region").fill("North America");
  await page
    .getByLabel("Research objective")
    .fill("Compare support automation vendors");
  await page.getByLabel("Max competitors").fill("4");
  await page.getByLabel("Max sources").fill("3");

  const apiResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/research") &&
      response.request().method() === "POST",
  );

  await page.getByRole("button", {
    name: "Run research",
  }).click();

  await expect((await apiResponse).status()).toBe(200);

  await expect(
    page.getByText("Evidence collected", { exact: true }),
  ).toBeVisible();

  await expect(
    page.getByText("Sample Market Report"),
  ).toBeVisible();

  await expect(
    page.getByRole("heading", {
      name: "Research report",
    }),
  ).toBeVisible();

  await expect(page.locator(".report-preview")).toContainText(
    "Compare support automation vendors",
  );
});

test("shows loading state and allows cancellation", async ({ page }) => {
  await page
    .getByLabel("Research objective")
    .fill("Slow research request");

  await page.getByRole("button", { name: "Run research" }).click();

  await expect(page.getByRole("status")).toContainText(
    "Executing research workflow",
  );
  await expect(
    page.getByRole("button", { name: "Researching..." }),
  ).toBeDisabled();

  await page.getByRole("button", { name: "Cancel" }).click();

  await expect(page.locator(".error-box")).toHaveText(
    "The request was cancelled.",
  );
  await expect(
    page.getByRole("button", { name: "Run research" }),
  ).toBeEnabled();
});

test("displays a safe backend error", async ({ page }) => {
  await page
    .getByLabel("Research objective")
    .fill("Trigger backend error");

  await page.getByRole("button", { name: "Run research" }).click();

  await expect(page.locator(".error-box")).toHaveText(
    "The research vector store is unavailable. Please try again.",
  );
  await expect(page.getByText("Sample Market Report")).toHaveCount(0);
});
