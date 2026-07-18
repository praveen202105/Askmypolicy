import { test, expect } from "@playwright/test";
import {
  mockDocumentsApi,
  mockChatApi,
  uploadAndProcess,
  FAKE_PDF,
  MOCK_CLEAR_RESPONSE,
} from "./helpers";

test.describe("full upload → process → chat → clear flow", () => {
  test("completes the full user journey", async ({ page }) => {
    await mockDocumentsApi(page);
    await mockChatApi(page);

    await page.goto("/");

    // No sample questions before corpus
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).not.toBeVisible();

    // Upload and process
    await uploadAndProcess(page);

    // Sample questions appear after processing
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).toBeVisible();

    // Ask a question via textarea
    const textarea = page.getByRole("textbox");
    await textarea.fill("How many days of annual leave do employees get?");
    await textarea.press("Enter");

    // Answer claim appears
    await expect(
      page.getByText("Employees are entitled to 20 days of annual leave.")
    ).toBeVisible({ timeout: 10_000 });

    // StatusBadge shows Answered
    await expect(page.getByText("Answered")).toBeVisible();

    // Clear chat
    await page.getByRole("button", { name: /clear chat/i }).click();

    // Sample questions re-appear after clearing
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).toBeVisible({ timeout: 5_000 });
  });

  test("shows corpus stats after processing", async ({ page }) => {
    await mockDocumentsApi(page);
    await page.goto("/");

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles({
      name: "policy.pdf",
      mimeType: "application/pdf",
      buffer: FAKE_PDF,
    });
    await page.getByRole("button", { name: /process documents/i }).click();

    await expect(page.getByText(/1 document/)).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/10 chunk/)).toBeVisible();
  });
});
