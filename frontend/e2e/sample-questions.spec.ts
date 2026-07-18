import { test, expect } from "@playwright/test";
import { mockDocumentsApi, mockChatApi, uploadAndProcess } from "./helpers";

test.describe("sample questions feature", () => {
  test("sample questions are hidden before corpus is ready", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).not.toBeVisible();
    // Verify the no-corpus placeholder is shown instead
    await expect(
      page.getByText(/upload policy pdfs on the left/i)
    ).toBeVisible();
  });

  test("sample questions appear after documents are processed", async ({ page }) => {
    await mockDocumentsApi(page);
    await page.goto("/");

    await uploadAndProcess(page);

    await expect(
      page.getByText(/try asking one of these questions/i)
    ).toBeVisible();
    await expect(
      page.getByText(/leave entitlements and request rules/i)
    ).toBeVisible();
    await expect(
      page.getByText(/expense claims and reimbursement limits/i)
    ).toBeVisible();
    await expect(
      page.getByText(/remote or work-from-home rules/i)
    ).toBeVisible();
    await expect(
      page.getByText(/disciplinary process for a policy violation/i)
    ).toBeVisible();
    await expect(
      page.getByText(/employee benefits does the document describe/i)
    ).toBeVisible();
  });

  test("clicking a sample question submits it immediately", async ({ page }) => {
    await mockDocumentsApi(page);
    await mockChatApi(page);
    await page.goto("/");

    await uploadAndProcess(page);

    // Click the annual leave sample question
    await page.getByText(/leave entitlements and request rules/i).click();

    // The question should appear as a user bubble in the thread
    await expect(
      page.getByText(
        "What are the leave entitlements and request rules?"
      )
    ).toBeVisible({ timeout: 10_000 });

    // And the mocked answer claim should appear
    await expect(
      page.getByText("Employees are entitled to 20 days of annual leave.")
    ).toBeVisible({ timeout: 10_000 });

    // Sample questions should no longer be shown (messages exist now)
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).not.toBeVisible();
  });

  test("sample questions reappear after chat is cleared", async ({ page }) => {
    await mockDocumentsApi(page);
    await mockChatApi(page);
    await page.goto("/");

    await uploadAndProcess(page);

    // Ask a question via textarea
    const textarea = page.getByRole("textbox");
    await textarea.fill("What is the leave policy?");
    await textarea.press("Enter");
    await expect(
      page.getByText("Employees are entitled to 20 days of annual leave.")
    ).toBeVisible({ timeout: 10_000 });

    // Sample questions hidden while messages exist
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).not.toBeVisible();

    // Clear chat
    await page.getByRole("button", { name: /clear chat/i }).click();

    // Sample questions reappear
    await expect(
      page.getByText(/try asking one of these questions/i)
    ).toBeVisible({ timeout: 5_000 });
  });
});
