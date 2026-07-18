import { expect, test } from "@playwright/test";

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

test("recorded production employee AI and HR approval journey", async ({ page }) => {
  test.slow();
  const companyId = process.env.PROD_COMPANY_ID;
  const hrEmail = process.env.PROD_HR_EMAIL;
  const hrPassword = process.env.PROD_HR_PASSWORD;
  if (!companyId || !hrEmail || !hrPassword) {
    throw new Error("PROD_COMPANY_ID, PROD_HR_EMAIL, and PROD_HR_PASSWORD are required.");
  }

  const suffix = `${Date.now()}`;
  const employeeEmail = `verification-${suffix}@askmypolicy.demo`;
  const employeeCode = `PV${suffix.slice(-7)}`;
  const temporaryPassword = "ProdTempPass123";
  const employeePassword = "ProdReadyPass456";
  const ticketSubject = `Production verification ${suffix.slice(-6)}`;

  await page.goto("/portal");
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill(hrPassword);
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();
  await expect(page.getByText(/company overview/i)).toBeVisible();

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

  await page.getByRole("button", { name: /sign out/i }).first().click();
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill(hrPassword);
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();

  await page.getByRole("button", { name: /reimbursements/i }).click();
  const claimCard = page.getByText("₹1,739.42").locator("xpath=ancestor::div[contains(@class,'rounded-2xl')][1]");
  await expect(claimCard).toBeVisible();
  await claimCard.getByRole("button", { name: /approve claim/i }).click();
  await expect(claimCard.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /^leave$/i }).click();
  const leaveCard = page.getByText("Production Verification Employee").locator("xpath=ancestor::div[contains(@class,'rounded-2xl')][1]");
  await expect(leaveCard).toBeVisible();
  await leaveCard.getByRole("button", { name: /^approve$/i }).click();
  await expect(leaveCard.getByText("Approved", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: /hr helpdesk/i }).click();
  await expect(page.getByText(ticketSubject)).toBeVisible();
});
