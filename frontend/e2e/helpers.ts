import type { Page } from "@playwright/test";

export const MOCK_DOCUMENTS_RESPONSE = {
  signature: "abc123",
  document_count: 1,
  chunk_count: 10,
  warnings: [],
  notices: [],
  suggested_questions: [
    "What are the leave entitlements and request rules?",
    "How do expense claims and reimbursement limits work?",
    "What are the remote or work-from-home rules?",
    "What is the disciplinary process for a policy violation?",
    "What employee benefits does the document describe?",
  ],
};

export const MOCK_CHAT_RESPONSE = {
  status: "answered",
  message: "",
  claims: [
    {
      text: "Employees are entitled to 20 days of annual leave.",
      citations: ["leave_policy.pdf, p. 3"],
      evidence: [
        {
          label: "leave_policy.pdf, p. 3",
          text: "Employees are entitled to 20 days of annual leave per year.",
        },
      ],
    },
  ],
};

export const MOCK_CLEAR_RESPONSE = {
  ok: true,
  notice: "Chat cleared. Your indexed documents are still available.",
};

export const FAKE_PDF = Buffer.from("%PDF-1.4 fake content");

export async function mockDocumentsApi(page: Page) {
  await page.route("**/api/documents", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(MOCK_DOCUMENTS_RESPONSE),
    })
  );
}

export async function mockChatApi(page: Page) {
  await page.route("**/api/chat", (route, request) => {
    if (request.method() === "POST") {
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(MOCK_CHAT_RESPONSE),
      });
    } else if (request.method() === "DELETE") {
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(MOCK_CLEAR_RESPONSE),
      });
    } else {
      route.continue();
    }
  });
}

export async function uploadAndProcess(page: Page) {
  const fileInput = page.locator('input[type="file"]');
  await fileInput.setInputFiles({
    name: "leave_policy.pdf",
    mimeType: "application/pdf",
    buffer: FAKE_PDF,
  });
  await page.getByRole("button", { name: /process documents/i }).click();
  await page.getByText(/1 document/).waitFor({ state: "visible", timeout: 10_000 });
}
