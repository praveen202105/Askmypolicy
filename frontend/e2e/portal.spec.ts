import { expect, Page, test } from "@playwright/test";

const HR = {
  user_id: "u-1",
  company_id: "c-1",
  company_name: "Acme Technologies",
  company_slug: "acme",
  employee_id: "e-1",
  employee_code: "HR-001",
  full_name: "Hema Admin",
  email: "hr@acme.test",
  role: "hr_admin",
  job_title: "HR Administrator",
  must_change_password: false,
};

const EMPLOYEE = {
  ...HR,
  user_id: "u-2",
  employee_id: "e-2",
  employee_code: "E001",
  full_name: "Esha Employee",
  email: "employee@acme.test",
  role: "employee",
  job_title: "Developer",
};

async function mockPortal(page: Page, principal: typeof HR | typeof EMPLOYEE = HR) {
  const people = [
    {
      id: principal.employee_id,
      user_id: principal.user_id,
      employee_code: principal.employee_code,
      full_name: principal.full_name,
      email: principal.email,
      role: principal.role,
      department: "People Operations",
      job_title: principal.job_title,
      join_date: "2026-01-05",
      manager_employee_id: null,
    },
  ];
  const requests: unknown[] = [];
  let agentStep = 0;

  await page.route("**/api/v2/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    let body: unknown = {};
    if (path.endsWith("/auth/me")) body = principal;
    else if (path.endsWith("/auth/bootstrap") || path.endsWith("/auth/login")) body = principal;
    else if (path.endsWith("/auth/logout")) body = { ok: true, message: "Signed out." };
    else if (path.endsWith("/dashboard")) body = { role: principal.role, employee_count: people.length, pending_leave_count: 0, open_ticket_count: 0, unread_notification_count: 1, leave_remaining: 28, pending_reimbursement_count: 0 };
    else if (path.endsWith("/employees") && request.method() === "POST") {
      const data = request.postDataJSON();
      people.push({ id: "e-3", user_id: "u-3", ...data, department: data.department ?? "", manager_employee_id: null });
      body = people.at(-1);
    } else if (path.endsWith("/employees/import/preview")) {
      body = { valid_rows: 1, errors: [], rows: [{ full_name: "Ravi Rao", email: "ravi@acme.test", employee_code: "E003", role: "employee", department: "Engineering" }] };
    } else if (path.endsWith("/employees/import")) {
      body = { valid_rows: 1, errors: [], rows: [] };
    } else if (path.endsWith("/employees")) body = people;
    else if (path.endsWith("/leave/types") && request.method() === "POST") body = { id: "lt-2", name: "Wellness Leave", default_days: 2, requires_approval: true, is_active: true };
    else if (path.endsWith("/leave/types")) body = [{ id: "lt-1", name: "Annual Leave", default_days: 18, requires_approval: true, is_active: true }];
    else if (path.endsWith("/leave/balances")) body = [{ id: "lb-1", year: 2026, employee_id: principal.employee_id, leave_type_id: "lt-1", leave_type_name: "Annual Leave", allocated_days: 18, used_days: 2, remaining_days: 16 }];
    else if (path.endsWith("/leave/requests") && request.method() === "POST") {
      requests.push({ id: "lr-1", employee_id: principal.employee_id, employee_name: principal.full_name, leave_type_id: "lt-1", leave_type_name: "Annual Leave", start_date: "2026-07-20", end_date: "2026-07-21", days: 2, reason: "Family event", status: "pending", decision_note: "", created_at: "2026-07-19T00:00:00Z" });
      body = requests.at(-1);
    } else if (path.endsWith("/leave/requests")) body = requests;
    else if (path.endsWith("/tickets")) body = [];
    else if (path.endsWith("/reimbursements")) body = [];
    else if (path.endsWith("/notifications")) body = [{ id: "n-1", title: "Workspace ready", message: "Your company workspace is ready.", kind: "info", is_read: false, created_at: "2026-07-19T00:00:00Z" }];
    else if (path.endsWith("/policies")) body = [{ id: "p-1", filename: "Leave Policy.pdf", content_hash: "hash", chunk_count: 12, created_at: "2026-07-19T00:00:00Z" }];
    else if (path.endsWith("/audit")) body = [{ id: "a-1", action: "company.bootstrapped", entity_type: "company", entity_id: "c-1", actor_name: "Hema Admin", details: {}, created_at: "2026-07-19T00:00:00Z" }];
    else if (path.endsWith("/assistant/history")) body = [];
    else if (path.endsWith("/assistant/reset")) body = { ok: true, message: "Assistant conversation cleared." };
    else if (path.endsWith("/assistant")) {
      const data = request.postDataJSON();
      const base = { thread_id: "thread-1", claims: [], action_result: null };
      if (String(data.question).match(/policy|annual leave/i) && agentStep >= 3) {
        body = { ...base, status: "answered", message: "", workflow: "", stage: "idle", controls: [], draft: {}, claims: [{ text: "Employees receive 18 days of annual leave.", citations: ["Leave Policy.pdf, p. 4"], evidence: [{ label: "Leave Policy.pdf, p. 4", text: "Annual leave entitlement is 18 working days." }] }] };
      } else if (data.action === "confirm") {
        agentStep = 3;
        body = { ...base, status: "action_completed", message: "Done — your 2-day leave request was submitted for approval.", workflow: "", stage: "idle", controls: [], draft: {}, action_result: { kind: "leave_request", id: "leave-1", status: "pending", label: "Leave · 20 Jul–21 Jul" } };
      } else if (data.values?.leave_type_id) {
        agentStep = 2;
        body = { ...base, status: "confirmation_required", message: "Ready to submit 2 working days of Annual Leave.", workflow: "apply_leave", stage: "awaiting_confirmation", controls: [{ name: "confirmation", kind: "confirmation", label: "Submit?", placeholder: "", required: true, options: [] }], draft: { leave_type: "Annual Leave", start_date: "2026-07-20", end_date: "2026-07-21", working_days: 2, balance_after: 16 } };
      } else if (data.values?.start_date) {
        agentStep = 1;
        body = { ...base, status: "needs_input", message: "Which leave type should I use?", workflow: "apply_leave", stage: "selecting_leave_type", controls: [{ name: "leave_type_id", kind: "select", label: "Leave type", placeholder: "", required: true, options: [{ value: "lt-1", label: "Annual Leave", description: "18 days available" }] }], draft: { duration: 2 } };
      } else {
        body = { ...base, status: "needs_input", message: "Choose the first working day of your leave.", workflow: "apply_leave", stage: "collecting_start_date", controls: [{ name: "start_date", kind: "date", label: "Leave start date", placeholder: "", required: true, options: [] }], draft: { duration: 2 } };
      }
    }
    else body = { ok: true, message: "Done" };
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
}

test.describe("HRMS V2 portal", () => {
  test("renders the real role-aware HR dashboard", async ({ page }) => {
    await mockPortal(page);
    await page.goto("/portal");

    await expect(page.getByRole("heading", { name: /good .* hema/i })).toBeVisible();
    await expect(page.getByText("28 days")).toBeVisible();
    await expect(page.getByRole("button", { name: /people/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /audit trail/i })).toBeVisible();
    await expect(page.getByText("Workspace ready")).toBeVisible();
  });

  test("employee lands in one AI workspace without HR navigation", async ({ page }) => {
    await mockPortal(page, EMPLOYEE);
    await page.goto("/portal");

    await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /audit trail/i })).not.toBeVisible();
    await expect(page.getByText(/E001 · Developer/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /add employee/i })).not.toBeVisible();
  });

  test("HR can add an employee through the live form contract", async ({ page }) => {
    await mockPortal(page);
    await page.goto("/portal");
    await page.getByRole("button", { name: /^people$/i }).click();
    await page.getByRole("button", { name: /add employee/i }).click();
    await page.getByPlaceholder("Full name").fill("Ravi Rao");
    await page.getByPlaceholder("Work email").fill("ravi@acme.test");
    await page.getByPlaceholder("Employee code").fill("E003");
    await page.getByPlaceholder("Department").fill("Engineering");
    await page.getByPlaceholder("Job title").fill("Developer");
    await page.locator('input[name="join_date"]').fill("2026-02-02");
    await page.getByPlaceholder("Temporary password").fill("StrongPass123");
    await page.getByRole("button", { name: /create employee/i }).click();

    await expect(page.getByText("Employee created and leave balances allocated.")).toBeVisible();
    await expect(page.getByText("ravi@acme.test")).toBeVisible();
  });

  test("employee can request leave through AI and ask a cited policy question", async ({ page }) => {
    await mockPortal(page, EMPLOYEE);
    await page.goto("/portal");
    await page.getByRole("button", { name: /apply leave/i }).first().click();
    await page.getByLabel("Leave start date").fill("2026-07-20");
    await page.getByRole("button", { name: /continue/i }).click();
    await page.getByLabel("Leave type").selectOption("lt-1");
    await page.getByRole("button", { name: /continue/i }).click();
    await expect(page.getByTestId("agent-draft").last()).toContainText("Annual Leave");
    await page.getByRole("button", { name: /^confirm$/i }).click();
    await expect(page.getByTestId("agent-action-result")).toContainText("Pending");

    await page.getByLabel("Message AskMyPolicy AI").fill("How much annual leave does policy provide?");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText("Employees receive 18 days of annual leave.")).toBeVisible();
    await expect(page.getByText("Leave Policy.pdf, p. 4")).toBeVisible();
  });

  test("HR previews CSV imports and configures leave types", async ({ page }) => {
    await mockPortal(page);
    await page.goto("/portal");
    await page.getByRole("button", { name: /^people$/i }).click();
    const csv = "full_name,email,employee_code,role,temporary_password,department,job_title,join_date\nRavi Rao,ravi@acme.test,E003,employee,StrongPass123,Engineering,Developer,2026-02-02\n";
    await page.locator('input[accept=".csv,text/csv"]').setInputFiles({ name: "employees.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
    await expect(page.getByText("Import preview")).toBeVisible();
    await expect(page.getByText(/nothing is saved until you confirm/i)).toBeVisible();
    await page.getByRole("button", { name: /confirm import/i }).click();
    await expect(page.getByText("1 employee(s) imported successfully.")).toBeVisible();

    await page.getByRole("button", { name: /^leave$/i }).click();
    await page.getByRole("button", { name: /leave type/i }).click();
    await page.getByLabel("Leave type name").fill("Wellness Leave");
    await page.getByLabel("Default days").fill("2");
    await page.getByRole("button", { name: /create leave type/i }).click();
    await expect(page.getByText(/leave type created and allocated/i)).toBeVisible();
  });

  test("mobile navigation remains usable", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockPortal(page, EMPLOYEE);
    await page.goto("/portal");
    await expect(page.getByRole("heading", { name: /what can i take care of/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /claim expense/i })).toBeVisible();
    await expect(page.getByLabel("Message AskMyPolicy AI")).toBeVisible();
  });
});
