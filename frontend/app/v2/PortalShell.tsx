"use client";

import {
  Activity,
  Bell,
  Bot,
  Building2,
  CalendarDays,
  Check,
  ChevronRight,
  CircleHelp,
  Clock3,
  FileCheck2,
  FileText,
  Gauge,
  KeyRound,
  LifeBuoy,
  LoaderCircle,
  LogOut,
  Menu,
  MessageSquareText,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  TicketCheck,
  Upload,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { jsonBody, portalApi, PortalApiError } from "./api";
import { EmployeeAgentWorkspace } from "./EmployeeAgentWorkspace";
import type {
  AssistantAnswer,
  AuditEvent,
  Dashboard,
  Employee,
  LeaveBalance,
  LeaveRequest,
  LeaveType,
  Notification,
  Policy,
  Principal,
  Reimbursement,
  Ticket,
} from "./types";

type Section =
  | "overview"
  | "people"
  | "leave"
  | "tickets"
  | "expenses"
  | "policies"
  | "assistant"
  | "notifications"
  | "audit";

type Flash = { kind: "success" | "error"; text: string } | null;

const fieldClass =
  "w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:ring-4 focus:ring-indigo-100";
const primaryButton =
  "inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50";
const secondaryButton =
  "inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50";

function humanize(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(
    new Date(value),
  );
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex min-h-56 items-center justify-center gap-3 text-sm text-slate-500">
      <LoaderCircle className="h-5 w-5 animate-spin text-indigo-600" /> {label}
    </div>
  );
}

function EmptyState({ icon: Icon, title, body }: { icon: typeof Users; title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-12 text-center">
      <span className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-indigo-600 shadow-sm">
        <Icon className="h-6 w-6" />
      </span>
      <h3 className="font-semibold text-slate-900">{title}</h3>
      <p className="mx-auto mt-1 max-w-md text-sm leading-6 text-slate-500">{body}</p>
    </div>
  );
}

function PageHeader({ eyebrow, title, body, action }: { eyebrow: string; title: string; body: string; action?: React.ReactNode }) {
  return (
    <div className="mb-7 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <p className="mb-2 text-xs font-bold uppercase tracking-[0.2em] text-indigo-600">{eyebrow}</p>
        <h1 className="text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">{body}</p>
      </div>
      {action}
    </div>
  );
}

function AuthScreen({ onAuthenticated }: { onAuthenticated: (principal: Principal) => void }) {
  const [mode, setMode] = useState<"login" | "setup">("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const principal = await portalApi<Principal>(
        mode === "login" ? "/auth/login" : "/auth/bootstrap",
        { method: "POST", ...jsonBody(data) },
      );
      onAuthenticated(principal);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="portal-auth min-h-screen overflow-hidden bg-slate-950 text-white">
      <div className="portal-auth-glow" />
      <div className="relative mx-auto grid min-h-screen max-w-7xl items-center gap-12 px-5 py-10 lg:grid-cols-[1.08fr_0.92fr] lg:px-10">
        <section className="hidden lg:block">
          <div className="mb-12 flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-500 shadow-lg shadow-indigo-500/30">
              <Building2 className="h-6 w-6" />
            </span>
            <div><p className="text-lg font-bold">AskMyPolicy HR</p><p className="text-xs text-slate-400">Your company. One intelligent workspace.</p></div>
          </div>
          <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-indigo-400/20 bg-indigo-400/10 px-3 py-1.5 text-xs font-semibold text-indigo-200">
            <Sparkles className="h-3.5 w-3.5" /> Private, grounded HR intelligence
          </p>
          <h1 className="max-w-xl text-5xl font-bold leading-[1.08] tracking-tight">
            HR work that feels <span className="text-indigo-400">effortless.</span>
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-8 text-slate-300">
            Manage people, leave, employee requests, policies, and answers in a secure company workspace—with every sensitive action recorded.
          </p>
          <div className="mt-10 grid max-w-xl grid-cols-2 gap-4">
            {[
              [ShieldCheck, "Tenant isolated", "Every company has a private data boundary."],
              [Bot, "Evidence first AI", "Answers cite your uploaded policy pages."],
              [Activity, "Auditable", "Important HR changes leave a trace."],
              [Gauge, "One workspace", "Employees and HR share a single source of truth."],
            ].map(([Icon, title, body]) => {
              const FeatureIcon = Icon as typeof ShieldCheck;
              return <div key={String(title)} className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 backdrop-blur"><FeatureIcon className="mb-3 h-5 w-5 text-indigo-300" /><p className="text-sm font-semibold">{String(title)}</p><p className="mt-1 text-xs leading-5 text-slate-400">{String(body)}</p></div>;
            })}
          </div>
        </section>

        <section className="mx-auto w-full max-w-lg rounded-[28px] border border-white/10 bg-white p-6 text-slate-900 shadow-2xl shadow-black/30 sm:p-8">
          <div className="mb-7 flex items-center gap-3 lg:hidden">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white"><Building2 className="h-5 w-5" /></span>
            <div><p className="font-bold">AskMyPolicy HR</p><p className="text-xs text-slate-500">Intelligent HR workspace</p></div>
          </div>
          <div className="mb-7 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <button className={`rounded-lg py-2 text-sm font-semibold transition ${mode === "login" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`} onClick={() => { setMode("login"); setError(""); }}>Sign in</button>
            <button className={`rounded-lg py-2 text-sm font-semibold transition ${mode === "setup" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"}`} onClick={() => { setMode("setup"); setError(""); }}>Set up company</button>
          </div>
          <h2 className="text-2xl font-bold tracking-tight">{mode === "login" ? "Welcome back" : "Create your HR workspace"}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-500">{mode === "login" ? "Use your company ID and work account to continue." : "The first account becomes your company’s HR administrator."}</p>
          <form className="mt-7 space-y-4" onSubmit={submit}>
            {mode === "setup" && <>
              <label className="block text-sm font-semibold text-slate-700">Company name<input className={`${fieldClass} mt-1.5`} name="company_name" placeholder="Acme Technologies" required minLength={2} /></label>
              <label className="block text-sm font-semibold text-slate-700">Your full name<input className={`${fieldClass} mt-1.5`} name="full_name" placeholder="Aarav Sharma" required minLength={2} /></label>
            </>}
            <label className="block text-sm font-semibold text-slate-700">Company ID<input className={`${fieldClass} mt-1.5`} name="company_slug" placeholder="acme" required minLength={2} pattern="[A-Za-z0-9-]+" /></label>
            <label className="block text-sm font-semibold text-slate-700">Work email<input className={`${fieldClass} mt-1.5`} name="email" type="email" placeholder="you@company.com" required /></label>
            <label className="block text-sm font-semibold text-slate-700">Password<input className={`${fieldClass} mt-1.5`} name="password" type="password" placeholder="At least 10 characters" required minLength={mode === "setup" ? 10 : 1} /></label>
            {error && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700">{error}</p>}
            <button className={`${primaryButton} w-full py-3`} disabled={busy}>{busy ? <><LoaderCircle className="h-4 w-4 animate-spin" /> Please wait</> : mode === "login" ? <>Sign in <ChevronRight className="h-4 w-4" /></> : <>Create workspace <ChevronRight className="h-4 w-4" /></>}</button>
          </form>
          <p className="mt-6 flex items-center justify-center gap-2 text-center text-xs text-slate-400"><KeyRound className="h-3.5 w-3.5" /> Passwords and sessions are stored securely.</p>
        </section>
      </div>
    </main>
  );
}

function PasswordGate({ principal, onDone }: { principal: Principal; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try { await portalApi("/auth/change-password", { method: "POST", ...jsonBody(data) }); onDone(); }
    catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  }
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"><div className="w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl"><span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-100 text-amber-700"><KeyRound className="h-6 w-6" /></span><h2 className="mt-5 text-xl font-bold text-slate-950">Protect your account</h2><p className="mt-2 text-sm leading-6 text-slate-500">Hi {principal.full_name.split(" ")[0]}, replace the temporary password HR gave you before continuing.</p><form className="mt-6 space-y-4" onSubmit={submit}><input className={fieldClass} name="current_password" type="password" placeholder="Current temporary password" required /><input className={fieldClass} name="new_password" type="password" placeholder="New strong password" required minLength={10} />{error && <p className="text-sm text-rose-600">{error}</p>}<button className={`${primaryButton} w-full`} disabled={busy}>{busy && <LoaderCircle className="h-4 w-4 animate-spin" />} Update password</button></form></div></div>;
}

function StatusPill({ status }: { status: string }) {
  const tone = status === "approved" || status === "resolved" ? "bg-emerald-50 text-emerald-700 ring-emerald-600/10" : status === "rejected" || status === "closed" || status === "cancelled" ? "bg-slate-100 text-slate-600 ring-slate-500/10" : "bg-amber-50 text-amber-700 ring-amber-600/10";
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${tone}`}>{humanize(status)}</span>;
}

export function PortalShell() {
  const [principal, setPrincipal] = useState<Principal | null>(null);
  const [booting, setBooting] = useState(true);
  const [section, setSection] = useState<Section>("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [loading, setLoading] = useState(false);
  const [flash, setFlash] = useState<Flash>(null);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [leaveTypes, setLeaveTypes] = useState<LeaveType[]>([]);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [leaveRequests, setLeaveRequests] = useState<LeaveRequest[]>([]);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [reimbursements, setReimbursements] = useState<Reimbursement[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const flashTimeout = useRef<number | null>(null);

  const notifyFlash = useCallback((next: Flash) => {
    if (flashTimeout.current !== null) window.clearTimeout(flashTimeout.current);
    setFlash(next);
    flashTimeout.current = next
      ? window.setTimeout(() => { setFlash(null); flashTimeout.current = null; }, 4500)
      : null;
  }, []);

  useEffect(() => () => {
    if (flashTimeout.current !== null) window.clearTimeout(flashTimeout.current);
  }, []);

  useEffect(() => {
    portalApi<Principal>("/auth/me")
      .then(setPrincipal)
      .catch((error) => { if (!(error instanceof PortalApiError && error.status === 401)) setFlash({ kind: "error", text: errorMessage(error) }); })
      .finally(() => setBooting(false));
  }, []);

  const loadSection = useCallback(async (next: Section, user: Principal) => {
    setLoading(true);
    try {
      if (next === "overview") {
        const [summary, alerts] = await Promise.all([portalApi<Dashboard>("/dashboard"), portalApi<Notification[]>("/notifications")]);
        setDashboard(summary); setNotifications(alerts);
      } else if (next === "people") setEmployees(await portalApi<Employee[]>("/employees"));
      else if (next === "leave") {
        const [types, ownBalances, requests] = await Promise.all([portalApi<LeaveType[]>("/leave/types"), portalApi<LeaveBalance[]>("/leave/balances"), portalApi<LeaveRequest[]>("/leave/requests")]);
        setLeaveTypes(types); setBalances(ownBalances); setLeaveRequests(requests);
      } else if (next === "tickets") setTickets(await portalApi<Ticket[]>("/tickets"));
      else if (next === "expenses") setReimbursements(await portalApi<Reimbursement[]>("/reimbursements"));
      else if (next === "notifications") setNotifications(await portalApi<Notification[]>("/notifications"));
      else if (next === "policies") setPolicies(await portalApi<Policy[]>("/policies"));
      else if (next === "audit" && user.role === "hr_admin") setAuditEvents(await portalApi<AuditEvent[]>("/audit"));
    } catch (cause) { notifyFlash({ kind: "error", text: errorMessage(cause) }); }
    finally { setLoading(false); }
  }, [notifyFlash]);

  useEffect(() => {
    if (principal && !principal.must_change_password) void loadSection(section, principal);
  }, [principal, section, loadSection]);

  function navigate(next: Section) { setSection(next); setMobileNav(false); }

  async function logout() {
    try { await portalApi("/auth/logout", { method: "POST" }); }
    finally { setPrincipal(null); setSection("overview"); }
  }

  if (booting) return <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300"><LoaderCircle className="mr-3 h-6 w-6 animate-spin text-indigo-400" /> Opening secure workspace…</main>;
  if (!principal) return <AuthScreen onAuthenticated={(user) => { setPrincipal(user); setBooting(false); }} />;
  if (principal.role === "employee") return <><EmployeeAgentWorkspace principal={principal} onLogout={logout} />{principal.must_change_password && <PasswordGate principal={principal} onDone={() => setPrincipal({ ...principal, must_change_password: false })} />}</>;

  const nav = [
    { id: "overview" as const, label: "Overview", icon: Gauge },
    { id: "people" as const, label: "People", icon: Users },
    { id: "leave" as const, label: "Leave", icon: CalendarDays },
    { id: "tickets" as const, label: "HR helpdesk", icon: LifeBuoy },
    { id: "expenses" as const, label: "Reimbursements", icon: FileCheck2 },
    { id: "policies" as const, label: "Policies", icon: FileText },
    { id: "assistant" as const, label: "AI assistant", icon: Sparkles },
    { id: "notifications" as const, label: "Notifications", icon: Bell },
    ...(principal.role === "hr_admin" ? [{ id: "audit" as const, label: "Audit trail", icon: Activity }] : []),
  ];

  return (
    <main className="min-h-screen bg-[#f5f7fb] text-slate-900">
      {principal.must_change_password && <PasswordGate principal={principal} onDone={() => setPrincipal({ ...principal, must_change_password: false })} />}
      {flash && <div role="status" className={`fixed right-4 top-4 z-[60] flex max-w-md items-start gap-3 rounded-2xl border px-4 py-3 text-sm shadow-xl ${flash.kind === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-rose-200 bg-rose-50 text-rose-800"}`}>{flash.kind === "success" ? <Check className="mt-0.5 h-4 w-4 shrink-0" /> : <CircleHelp className="mt-0.5 h-4 w-4 shrink-0" />}<span>{flash.text}</span><button aria-label="Dismiss" onClick={() => setFlash(null)}><X className="h-4 w-4" /></button></div>}

      <aside className={`fixed inset-y-0 left-0 z-40 flex w-[270px] flex-col bg-slate-950 text-white transition-transform lg:translate-x-0 ${mobileNav ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex h-20 items-center gap-3 border-b border-white/10 px-6">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500 shadow-lg shadow-indigo-500/25"><Building2 className="h-5 w-5" /></span>
          <div className="min-w-0"><p className="truncate font-bold">AskMyPolicy HR</p><p className="truncate text-xs text-slate-400">{principal.company_name}</p></div>
          <button className="ml-auto lg:hidden" aria-label="Close menu" onClick={() => setMobileNav(false)}><X className="h-5 w-5" /></button>
        </div>
        <nav className="flex-1 overflow-y-auto px-3 py-5">
          <p className="px-3 pb-2 text-[10px] font-bold uppercase tracking-[0.22em] text-slate-500">Workspace</p>
          {nav.map(({ id, label, icon: Icon }) => <button key={id} onClick={() => navigate(id)} className={`mb-1 flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition ${section === id ? "bg-indigo-500 text-white shadow-lg shadow-indigo-950/20" : "text-slate-300 hover:bg-white/[0.06] hover:text-white"}`}><Icon className="h-[18px] w-[18px]" />{label}{id === "notifications" && dashboard && dashboard.unread_notification_count > 0 && <span className="ml-auto rounded-full bg-rose-500 px-1.5 py-0.5 text-[10px] text-white">{dashboard.unread_notification_count}</span>}</button>)}
        </nav>
        <div className="border-t border-white/10 p-4">
          <div className="mb-3 flex items-center gap-3 rounded-xl bg-white/[0.04] p-3"><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-400/20 text-sm font-bold text-indigo-200">{principal.full_name.split(" ").map((part) => part[0]).slice(0, 2).join("")}</span><div className="min-w-0"><p className="truncate text-sm font-semibold">{principal.full_name}</p><p className="truncate text-xs text-slate-400">{humanize(principal.role)}</p></div></div>
          <button onClick={logout} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-slate-400 transition hover:bg-white/[0.06] hover:text-white"><LogOut className="h-4 w-4" /> Sign out</button>
        </div>
      </aside>
      {mobileNav && <button className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden" aria-label="Close navigation" onClick={() => setMobileNav(false)} />}

      <div className="min-h-screen lg:pl-[270px]">
        <header className="sticky top-0 z-20 flex h-20 items-center border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur-xl sm:px-7">
          <button className="mr-3 rounded-xl border border-slate-200 p-2 lg:hidden" aria-label="Open navigation" onClick={() => setMobileNav(true)}><Menu className="h-5 w-5" /></button>
          <div><p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{principal.company_name}</p><p className="text-sm font-bold text-slate-800">{humanize(section)}</p></div>
          <div className="ml-auto flex items-center gap-2"><button onClick={() => navigate("assistant")} className="hidden items-center gap-2 rounded-xl bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-700 transition hover:bg-indigo-100 sm:flex"><Sparkles className="h-4 w-4" /> Ask HR AI</button><button onClick={() => navigate("notifications")} className="relative rounded-xl border border-slate-200 bg-white p-2.5 text-slate-600 hover:bg-slate-50" aria-label="Notifications"><Bell className="h-5 w-5" />{dashboard && dashboard.unread_notification_count > 0 && <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-rose-500" />}</button></div>
        </header>
        <div className="mx-auto max-w-[1500px] px-4 py-7 sm:px-7 lg:py-9">
          {loading ? <Spinner /> : <>
            {section === "overview" && <Overview principal={principal} dashboard={dashboard} notifications={notifications} onNavigate={navigate} />}
            {section === "people" && <People principal={principal} employees={employees} onReload={() => loadSection("people", principal)} flash={notifyFlash} />}
            {section === "leave" && <Leave principal={principal} types={leaveTypes} balances={balances} requests={leaveRequests} onReload={() => Promise.all([loadSection("leave", principal), loadSection("overview", principal)])} flash={notifyFlash} />}
            {section === "tickets" && <Tickets principal={principal} tickets={tickets} onReload={() => loadSection("tickets", principal)} flash={notifyFlash} />}
            {section === "expenses" && <Reimbursements principal={principal} items={reimbursements} onReload={() => Promise.all([loadSection("expenses", principal), loadSection("overview", principal)])} flash={notifyFlash} />}
            {section === "policies" && <Policies principal={principal} policies={policies} onReload={() => loadSection("policies", principal)} flash={notifyFlash} />}
            {section === "assistant" && <Assistant />}
            {section === "notifications" && <Notifications items={notifications} onReload={() => loadSection("notifications", principal)} flash={notifyFlash} />}
            {section === "audit" && <Audit items={auditEvents} />}
          </>}
        </div>
      </div>
    </main>
  );
}

function Overview({ principal, dashboard, notifications, onNavigate }: { principal: Principal; dashboard: Dashboard | null; notifications: Notification[]; onNavigate: (section: Section) => void }) {
  const firstName = principal.full_name.split(" ")[0];
  const cards = [
    { label: principal.role === "employee" ? "Your profile" : principal.role === "manager" ? "Direct reports" : "Employees", value: dashboard?.employee_count ?? 0, detail: principal.role === "employee" ? principal.employee_code : "Active workspace records", icon: Users, tone: "bg-indigo-50 text-indigo-600", section: "people" as Section },
    { label: "Leave remaining", value: `${dashboard?.leave_remaining ?? 0} days`, detail: "Across this year's balances", icon: CalendarDays, tone: "bg-emerald-50 text-emerald-600", section: "leave" as Section },
    { label: "Pending leave", value: dashboard?.pending_leave_count ?? 0, detail: principal.role === "employee" ? "Your requests awaiting action" : "Requests needing review", icon: Clock3, tone: "bg-amber-50 text-amber-600", section: "leave" as Section },
    { label: "Open HR tickets", value: dashboard?.open_ticket_count ?? 0, detail: "Open and in progress", icon: TicketCheck, tone: "bg-sky-50 text-sky-600", section: "tickets" as Section },
    { label: "Pending expenses", value: dashboard?.pending_reimbursement_count ?? 0, detail: principal.role === "manager" ? "Direct-report claims" : "Claims awaiting review", icon: FileCheck2, tone: "bg-violet-50 text-violet-600", section: "expenses" as Section },
  ];
  return <>
    <PageHeader eyebrow="Workspace overview" title={`Good ${new Date().getHours() < 12 ? "morning" : new Date().getHours() < 18 ? "afternoon" : "evening"}, ${firstName}`} body="Here’s what needs attention across your HR workspace today." action={<button onClick={() => onNavigate("assistant")} className={primaryButton}><Sparkles className="h-4 w-4" /> Ask the assistant</button>} />
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{cards.map(({ label, value, detail, icon: Icon, tone, section }) => <button key={label} onClick={() => onNavigate(section)} className="group rounded-2xl border border-slate-200/80 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lg hover:shadow-slate-200/50"><span className={`mb-5 flex h-11 w-11 items-center justify-center rounded-xl ${tone}`}><Icon className="h-5 w-5" /></span><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-1 text-2xl font-bold tracking-tight text-slate-950">{value}</p><p className="mt-2 flex items-center gap-1 text-xs text-slate-400">{detail}<ChevronRight className="h-3 w-3 transition group-hover:translate-x-0.5" /></p></button>)}</div>
    <div className="mt-6 grid gap-6 xl:grid-cols-[1.4fr_0.6fr]">
      <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><div><h2 className="font-bold">Quick actions</h2><p className="mt-0.5 text-xs text-slate-500">Common work, one click away</p></div><Sparkles className="h-5 w-5 text-indigo-500" /></div><div className="grid gap-3 p-5 sm:grid-cols-2">{[[CalendarDays, "Request leave", "Plan time away", "leave"], [LifeBuoy, "Raise an HR ticket", "Get help from HR", "tickets"], [FileCheck2, "Browse policies", "Find company guidance", "policies"], [MessageSquareText, "Ask HR AI", "Get a grounded answer", "assistant"]].map(([Icon, title, body, target]) => { const ActionIcon = Icon as typeof CalendarDays; return <button key={String(title)} onClick={() => onNavigate(target as Section)} className="flex items-center gap-3 rounded-xl border border-slate-200 p-3 text-left transition hover:border-indigo-200 hover:bg-indigo-50/40"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-600"><ActionIcon className="h-5 w-5" /></span><span><span className="block text-sm font-semibold">{String(title)}</span><span className="block text-xs text-slate-500">{String(body)}</span></span></button>; })}</div></section>
      <section className="rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><div><h2 className="font-bold">Notifications</h2><p className="mt-0.5 text-xs text-slate-500">Latest updates</p></div><button onClick={() => onNavigate("notifications")} className="text-xs font-semibold text-indigo-600">View all</button></div><div className="p-3">{notifications.length ? notifications.slice(0, 4).map((item) => <div key={item.id} className="flex gap-3 rounded-xl px-2 py-3"><span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${item.is_read ? "bg-slate-300" : "bg-indigo-500"}`} /><div><p className="text-sm font-semibold text-slate-800">{item.title}</p><p className="mt-0.5 line-clamp-2 text-xs leading-5 text-slate-500">{item.message}</p></div></div>) : <p className="px-2 py-10 text-center text-sm text-slate-400">You’re all caught up.</p>}</div></section>
    </div>
  </>;
}

function People({ principal, employees, onReload, flash }: { principal: Principal; employees: Employee[]; onReload: () => Promise<void>; flash: (value: Flash) => void }) {
  const [showForm, setShowForm] = useState(false); const [busy, setBusy] = useState(false); const [query, setQuery] = useState(""); const csvRef = useRef<HTMLInputElement>(null);
  const [csvPreview, setCsvPreview] = useState<{ file: File; valid_rows: number; errors: string[]; rows: Record<string, string>[] } | null>(null);
  const filtered = useMemo(() => employees, [employees]);
  const visible = filtered.filter((item) => `${item.full_name} ${item.email} ${item.employee_code} ${item.department}`.toLowerCase().includes(query.toLowerCase()));
  async function addEmployee(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); const form = event.currentTarget; const data = Object.fromEntries(new FormData(form)); try { await portalApi("/employees", { method: "POST", ...jsonBody(data) }); form.reset(); setShowForm(false); flash({ kind: "success", text: "Employee created and leave balances allocated." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  async function previewCsv(file: File) { setBusy(true); const data = new FormData(); data.append("file", file); try { const result = await portalApi<{ valid_rows: number; errors: string[]; rows: Record<string, string>[] }>("/employees/import/preview", { method: "POST", body: data }); setCsvPreview({ file, ...result }); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); if (csvRef.current) csvRef.current.value = ""; } }
  async function confirmCsv() { if (!csvPreview || csvPreview.errors.length) return; setBusy(true); const data = new FormData(); data.append("file", csvPreview.file); try { const result = await portalApi<{ valid_rows: number }>("/employees/import", { method: "POST", body: data }); setCsvPreview(null); flash({ kind: "success", text: `${result.valid_rows} employee(s) imported successfully.` }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  return <><PageHeader eyebrow="People directory" title={principal.role === "employee" ? "My profile" : "Your people, clearly organized"} body={principal.role === "hr_admin" ? "Add employees, assign managers, and keep the company directory accurate." : principal.role === "manager" ? "View the employees who report directly to you." : "Review your role and employment details."} action={principal.role === "hr_admin" ? <div className="flex gap-2"><input ref={csvRef} type="file" accept=".csv,text/csv" className="hidden" onChange={(event) => event.target.files?.[0] && previewCsv(event.target.files[0])} /><button className={secondaryButton} disabled={busy} onClick={() => csvRef.current?.click()}><Upload className="h-4 w-4" /> Import CSV</button><button className={primaryButton} onClick={() => setShowForm(!showForm)}><UserPlus className="h-4 w-4" /> Add employee</button></div> : undefined} />
    {showForm && <form onSubmit={addEmployee} className="mb-6 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm"><div className="mb-5 flex items-center justify-between"><div><h2 className="font-bold">New employee</h2><p className="text-xs text-slate-500">A secure temporary password is required.</p></div><button type="button" aria-label="Close employee form" onClick={() => setShowForm(false)}><X className="h-5 w-5 text-slate-400" /></button></div><div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4"><input aria-label="Full name" className={fieldClass} name="full_name" placeholder="Full name" required /><input aria-label="Work email" className={fieldClass} name="email" type="email" placeholder="Work email" required /><input aria-label="Employee code" className={fieldClass} name="employee_code" placeholder="Employee code" required /><select aria-label="Employee role" className={fieldClass} name="role"><option value="employee">Employee</option><option value="manager">Manager</option><option value="hr_admin">HR admin</option></select><input aria-label="Department" className={fieldClass} name="department" placeholder="Department" /><input aria-label="Job title" className={fieldClass} name="job_title" placeholder="Job title" /><input aria-label="Join date" className={fieldClass} name="join_date" type="date" required /><input aria-label="Temporary password" className={fieldClass} name="temporary_password" type="password" placeholder="Temporary password" required minLength={10} /><select aria-label="Manager" className={fieldClass} name="manager_employee_id" defaultValue=""><option value="">No manager</option>{employees.filter((item) => item.role !== "employee").map((item) => <option key={item.id} value={item.id}>{item.full_name}</option>)}</select></div><div className="mt-4 flex justify-end"><button className={primaryButton} disabled={busy}>{busy && <LoaderCircle className="h-4 w-4 animate-spin" />} Create employee</button></div></form>}
    {csvPreview && <section className="mb-6 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm"><div className="flex items-start justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-wider text-indigo-600">Import preview</p><h2 className="mt-1 font-bold">{csvPreview.file.name}</h2><p className="mt-1 text-sm text-slate-500">{csvPreview.valid_rows} valid row(s). Nothing is saved until you confirm.</p></div><button aria-label="Close CSV preview" onClick={() => setCsvPreview(null)}><X className="h-5 w-5 text-slate-400" /></button></div>{csvPreview.errors.length > 0 && <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{csvPreview.errors.map((error) => <p key={error}>{error}</p>)}</div>}<div className="mt-4 flex justify-end gap-2"><button className={secondaryButton} onClick={() => setCsvPreview(null)}>Cancel</button><button className={primaryButton} disabled={busy || csvPreview.errors.length > 0} onClick={confirmCsv}>{busy && <LoaderCircle className="h-4 w-4 animate-spin" />} Confirm import</button></div></section>}
    <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-100 p-4"><div className="relative w-full max-w-sm"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><input className={`${fieldClass} pl-9`} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search people…" /></div><p className="ml-4 whitespace-nowrap text-xs font-semibold text-slate-400">{visible.length} record(s)</p></div>{visible.length ? <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left"><thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3 font-semibold">Employee</th><th className="px-5 py-3 font-semibold">Code</th><th className="px-5 py-3 font-semibold">Department</th><th className="px-5 py-3 font-semibold">Role</th><th className="px-5 py-3 font-semibold">Joined</th></tr></thead><tbody className="divide-y divide-slate-100">{visible.map((item) => <tr key={item.id} className="hover:bg-slate-50/60"><td className="px-5 py-4"><div className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-100 text-sm font-bold text-indigo-700">{item.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("")}</span><div><p className="text-sm font-semibold">{item.full_name}</p><p className="text-xs text-slate-500">{item.email}</p></div></div></td><td className="px-5 py-4 text-sm text-slate-600">{item.employee_code}</td><td className="px-5 py-4"><p className="text-sm font-medium">{item.department || "—"}</p><p className="text-xs text-slate-500">{item.job_title || "No title"}</p></td><td className="px-5 py-4"><StatusPill status={item.role} /></td><td className="px-5 py-4 text-sm text-slate-500">{formatDate(item.join_date)}</td></tr>)}</tbody></table></div> : <div className="p-5"><EmptyState icon={Users} title="No people found" body={query ? "Try a different search." : "Add an employee to begin building your company directory."} /></div>}</section>
  </>;
}

function Leave({ principal, types, balances, requests, onReload, flash }: { principal: Principal; types: LeaveType[]; balances: LeaveBalance[]; requests: LeaveRequest[]; onReload: () => Promise<unknown>; flash: (value: Flash) => void }) {
  const [showForm, setShowForm] = useState(false); const [showTypeForm, setShowTypeForm] = useState(false); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); const form = event.currentTarget; const data = Object.fromEntries(new FormData(form)); try { await portalApi("/leave/requests", { method: "POST", ...jsonBody(data) }); form.reset(); setShowForm(false); flash({ kind: "success", text: "Leave request submitted for review." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  async function decide(id: string, decision: "approved" | "rejected") { setBusy(true); try { await portalApi(`/leave/requests/${id}/decision`, { method: "POST", ...jsonBody({ decision, note: "" }) }); flash({ kind: "success", text: `Leave request ${decision}.` }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  async function cancel(id: string) { setBusy(true); try { await portalApi(`/leave/requests/${id}/cancel`, { method: "POST" }); flash({ kind: "success", text: "Leave request cancelled." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  async function createType(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); const form = event.currentTarget; const raw = Object.fromEntries(new FormData(form)); const body = { ...raw, default_days: Number(raw.default_days), requires_approval: true }; try { await portalApi("/leave/types", { method: "POST", ...jsonBody(body) }); form.reset(); setShowTypeForm(false); flash({ kind: "success", text: "Leave type created and allocated to current employees." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  return <><PageHeader eyebrow="Time away" title="Leave without the paperwork" body="Check balances, request time away, and track every decision in one place." action={<div className="flex gap-2">{principal.role === "hr_admin" && <button className={secondaryButton} onClick={() => setShowTypeForm(!showTypeForm)}><Plus className="h-4 w-4" /> Leave type</button>}<button className={primaryButton} onClick={() => setShowForm(!showForm)}><Plus className="h-4 w-4" /> Request leave</button></div>} />
    <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{balances.map((item, index) => <div key={item.id} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"><div className="flex items-start justify-between"><span className={`flex h-10 w-10 items-center justify-center rounded-xl ${index % 2 ? "bg-sky-50 text-sky-600" : "bg-emerald-50 text-emerald-600"}`}><CalendarDays className="h-5 w-5" /></span><span className="text-xs font-semibold text-slate-400">{item.year ?? new Date().getFullYear()}</span></div><p className="mt-5 text-sm font-medium text-slate-500">{item.leave_type_name}</p><p className="mt-1 text-3xl font-bold tracking-tight">{item.remaining_days}<span className="ml-1 text-sm font-medium text-slate-400">days left</span></p><div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-emerald-500" style={{ width: `${Math.max(0, Math.min(100, (item.remaining_days / item.allocated_days) * 100))}%` }} /></div><p className="mt-2 text-xs text-slate-400">{item.used_days} used of {item.allocated_days} allocated</p></div>)}</div>
    {showTypeForm && <form onSubmit={createType} className="mb-6 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm"><div className="mb-4 flex justify-between"><div><h2 className="font-bold">Create leave type</h2><p className="text-xs text-slate-500">The default allocation is applied to every current employee for this year.</p></div><button type="button" aria-label="Close leave type form" onClick={() => setShowTypeForm(false)}><X className="h-5 w-5 text-slate-400" /></button></div><div className="grid gap-4 md:grid-cols-[1fr_220px_auto]"><input aria-label="Leave type name" name="name" className={fieldClass} placeholder="e.g. Parental Leave" required /><input aria-label="Default days" name="default_days" type="number" min="0" max="365" step="0.5" className={fieldClass} placeholder="Default days" required /><button className={primaryButton} disabled={busy}>Create leave type</button></div></form>}
    {showForm && <form onSubmit={submit} className="mb-6 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm"><div className="mb-4 flex justify-between"><div><h2 className="font-bold">Request leave</h2><p className="text-xs text-slate-500">Weekends are excluded automatically.</p></div><button type="button" aria-label="Close leave request form" onClick={() => setShowForm(false)}><X className="h-5 w-5 text-slate-400" /></button></div><div className="grid gap-4 md:grid-cols-4"><select aria-label="Leave type" name="leave_type_id" className={fieldClass} required defaultValue=""><option value="" disabled>Leave type</option>{types.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><input aria-label="Leave start date" name="start_date" type="date" className={fieldClass} required /><input aria-label="Leave end date" name="end_date" type="date" className={fieldClass} required /><input aria-label="Leave reason" name="reason" className={fieldClass} placeholder="Reason (optional)" /></div><div className="mt-4 flex justify-end"><button className={primaryButton} disabled={busy}>{busy && <LoaderCircle className="h-4 w-4 animate-spin" />} Submit request</button></div></form>}
    <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="border-b border-slate-100 px-5 py-4"><h2 className="font-bold">Leave requests</h2><p className="text-xs text-slate-500">{principal.role === "employee" ? "Your request history" : "Your requests and team approvals"}</p></div>{requests.length ? <div className="divide-y divide-slate-100">{requests.map((item) => { const canReview = item.status === "pending" && item.employee_id !== principal.employee_id && ["manager", "hr_admin"].includes(principal.role); return <div key={item.id} className="flex flex-col gap-4 px-5 py-4 md:flex-row md:items-center"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600"><CalendarDays className="h-5 w-5" /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{item.leave_type_name}</p><StatusPill status={item.status} /></div><p className="mt-1 text-sm text-slate-500">{item.employee_name} · {formatDate(item.start_date)} – {formatDate(item.end_date)} · {item.days} working day(s)</p>{item.reason && <p className="mt-1 text-xs text-slate-400">{item.reason}</p>}</div>{canReview ? <div className="flex gap-2"><button disabled={busy} onClick={() => decide(item.id, "rejected")} className={secondaryButton}>Reject</button><button disabled={busy} onClick={() => decide(item.id, "approved")} className={primaryButton}>Approve</button></div> : item.status === "pending" && item.employee_id === principal.employee_id ? <button disabled={busy} onClick={() => cancel(item.id)} className={secondaryButton}>Cancel</button> : null}</div>; })}</div> : <div className="p-5"><EmptyState icon={CalendarDays} title="No leave requests" body="Your submitted requests and team approvals will appear here." /></div>}</section>
  </>;
}

function Tickets({ principal, tickets, onReload, flash }: { principal: Principal; tickets: Ticket[]; onReload: () => Promise<void>; flash: (value: Flash) => void }) {
  const [showForm, setShowForm] = useState(false); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); setBusy(true); const form = event.currentTarget; const data = Object.fromEntries(new FormData(form)); try { await portalApi("/tickets", { method: "POST", ...jsonBody(data) }); form.reset(); setShowForm(false); flash({ kind: "success", text: "HR ticket created." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  async function update(id: string, status: string) { setBusy(true); try { await portalApi(`/tickets/${id}`, { method: "PATCH", ...jsonBody({ status, resolution: status === "resolved" ? "Resolved by HR" : "" }) }); flash({ kind: "success", text: "Ticket status updated." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); } }
  return <><PageHeader eyebrow="HR helpdesk" title="Help that doesn’t get lost" body="Raise a private HR request and follow its progress from open to resolved." action={<button className={primaryButton} onClick={() => setShowForm(!showForm)}><Plus className="h-4 w-4" /> New ticket</button>} />
    {showForm && <form onSubmit={submit} className="mb-6 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm"><div className="mb-4 flex justify-between"><h2 className="font-bold">New HR ticket</h2><button type="button" onClick={() => setShowForm(false)}><X className="h-5 w-5 text-slate-400" /></button></div><input className={fieldClass} name="subject" placeholder="What do you need help with?" required minLength={3} /><textarea className={`${fieldClass} mt-3 min-h-28 resize-y`} name="description" placeholder="Share enough detail for HR to help you." required minLength={3} /><div className="mt-4 flex justify-end"><button className={primaryButton} disabled={busy}>{busy && <LoaderCircle className="h-4 w-4 animate-spin" />} Create ticket</button></div></form>}
    {tickets.length ? <div className="grid gap-4 xl:grid-cols-2">{tickets.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"><div className="flex items-start gap-4"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-600"><LifeBuoy className="h-5 w-5" /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-bold">{item.subject}</h3><StatusPill status={item.status} /></div><p className="mt-2 text-sm leading-6 text-slate-600">{item.description}</p><div className="mt-4 flex flex-wrap items-center justify-between gap-3"><p className="text-xs text-slate-400">{principal.role === "hr_admin" && `${item.employee_name} · `}{formatDate(item.created_at)}</p>{principal.role === "hr_admin" && item.status !== "closed" && <select aria-label={`Update ${item.subject}`} className="rounded-lg border border-slate-200 px-2 py-1.5 text-xs" value={item.status} disabled={busy} onChange={(e) => update(item.id, e.target.value)}><option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option><option value="closed">Closed</option></select>}</div>{item.resolution && <p className="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-700"><strong>Resolution:</strong> {item.resolution}</p>}</div></div></article>)}</div> : <EmptyState icon={LifeBuoy} title="No HR tickets" body="When you need help with payroll, benefits, documents, or another HR topic, create a private ticket here." />}
  </>;
}

function Reimbursements({ principal, items, onReload, flash }: { principal: Principal; items: Reimbursement[]; onReload: () => Promise<unknown>; flash: (value: Flash) => void }) {
  const [busy, setBusy] = useState(false);
  async function decide(id: string, decision: "approved" | "rejected") {
    setBusy(true);
    try {
      await portalApi(`/reimbursements/${id}/decision`, { method: "POST", ...jsonBody({ decision, note: "" }) });
      flash({ kind: "success", text: `Reimbursement ${decision}.` });
      await onReload();
    } catch (cause) {
      flash({ kind: "error", text: errorMessage(cause) });
    } finally {
      setBusy(false);
    }
  }
  return <>
    <PageHeader eyebrow="Expense operations" title="Reimbursements, ready for review" body="Employee claims created through the AI workspace appear here with a clear approval trail." />
    {items.length ? <div className="grid gap-4 xl:grid-cols-2">{items.map((item) => {
      const canReview = item.status === "pending" && item.employee_id !== principal.employee_id && ["manager", "hr_admin"].includes(principal.role);
      return <article key={item.id} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
        <div className="flex items-start gap-4"><span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-50 text-violet-600"><FileCheck2 className="h-5 w-5" /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center justify-between gap-2"><div><p className="text-lg font-bold">₹{Number(item.amount).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</p><p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{humanize(item.category)}</p></div><StatusPill status={item.status} /></div><p className="mt-3 text-sm font-semibold text-slate-800">{item.employee_name}</p><p className="mt-1 text-xs text-slate-500">Expense date: {formatDate(item.expense_date)}</p>{item.description && <p className="mt-3 rounded-xl bg-slate-50 px-3 py-2 text-sm leading-6 text-slate-600">{item.description}</p>}{item.receipt_reference && <p className="mt-2 text-xs text-indigo-600">Receipt: {item.receipt_reference}</p>}{item.decision_note && <p className="mt-2 text-xs text-slate-500">Decision note: {item.decision_note}</p>}{canReview && <div className="mt-4 flex gap-2"><button disabled={busy} onClick={() => decide(item.id, "rejected")} className={secondaryButton}>Reject</button><button disabled={busy} onClick={() => decide(item.id, "approved")} className={primaryButton}>Approve claim</button></div>}</div></div>
      </article>;
    })}</div> : <EmptyState icon={FileCheck2} title="No reimbursement claims" body="Claims submitted by employees through the AI workspace will appear here for review." />}
  </>;
}

function Policies({ principal, policies, onReload, flash }: { principal: Principal; policies: Policy[]; onReload: () => Promise<void>; flash: (value: Flash) => void }) {
  const [busy, setBusy] = useState(false); const input = useRef<HTMLInputElement>(null);
  async function upload(files: FileList) { setBusy(true); const data = new FormData(); Array.from(files).forEach((file) => data.append("files", file)); try { await portalApi("/policies", { method: "POST", body: data }); flash({ kind: "success", text: "Policy documents indexed and ready for grounded answers." }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } finally { setBusy(false); if (input.current) input.current.value = ""; } }
  return <><PageHeader eyebrow="Company knowledge" title="Policies everyone can trust" body="HR uploads searchable policy PDFs once. Employees get simpler answers with filename and page evidence." action={principal.role === "hr_admin" ? <><input ref={input} type="file" className="hidden" accept="application/pdf,.pdf" multiple onChange={(e) => e.target.files && upload(e.target.files)} /><button className={primaryButton} disabled={busy} onClick={() => input.current?.click()}>{busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />} Upload policies</button></> : undefined} />
    {principal.role === "hr_admin" && <button onClick={() => input.current?.click()} className="mb-6 flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-indigo-200 bg-indigo-50/40 px-6 py-10 text-center transition hover:border-indigo-400 hover:bg-indigo-50"><span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-indigo-600 shadow-sm"><Upload className="h-6 w-6" /></span><p className="mt-4 font-semibold">Choose searchable policy PDFs</p><p className="mt-1 text-sm text-slate-500">Up to five PDFs per upload. Scanned files need OCR before upload.</p></button>}
    {policies.length ? <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{policies.map((item) => <article key={item.id} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"><div className="flex items-start gap-4"><span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-rose-50 text-rose-600"><FileText className="h-6 w-6" /></span><div className="min-w-0"><h3 className="truncate font-semibold" title={item.filename}>{item.filename}</h3><p className="mt-1 text-xs text-slate-500">{item.chunk_count} searchable section(s)</p><p className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-emerald-600"><ShieldCheck className="h-3.5 w-3.5" /> Indexed & active</p></div></div></article>)}</div> : <EmptyState icon={FileText} title="No company policies yet" body={principal.role === "hr_admin" ? "Upload a searchable PDF to make policy answers available to everyone." : "HR has not uploaded any policy documents yet."} />}
  </>;
}

function Assistant() {
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; answer?: AssistantAnswer; text: string }[]>([]); const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const form = event.currentTarget; const data = new FormData(form); const question = String(data.get("question") ?? "").trim(); if (!question || busy) return; setMessages((current) => [...current, { role: "user", text: question }]); form.reset(); setBusy(true); try { const answer = await portalApi<AssistantAnswer>("/assistant", { method: "POST", ...jsonBody({ question }) }); setMessages((current) => [...current, { role: "assistant", text: answer.message, answer }]); } catch (cause) { setMessages((current) => [...current, { role: "assistant", text: errorMessage(cause) }]); } finally { setBusy(false); } }
  return <div className="mx-auto max-w-5xl"><PageHeader eyebrow="Read-only assistant" title="Ask HR, without the guesswork" body="Ask about your profile, leave, tickets, or uploaded company policies. Policy answers include page evidence; actions still use audited portal forms." />
    <section className="flex min-h-[620px] flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-xl shadow-slate-200/40"><div className="flex items-center gap-3 border-b border-slate-100 bg-gradient-to-r from-indigo-50 to-violet-50 px-5 py-4"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white"><Bot className="h-5 w-5" /></span><div><p className="font-bold">AskMyPolicy AI</p><p className="flex items-center gap-1.5 text-xs text-emerald-700"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Grounded and read-only</p></div></div><div className="flex flex-1 flex-col gap-5 overflow-y-auto bg-slate-50/50 p-5 sm:p-7">{messages.length === 0 && <div className="my-auto text-center"><span className="mx-auto flex h-16 w-16 items-center justify-center rounded-3xl bg-indigo-100 text-indigo-600"><Sparkles className="h-8 w-8" /></span><h2 className="mt-5 text-xl font-bold">What would you like to know?</h2><p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-500">Questions are answered from your own HR records or the policy PDFs uploaded by HR. If the evidence is missing, the assistant will say so.</p></div>}{messages.map((message, index) => <div key={index} className={`max-w-[88%] ${message.role === "user" ? "ml-auto" : "mr-auto"}`}><div className={`rounded-2xl px-4 py-3 text-sm leading-6 ${message.role === "user" ? "rounded-br-md bg-indigo-600 text-white" : "rounded-bl-md border border-slate-200 bg-white text-slate-700 shadow-sm"}`}>{message.text}{message.answer?.claims.map((claim, claimIndex) => <div key={claimIndex} className="mt-2"><p>{claim.text}</p>{claim.citations.length > 0 && <p className="mt-2 text-xs font-semibold text-indigo-600">{claim.citations.join(" · ")}</p>}{claim.evidence.map((evidence, evidenceIndex) => <details key={evidenceIndex} className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs"><summary className="cursor-pointer font-semibold">View supporting text</summary><p className="mt-2 leading-5 text-slate-500">{evidence.text}</p></details>)}</div>)}</div></div>)}{busy && <div className="mr-auto flex items-center gap-2 rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500"><LoaderCircle className="h-4 w-4 animate-spin text-indigo-600" /> Checking your HR workspace…</div>}</div><form onSubmit={submit} className="border-t border-slate-100 bg-white p-4"><div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-2 focus-within:border-indigo-300 focus-within:ring-4 focus-within:ring-indigo-50"><input name="question" className="min-w-0 flex-1 bg-transparent px-3 py-2 text-sm outline-none" placeholder="Ask about your HR information or company policies…" maxLength={2000} autoComplete="off" /><button aria-label="Send question" disabled={busy} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:opacity-50"><Send className="h-4 w-4" /></button></div><p className="mt-2 text-center text-[11px] text-slate-400">Read-only assistant · Policy answers require verified evidence · Not legal advice</p></form></section>
  </div>;
}

function Notifications({ items, onReload, flash }: { items: Notification[]; onReload: () => Promise<void>; flash: (value: Flash) => void }) {
  async function read(id: string) { try { await portalApi(`/notifications/${id}/read`, { method: "POST" }); await onReload(); } catch (cause) { flash({ kind: "error", text: errorMessage(cause) }); } }
  return <><PageHeader eyebrow="Updates" title="Your notifications" body="Leave decisions, HR ticket updates, and requests that need your attention." />{items.length ? <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="divide-y divide-slate-100">{items.map((item) => <button key={item.id} onClick={() => !item.is_read && read(item.id)} className={`flex w-full gap-4 px-5 py-4 text-left transition hover:bg-slate-50 ${!item.is_read ? "bg-indigo-50/30" : ""}`}><span className={`mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${!item.is_read ? "bg-indigo-100 text-indigo-600" : "bg-slate-100 text-slate-500"}`}><Bell className="h-5 w-5" /></span><div className="min-w-0 flex-1"><div className="flex items-center gap-2"><p className="font-semibold">{item.title}</p>{!item.is_read && <span className="h-2 w-2 rounded-full bg-indigo-500" />}</div><p className="mt-1 text-sm leading-6 text-slate-500">{item.message}</p><p className="mt-2 text-xs text-slate-400">{formatDate(item.created_at)}</p></div></button>)}</div></section> : <EmptyState icon={Bell} title="You’re all caught up" body="Important HR and workflow updates will appear here." />}</>;
}

function Audit({ items }: { items: AuditEvent[] }) {
  return <><PageHeader eyebrow="Security & governance" title="Audit trail" body="An append-only history of important actions inside this company workspace." />{items.length ? <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="overflow-x-auto"><table className="w-full min-w-[720px] text-left"><thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Action</th><th className="px-5 py-3">Actor</th><th className="px-5 py-3">Resource</th><th className="px-5 py-3">When</th></tr></thead><tbody className="divide-y divide-slate-100">{items.map((item) => <tr key={item.id}><td className="px-5 py-4"><span className="rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">{item.action}</span></td><td className="px-5 py-4 text-sm font-medium">{item.actor_name}</td><td className="px-5 py-4 text-sm text-slate-500">{humanize(item.entity_type)}</td><td className="px-5 py-4 text-sm text-slate-500">{formatDate(item.created_at)}</td></tr>)}</tbody></table></div></section> : <EmptyState icon={Activity} title="No audit activity" body="Important workspace changes will be recorded here." />}</>;
}
