import { expect, test } from "@playwright/test";
import path from "node:path";

function isoDate(value: Date) {
  return value.toISOString().slice(0, 10);
}

function nextWeekday() {
  const value = new Date();
  value.setUTCDate(value.getUTCDate() + 1);
  while ([0, 6].includes(value.getUTCDay())) value.setUTCDate(value.getUTCDate() + 1);
  return isoDate(value);
}

test("real LangGraph actions, grounded policy answer, and HR approvals", async ({ page }) => {
  const suffix = `${Date.now()}`;
  const slug = `agent-${suffix}`;
  const hrEmail = `hr-${suffix}@example.test`;
  const employeeEmail = `employee-${suffix}@example.test`;

  await page.goto("/portal");
  await page.getByRole("button", { name: /set up company/i }).click();
  await page.getByLabel("Company name").fill("Agent E2E Company");
  await page.getByLabel("Your full name").fill("Hema Admin");
  await page.getByLabel("Company ID").fill(slug);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill("StrongPass123");
  await page.getByRole("button", { name: /create workspace/i }).click();

  await page.getByRole("button", { name: /^policies$/i }).click();
  const samplePolicy = path.resolve(
    process.cwd(),
    "../output/pdf/AskMyPolicy-Sample-Employee-Policy.pdf",
  );
  await page.locator('input[type="file"][accept*="pdf"]').setInputFiles(samplePolicy);
  await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf")).toBeVisible();
  await expect(page.getByText("Indexed & active")).toBeVisible();

  await page.getByRole("button", { name: /^people$/i }).click();
  await page.getByRole("button", { name: /add employee/i }).click();
  await page.getByLabel("Full name").fill("Esha Employee");
  await page.getByLabel("Work email").fill(employeeEmail);
  await page.getByLabel("Employee code").fill("E001");
  await page.getByLabel("Department").fill("Engineering");
  await page.getByLabel("Job title").fill("Developer");
  await page.getByLabel("Join date").fill("2026-07-01");
  await page.getByLabel("Temporary password").fill("StrongPass123");
  await page.getByRole("button", { name: /create employee/i }).click();
  await expect(page.getByText(employeeEmail)).toBeVisible();

  await page.getByRole("button", { name: /sign out/i }).click();
  await page.getByLabel("Company ID").fill(slug);
  await page.getByLabel("Work email").fill(employeeEmail);
  await page.getByLabel("Password").fill("StrongPass123");
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();
  await page.getByPlaceholder("Current temporary password").fill("StrongPass123");
  await page.getByPlaceholder("New strong password").fill("EmployeePass456");
  await page.getByRole("button", { name: /update password/i }).click();
  await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();

  await page.getByRole("button", { name: /apply leave/i }).first().click();
  await page.getByLabel("Number of working days").fill("2");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.reload();
  await expect(page.getByLabel("Leave start date")).toBeVisible();
  await page.getByLabel("Leave start date").fill(nextWeekday());
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByLabel("Leave type").selectOption({ index: 1 });
  await page.getByRole("button", { name: /continue/i }).click();
  await expect(page.getByTestId("agent-confirmation")).toBeVisible();
  await page.getByRole("button", { name: /^confirm$/i }).click();
  await expect(page.getByTestId("agent-action-result").last()).toContainText("Leave");

  await page.getByRole("button", { name: /claim expense/i }).first().click();
  await page.getByLabel("Claim amount (₹)").fill("1250");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByLabel("Expense category").selectOption("travel");
  await page.getByRole("button", { name: /continue/i }).click();
  const yesterday = new Date();
  yesterday.setUTCDate(yesterday.getUTCDate() - 1);
  await page.getByLabel("Expense date").fill(isoDate(yesterday));
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByRole("button", { name: /^confirm$/i }).click();
  await expect(page.getByTestId("agent-action-result").last()).toContainText("Travel reimbursement");

  await page.getByRole("button", { name: /raise hr ticket/i }).first().click();
  await page.getByLabel("Ticket subject").fill("Payslip correction");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByLabel("Request details").fill("My June payslip has the wrong designation.");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByRole("button", { name: /^confirm$/i }).click();
  await expect(page.getByTestId("agent-action-result").last()).toContainText("Payslip correction");

  await page.getByLabel("Message AskMyPolicy AI").fill("What is the travel reimbursement limit?");
  await page.getByRole("button", { name: /send message/i }).click();
  await expect(page.getByRole("paragraph").filter({ hasText: /maximum reimbursable amount[\s\S]*INR 2,500[\s\S]*per approved trip/i }).first()).toBeVisible();
  await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf, p. 2")).toBeVisible();
  await expect(page.getByText("View supporting text").last()).toBeVisible();

  await page.getByRole("button", { name: /sign out/i }).first().click();
  await page.getByLabel("Company ID").fill(slug);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill("StrongPass123");
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();

  await page.getByRole("button", { name: /reimbursements/i }).click();
  await expect(page.getByText("₹1,250.00")).toBeVisible();
  await page.getByRole("button", { name: /approve claim/i }).click();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /^leave$/i }).click();
  await page.getByRole("button", { name: /^approve$/i }).click();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /hr helpdesk/i }).click();
  await expect(page.getByText("Payslip correction")).toBeVisible();
});
