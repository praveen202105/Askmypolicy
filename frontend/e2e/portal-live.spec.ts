import { expect, test } from "@playwright/test";

test("real full-stack onboarding and employee first login", async ({ page }) => {
  const suffix = `${Date.now()}`;
  const slug = `e2e-${suffix}`;
  const hrEmail = `hr-${suffix}@example.test`;
  const employeeEmail = `employee-${suffix}@example.test`;

  await page.goto("/portal");
  await page.getByRole("button", { name: /set up company/i }).click();
  await page.getByLabel("Company name").fill("E2E Company");
  await page.getByLabel("Your full name").fill("Hema Admin");
  await page.getByLabel("Company ID").fill(slug);
  await page.getByLabel("Work email").fill(hrEmail);
  await page.getByLabel("Password").fill("StrongPass123");
  await page.getByRole("button", { name: /create workspace/i }).click();

  await expect(page.getByRole("heading", { name: /good .* hema/i })).toBeVisible();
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

  await expect(page.getByRole("heading", { name: /protect your account/i })).toBeVisible();
  await page.getByPlaceholder("Current temporary password").fill("StrongPass123");
  await page.getByPlaceholder("New strong password").fill("EmployeePass456");
  await page.getByRole("button", { name: /update password/i }).click();
  await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /apply leave/i }).first()).toBeVisible();
});
