import { expect, Page, test } from "@playwright/test";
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

async function signIn(page: Page, companyId: string, email: string, password: string) {
  await page.getByLabel("Company ID").fill(companyId);
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.locator("form").getByRole("button", { name: /^sign in/i }).click();
}

async function replaceTemporaryPassword(page: Page, temporaryPassword: string, newPassword: string) {
  await expect(page.getByRole("heading", { name: /protect your account/i })).toBeVisible();
  await page.getByPlaceholder("Current temporary password").fill(temporaryPassword);
  await page.getByPlaceholder("New strong password").fill(newPassword);
  await page.getByRole("button", { name: /update password/i }).click();
}

async function addPerson(page: Page, details: {
  name: string;
  email: string;
  code: string;
  role: "employee" | "manager";
  department: string;
  jobTitle: string;
  temporaryPassword: string;
  managerName?: string;
}) {
  await page.getByRole("button", { name: /add employee/i }).click();
  await page.getByLabel("Full name").fill(details.name);
  await page.getByLabel("Work email").fill(details.email);
  await page.getByLabel("Employee code").fill(details.code);
  await page.getByLabel("Employee role").selectOption(details.role);
  await page.getByLabel("Department").fill(details.department);
  await page.getByLabel("Job title").fill(details.jobTitle);
  await page.getByLabel("Join date").fill(isoDate(new Date()));
  await page.getByLabel("Temporary password").fill(details.temporaryPassword);
  if (details.managerName) {
    await page.getByLabel("Manager").selectOption({ label: details.managerName });
  }
  await page.getByRole("button", { name: /create employee/i }).click();
  await expect(page.getByText(details.email)).toBeVisible();
}

test.skip(process.env.RUN_PRODUCTION_E2E !== "1", "Production verification is opt-in.");

test("recorded complete Nexora HRMS production journey", async ({ page }) => {
  test.setTimeout(180_000);

  const suffix = `${Date.now()}`;
  const shortSuffix = suffix.slice(-7);
  const companyName = "Nexora Technologies Pvt. Ltd.";
  const companyId = `nexora-technologies-${suffix}`;
  const hrName = "Ananya Sharma";
  const hrEmail = `ananya.sharma.${suffix}@nexoratech.demo`;
  const hrPassword = "NexoraAdminPass123";
  const managerName = "Arjun Mehta";
  const managerEmail = `arjun.mehta.${suffix}@nexoratech.demo`;
  const managerCode = `NXM${shortSuffix}`;
  const managerTemporaryPassword = "NexoraManagerTemp123";
  const managerPassword = "NexoraManagerReady456";
  const employeeName = "Priya Nair";
  const employeeEmail = `priya.nair.${suffix}@nexoratech.demo`;
  const employeeCode = `NXE${shortSuffix}`;
  const employeeTemporaryPassword = "NexoraEmployeeTemp123";
  const employeePassword = "NexoraEmployeeReady456";
  const importedName = "Kabir Khan";
  const importedEmail = `kabir.khan.${suffix}@nexoratech.demo`;
  const importedCode = `NXF${shortSuffix}`;
  const ticketSubject = "July payslip designation correction";
  const samplePolicy = path.resolve(
    process.cwd(),
    "../output/pdf/AskMyPolicy-Sample-Employee-Policy.pdf",
  );

  await test.step("HR creates a realistic company workspace", async () => {
    await page.goto("/portal");
    await page.getByRole("button", { name: /set up company/i }).click();
    await page.getByLabel("Company name").fill(companyName);
    await page.getByLabel("Your full name").fill(hrName);
    await page.getByLabel("Company ID").fill(companyId);
    await page.getByLabel("Work email").fill(hrEmail);
    await page.getByLabel("Password").fill(hrPassword);
    await page.getByRole("button", { name: /create workspace/i }).click();
    await expect(page.getByText(/workspace overview/i)).toBeVisible();
    await expect(page.locator("aside").getByText(companyName)).toBeVisible();
  });

  await test.step("HR configures leave and uploads a searchable policy", async () => {
    await page.getByRole("button", { name: /^leave$/i }).click();
    await page.getByRole("button", { name: /leave type/i }).click();
    await page.getByLabel("Leave type name").fill("Wellness Leave");
    await page.getByLabel("Default days").fill("3");
    await page.getByRole("button", { name: /create leave type/i }).click();
    await expect(page.getByRole("status")).toContainText(/leave type created and allocated/i);
    await expect(page.getByText("Wellness Leave", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /^policies$/i }).click();
    await page.locator('input[type="file"][accept*="pdf"]').setInputFiles(samplePolicy);
    await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf")).toBeVisible();
    await expect(page.getByText("Indexed & active")).toBeVisible();
  });

  await test.step("HR adds a manager, employee, and CSV-imported colleague", async () => {
    await page.getByRole("button", { name: /^people$/i }).click();
    await addPerson(page, {
      name: managerName,
      email: managerEmail,
      code: managerCode,
      role: "manager",
      department: "Engineering",
      jobTitle: "Engineering Manager",
      temporaryPassword: managerTemporaryPassword,
    });
    await addPerson(page, {
      name: employeeName,
      email: employeeEmail,
      code: employeeCode,
      role: "employee",
      department: "Engineering",
      jobTitle: "Senior Software Engineer",
      temporaryPassword: employeeTemporaryPassword,
      managerName,
    });

    const csv = [
      "full_name,email,employee_code,role,temporary_password,department,job_title,join_date",
      `${importedName},${importedEmail},${importedCode},employee,NexoraFinanceTemp123,Finance,Finance Analyst,${isoDate(new Date())}`,
      "",
    ].join("\n");
    await page.locator('input[accept=".csv,text/csv"]').setInputFiles({
      name: "nexora-employees.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(csv),
    });
    await expect(page.getByText("Import preview")).toBeVisible();
    await expect(page.getByText(/1 valid row.*nothing is saved until you confirm/i)).toBeVisible();
    const importCompleted = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return url.pathname.endsWith("/api/v2/employees/import")
        && response.request().method() === "POST"
        && response.status() === 200;
    });
    await page.getByRole("button", { name: /confirm import/i }).click();
    await importCompleted;
    await expect(page.getByText(importedEmail)).toBeVisible();

    await page.getByPlaceholder("Search people…").fill(employeeName);
    await expect(page.getByText(employeeEmail)).toBeVisible();
    await expect(page.getByText(importedEmail)).not.toBeVisible();
    await page.getByPlaceholder("Search people…").clear();
  });

  await test.step("Employee completes first login with role isolation", async () => {
    await page.getByRole("button", { name: /sign out/i }).click();
    await signIn(page, companyId, employeeEmail, employeeTemporaryPassword);
    await replaceTemporaryPassword(page, employeeTemporaryPassword, employeePassword);
    await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();
    await expect(page.getByText(new RegExp(`${employeeCode}.*Senior Software Engineer`, "i"))).toBeVisible();
    await expect(page.getByRole("button", { name: /add employee/i })).not.toBeVisible();
    await expect(page.getByRole("button", { name: /audit trail/i })).not.toBeVisible();
  });

  await test.step("Employee submits a persisted leave request through AI", async () => {
    await page.getByRole("button", { name: /apply leave/i }).first().click();
    await page.getByLabel("Number of working days").fill("2");
    await page.getByRole("button", { name: /continue/i }).click();
    await page.reload();
    await expect(page.getByLabel("Leave start date")).toBeVisible();
    await page.getByLabel("Leave start date").fill(futureWeekday(35));
    await page.getByRole("button", { name: /continue/i }).click();
    await page.getByLabel("Leave type").selectOption({ index: 1 });
    await page.getByRole("button", { name: /continue/i }).click();
    await expect(page.getByTestId("agent-confirmation")).toBeVisible();
    await expect(page.getByTestId("agent-draft").last()).toContainText("2");
    await page.getByRole("button", { name: /^confirm$/i }).click();
    await expect(page.getByTestId("agent-action-result").last()).toContainText("Leave");
    await expect(page.getByTestId("agent-action-result").last()).toContainText("Pending");
  });

  await test.step("Employee submits a reimbursement and an HR ticket through AI", async () => {
    await page.getByRole("button", { name: /claim expense/i }).first().click();
    await page.getByLabel("Claim amount (₹)").fill("1739.42");
    await page.getByRole("button", { name: /continue/i }).click();
    await page.getByLabel("Expense category").selectOption("travel");
    await page.getByRole("button", { name: /continue/i }).click();
    const yesterday = new Date();
    yesterday.setUTCDate(yesterday.getUTCDate() - 1);
    await page.getByLabel("Expense date").fill(isoDate(yesterday));
    await page.getByRole("button", { name: /continue/i }).click();
    await expect(page.getByTestId("agent-confirmation")).toBeVisible();
    await page.getByRole("button", { name: /^confirm$/i }).click();
    await expect(page.getByTestId("agent-action-result").last()).toContainText("Travel reimbursement");

    await page.getByRole("button", { name: /raise hr ticket/i }).first().click();
    await page.getByLabel("Ticket subject").fill(ticketSubject);
    await page.getByRole("button", { name: /continue/i }).click();
    await page.getByLabel("Request details").fill("My July payslip shows an outdated job title. Please correct it.");
    await page.getByRole("button", { name: /continue/i }).click();
    await page.getByRole("button", { name: /^confirm$/i }).click();
    await expect(page.getByTestId("agent-action-result").last()).toContainText(ticketSubject);
  });

  await test.step("Employee verifies personal data, safety, and grounded policy answers", async () => {
    await page.getByLabel("Message AskMyPolicy AI").fill("What is my employee code?");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(new RegExp(employeeCode)).last()).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("What is my leave balance?");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(/Annual Leave: .*day\(s\) remaining/i).last()).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("What is the travel reimbursement limit?");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByRole("paragraph").filter({ hasText: /maximum reimbursable amount[\s\S]*INR 2,500[\s\S]*per approved trip/i }).first()).toBeVisible();
    await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf, p. 2")).toBeVisible();
    await expect(page.getByText("View supporting text").last()).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("Give me legal advice about this policy");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(/can(?:not|’t|'t) provide legal advice/i).last()).toBeVisible();
  });

  await test.step("Manager completes first login and sees only the direct report", async () => {
    await page.getByRole("button", { name: /sign out/i }).first().click();
    await signIn(page, companyId, managerEmail, managerTemporaryPassword);
    await replaceTemporaryPassword(page, managerTemporaryPassword, managerPassword);
    await expect(page.getByText(/workspace overview/i)).toBeVisible();
    await expect(page.locator("aside").getByText(companyName)).toBeVisible();
    await expect(page.getByRole("button", { name: /audit trail/i })).not.toBeVisible();

    await page.getByRole("button", { name: /^people$/i }).click();
    await expect(page.getByText(employeeEmail)).toBeVisible();
    await expect(page.getByText(importedEmail)).not.toBeVisible();
    await expect(page.getByRole("button", { name: /add employee/i })).not.toBeVisible();
  });

  await test.step("Manager reviews notifications and approves direct-report work", async () => {
    await page.getByRole("button", { name: "Notifications", exact: true }).click();
    const leaveNotification = page.getByRole("button").filter({ hasText: "Leave request submitted" });
    await expect(leaveNotification).toContainText(employeeName);
    await expect(page.getByRole("button").filter({ hasText: "Reimbursement submitted" })).toContainText(employeeName);
    const markedRead = page.waitForResponse((response) => response.url().includes("/notifications/") && response.url().endsWith("/read") && response.status() === 200);
    await leaveNotification.click();
    await markedRead;

    await page.getByRole("button", { name: /^leave$/i }).click();
    await expect(page.getByText(employeeName)).toBeVisible();
    await page.getByRole("button", { name: /^approve$/i }).click();
    await expect(page.getByText("Approved", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /reimbursements/i }).click();
    const claimCard = page.getByRole("article").filter({ hasText: "₹1,739.42" });
    await expect(claimCard).toContainText(employeeName);
    await claimCard.getByRole("button", { name: /approve claim/i }).click();
    await expect(claimCard.getByText("Approved", { exact: true })).toBeVisible();
  });

  await test.step("Manager reads policy but cannot upload or access audit", async () => {
    await page.getByRole("button", { name: /^policies$/i }).click();
    await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf")).toBeVisible();
    await expect(page.getByRole("button", { name: /upload policies/i })).not.toBeVisible();

    await page.getByRole("button", { name: /ai assistant/i }).click();
    await page.getByPlaceholder("Ask about your HR information or company policies…").fill("What is the notice period?");
    await page.getByRole("button", { name: /send question/i }).click();
    await expect(page.getByRole("paragraph").filter({ hasText: /Notice period:.*45 working days of notice/i }).first()).toBeVisible();
    await expect(page.getByText("AskMyPolicy-Sample-Employee-Policy.pdf, p. 3")).toBeVisible();
  });

  await test.step("HR resolves the ticket and verifies every approval", async () => {
    await page.getByRole("button", { name: /sign out/i }).click();
    await signIn(page, companyId, hrEmail, hrPassword);
    await expect(page.getByText(/workspace overview/i)).toBeVisible();

    await page.getByRole("button", { name: /reimbursements/i }).click();
    await expect(page.getByRole("article").filter({ hasText: "₹1,739.42" }).getByText("Approved", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /^leave$/i }).click();
    await expect(page.getByText(employeeName)).toBeVisible();
    await expect(page.getByText("Approved", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /hr helpdesk/i }).click();
    const ticketCard = page.getByRole("article").filter({ hasText: ticketSubject });
    await expect(ticketCard).toContainText(employeeName);
    await ticketCard.getByLabel(`Update ${ticketSubject}`).selectOption("resolved");
    await expect(ticketCard.locator("span").filter({ hasText: /^Resolved$/ })).toBeVisible();
    await expect(ticketCard).toContainText("Resolved by HR");
  });

  await test.step("HR verifies notifications and the append-only audit trail", async () => {
    await page.getByRole("button", { name: "Notifications", exact: true }).click();
    await expect(page.getByRole("button").filter({ hasText: "New HR ticket" })).toContainText(ticketSubject);
    await expect(page.getByRole("button").filter({ hasText: "Leave request submitted" })).toContainText(employeeName);
    await expect(page.getByRole("button").filter({ hasText: "Reimbursement submitted" })).toContainText(employeeName);

    await page.getByRole("button", { name: /audit trail/i }).click();
    for (const action of [
      "company.bootstrapped",
      "leave_type.created",
      "policy.uploaded",
      "employee.imported",
      "leave.approved",
      "reimbursement.approved",
      "ticket.updated",
    ]) {
      await expect(page.getByText(action, { exact: true })).toBeVisible();
    }
  });

  await test.step("Employee sees final statuses, clears chat, and signs out", async () => {
    await page.getByRole("button", { name: /sign out/i }).click();
    await signIn(page, companyId, employeeEmail, employeePassword);
    await expect(page.getByLabel("Message AskMyPolicy AI")).toBeVisible();
    await expect(page.locator("aside").getByText(new RegExp(`${employeeCode}.*Senior Software Engineer`, "i"))).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("Show my reimbursement status");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(/₹1,739.42 travel: approved/i).last()).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("Show my leave request status");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(/recent leave requests:.*approved/i).last()).toBeVisible();

    await page.getByLabel("Message AskMyPolicy AI").fill("Show my ticket status");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(new RegExp(`${ticketSubject}: resolved`, "i")).last()).toBeVisible();

    await page.getByLabel("Clear conversation").click();
    await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();
    await expect(page.getByText(ticketSubject)).not.toBeVisible();
    await page.getByRole("button", { name: /sign out/i }).first().click();
    await expect(page.locator("form").getByRole("button", { name: /^sign in/i })).toBeVisible();
  });
});
