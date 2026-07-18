import { test, expect } from "@playwright/test";
import { mockDocumentsApi, uploadAndProcess, FAKE_PDF } from "./helpers";

test.describe("edge cases and error handling", () => {
  test("textarea is disabled and shows placeholder when no corpus", async ({
    page,
  }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await expect(textarea).toBeDisabled();
    await expect(textarea).toHaveAttribute(
      "placeholder",
      /upload and process documents/i
    );
  });

  test("send button is disabled when no corpus", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("button", { name: /send/i })).toBeDisabled();
  });

  test("existing corpus is restored after a page reload", async ({ page }) => {
    await page.route("**/api/documents/status", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          has_corpus: true,
          signature: "existing-corpus",
          document_count: 1,
          chunk_count: 10,
          suggested_questions: ["What leave rules are in this PDF?"],
        }),
      })
    );

    await page.goto("/");

    await expect(page.getByText(/1 document indexed/i)).toBeVisible();
    await expect(page.getByText(/try asking one of these questions/i)).toBeVisible();
    await expect(page.getByRole("textbox")).toBeEnabled();
  });

  test("API error on chat shows error message", async ({ page }) => {
    await mockDocumentsApi(page);
    await page.route("**/api/chat", (route) =>
      route.fulfill({
        status: 502,
        contentType: "application/json",
        body: JSON.stringify({
          error_code: "ollama_unavailable",
          message: "The Ollama service could not be reached.",
          retryable: true,
        }),
      })
    );

    await page.goto("/");
    await uploadAndProcess(page);

    const textarea = page.getByRole("textbox");
    await textarea.fill("What is the leave policy?");
    await textarea.press("Enter");

    // useChat catches the error and adds it as an assistant message
    await expect(page.getByText(/ollama service could not be reached/i)).toBeVisible({
      timeout: 10_000,
    });
  });

  test("API error while processing documents is visible", async ({ page }) => {
    await page.route("**/api/documents", (route) =>
      route.fulfill({
        status: 422,
        contentType: "application/json",
        body: JSON.stringify({
          detail: {
            error_code: "corrupt_pdf",
            message: "This PDF is corrupted or unreadable.",
            retryable: false,
          },
        }),
      })
    );

    await page.goto("/");
    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles({
      name: "broken.pdf",
      mimeType: "application/pdf",
      buffer: FAKE_PDF,
    });
    await page.getByRole("button", { name: /process documents/i }).click();

    await expect(page.getByText("This PDF is corrupted or unreadable.")).toBeVisible();
    await expect(page.getByRole("button", { name: /process documents/i })).toBeEnabled();
  });

  test("multiple file upload shows file count in sidebar", async ({ page }) => {
    await page.goto("/");
    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles([
      { name: "policy1.pdf", mimeType: "application/pdf", buffer: FAKE_PDF },
      { name: "policy2.pdf", mimeType: "application/pdf", buffer: FAKE_PDF },
    ]);
    await expect(page.getByText("policy1.pdf")).toBeVisible();
    await expect(page.getByText("policy2.pdf")).toBeVisible();
  });
});
