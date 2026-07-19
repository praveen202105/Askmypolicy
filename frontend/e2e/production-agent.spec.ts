import { expect, test } from "@playwright/test";
import path from "node:path";

function isoDate(value: Date) {
  return value.toISOString().slice(0, 10);
}

function futureWeekday(daysAhead: number) {
  const value = new Date();
  value.setUTCDate(value.getUTCDate() + daysAhead);
  while ([0, 6].includes(value.getUTCDay())) value.setUTCDate(value.getUTCDate() + 1);
  return isoDate(value);
}

test.skip(process.env.RUN_PRODUCTION_E2E !== "1", "Production verification is opt-in.");

test("recorded production employee AI, policy, and HR approval journey", async ({ page }) => {
  test.slow();
  const suffix = `${Date.now()}`;
  const companyId = `prod-verify-${suffix}`;
  const hrEmail = `hr-${suffix}@askmypolicy.demo`;
  const hrPassword = "ProdAdminPass123";
  const employeeEmail = `verification-${suffix}@askmypolicy.demo`;
  const employeeCode = `PV${suffix.slice(-7)}`;
  const temporaryPassword = "ProdTempPass123";
  const employeePassword = "ProdReadyPass456";
  const ticketSubject = `Production verification ${suffix.slice(-6)}`;

  await page.goto("/portal");
  await page.getByRole("button", { name: /set up company/i }).click();
  await page.getByLabel("Company name").fill(`Production Verification ${suffix.slice(-6)}`);
  await page.getByLabel("Your full name").fill("Production Verification Admin");
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill(hrPassword);
  await page.getByRole("button", { name: /create workspace/i }).click();
  await expect(page.getByText(/workspace overview/i)).toBeVisible();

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
  await page.getByLabel("Full name").fill("Production Verification Employee");
  await page.getByLabel("Work email").fill(employeeEmail);
  await page.getByLabel("Employee code").fill(employeeCode);
  await page.getByLabel("Department").fill("Quality Engineering");
  await page.getByLabel("Job title").fill("Verification Specialist");
  await page.getByLabel("Join date").fill(isoDate(new Date()));
  await page.getByLabel("Temporary password").fill(temporaryPassword);
  await page.getByRole("button", { name: /create employee/i }).click();
  await expect(page.getByText(employeeEmail)).toBeVisible();

  await page.getByRole("button", { name: /sign out/i }).click();
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(employeeEmail);
  await page.getByLabel("Password").fill(temporaryPassword);
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();
  await page.getByPlaceholder("Current temporary password").fill(temporaryPassword);
  await page.getByPlaceholder("New strong password").fill(employeePassword);
  await page.getByRole("button", { name: /update password/i }).click();
  await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();

  await page.getByRole("button", { name: /apply leave/i }).first().click();
  await page.getByLabel("Number of working days").fill("1");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.reload();
  await expect(page.getByLabel("Leave start date")).toBeVisible();
  await page.getByLabel("Leave start date").fill(futureWeekday(35));
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByLabel("Leave type").selectOption({ index: 1 });
  await page.getByRole("button", { name: /continue/i }).click();
  await expect(page.getByTestId("agent-confirmation")).toBeVisible();
  await page.getByRole("button", { name: /^confirm$/i }).click();
  await expect(page.getByTestId("agent-action-result").last()).toContainText("Leave");

  await page.getByRole("button", { name: /claim expense/i }).first().click();
  await page.getByLabel("Claim amount (₹)").fill("1739.42");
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
  await page.getByLabel("Ticket subject").fill(ticketSubject);
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByLabel("Request details").fill("Please verify this production end-to-end HR workflow.");
  await page.getByRole("button", { name: /continue/i }).click();
  await page.getByRole("button", { name: /^confirm$/i }).click();
  await expect(page.getByTestId("agent-action-result").last()).toContainText(ticketSubject);

  await page.getByLabel("Message AskMyPolicy AI").fill("What is my leave balance?");
  await page.getByRole("button", { name: /send message/i }).click();
  await expect(page.getByText(/leave balance/i).last()).toBeVisible();

  await page.getByLabel("Message AskMyPolicy AI").fill("What is the travel reimbursement limit?");
  await page.getByRole("button", { name: /send message/i }).click();
  await expect(page.getByRole("paragraph").filter({ hasText: /maximum reimbursable amount[\s\S]*INR 2,500[\s\S]*per approved trip/i }).first()).toBeVisible();
  await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf, p. 2")).toBeVisible();
  await expect(page.getByText("View supporting text").last()).toBeVisible();

  await page.getByRole("button", { name: /sign out/i }).first().click();
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill(hrPassword);
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();

  await page.getByRole("button", { name: /reimbursements/i }).click();
  const claimCard = page.getByRole("article").filter({ hasText: "₹1,739.42" });
  await expect(claimCard).toBeVisible();
  await claimCard.getByRole("button", { name: /approve claim/i }).click();
  await expect(claimCard.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /^leave$/i }).click();
  await expect(page.getByText("Production Verification Employee")).toBeVisible();
  await page.getByRole("button", { name: /^approve$/i }).click();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /hr helpdesk/i }).click();
  await expect(page.getByRole("heading", { name: ticketSubject, exact: true })).toBeVisible();
});
