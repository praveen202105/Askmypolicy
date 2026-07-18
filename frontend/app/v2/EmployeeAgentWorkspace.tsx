"use client";

import {
  Bot,
  CalendarDays,
  Check,
  ChevronRight,
  Clock3,
  FileCheck2,
  FileText,
  LifeBuoy,
  LoaderCircle,
  LogOut,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
  TicketCheck,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { jsonBody, portalApi } from "./api";
import type {
  AssistantAnswer,
  AssistantControl,
  AssistantHistoryMessage,
  Dashboard,
  Principal,
} from "./types";

type ChatMessage = AssistantHistoryMessage & { pending?: boolean };

const quickActions = [
  { label: "Apply leave", prompt: "I want to apply for leave", icon: CalendarDays, tone: "bg-emerald-50 text-emerald-700" },
  { label: "Claim expense", prompt: "I want to submit a reimbursement", icon: FileCheck2, tone: "bg-violet-50 text-violet-700" },
  { label: "Raise HR ticket", prompt: "I want to raise an HR ticket", icon: LifeBuoy, tone: "bg-sky-50 text-sky-700" },
  { label: "My leave balance", prompt: "What is my leave balance?", icon: Clock3, tone: "bg-amber-50 text-amber-700" },
  { label: "Request status", prompt: "Show my leave request status", icon: TicketCheck, tone: "bg-indigo-50 text-indigo-700" },
  { label: "Ask policy", prompt: "What does company policy say about ", icon: FileText, tone: "bg-rose-50 text-rose-700" },
];

function displayValue(key: string, value: string | number) {
  if (key.includes("date") && typeof value === "string") {
    const parsed = new Date(`${value}T00:00:00`);
    if (!Number.isNaN(parsed.getTime())) {
      return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(parsed);
    }
  }
  return String(value).replaceAll("_", " ");
}

function statusLabel(value: string) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function AgentControls({ answer, disabled, onTurn }: {
  answer: AssistantAnswer;
  disabled: boolean;
  onTurn: (payload: Record<string, unknown>, visibleText: string) => Promise<void>;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const controls = answer.controls ?? [];
  const confirmation = controls.find((item) => item.kind === "confirmation");
  const fields = controls.filter((item) => item.kind !== "confirmation");

  if (confirmation) {
    return (
      <div className="mt-4 flex flex-wrap gap-2" data-testid="agent-confirmation">
        <button
          type="button"
          disabled={disabled}
          onClick={() => onTurn({ question: "Confirm", action: "confirm", values: {} }, "Confirm")}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
        >
          <Check className="h-4 w-4" /> Confirm
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() => onTurn({ question: "Edit details", action: "edit", values: {} }, "Edit details")}
          className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
        >
          Edit
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() => onTurn({ question: "Cancel draft", action: "cancel", values: {} }, "Cancel draft")}
          className="rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-500 transition hover:bg-slate-100 disabled:opacity-50"
        >
          Cancel
        </button>
      </div>
    );
  }

  if (!fields.length) return null;
  const complete = fields.every((field) => !field.required || Boolean(values[field.name]));
  return (
    <form
      className="mt-4 rounded-2xl border border-indigo-100 bg-indigo-50/50 p-3.5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!complete) return;
        const visible = fields.map((field) => {
          const option = field.options?.find((item) => item.value === values[field.name]);
          return option?.label ?? values[field.name];
        }).join(" · ");
        void onTurn({ question: visible, action: "provide_fields", values }, visible);
      }}
    >
      {fields.map((field) => (
        <ControlField key={field.name} control={field} value={values[field.name] ?? ""} onChange={(value) => setValues((current) => ({ ...current, [field.name]: value }))} />
      ))}
      <button
        type="submit"
        disabled={disabled || !complete}
        className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
      >
        Continue <ChevronRight className="h-4 w-4" />
      </button>
    </form>
  );
}

function ControlField({ control, value, onChange }: { control: AssistantControl; value: string; onChange: (value: string) => void }) {
  const common = "mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 outline-none transition focus:border-indigo-400 focus:ring-4 focus:ring-indigo-100";
  return (
    <label className="block text-xs font-semibold text-slate-700">
      {control.label}
      {control.kind === "select" ? (
        <select aria-label={control.label} className={common} value={value} onChange={(event) => onChange(event.target.value)} required={control.required}>
          <option value="">Choose an option</option>
          {control.options.map((option) => <option key={option.value} value={option.value}>{option.label} — {option.description}</option>)}
        </select>
      ) : (
        <input
          aria-label={control.label}
          className={common}
          name={control.name}
          type={control.kind === "number" ? "number" : control.kind === "date" ? "date" : "text"}
          min={control.kind === "number" ? "0.01" : undefined}
          step={control.kind === "number" ? "0.01" : undefined}
          placeholder={control.placeholder}
          required={control.required}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </label>
  );
}

function AssistantBubble({ message, active, busy, onTurn }: {
  message: ChatMessage;
  active: boolean;
  busy: boolean;
  onTurn: (payload: Record<string, unknown>, visibleText: string) => Promise<void>;
}) {
  const answer = message.response;
  if (message.role === "user") {
    return <div className="ml-auto max-w-[86%] rounded-2xl rounded-br-md bg-indigo-600 px-4 py-3 text-sm leading-6 text-white shadow-sm">{message.text}</div>;
  }
  return (
    <div className="mr-auto flex w-full max-w-2xl gap-3">
      <span className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-950 text-indigo-300"><Bot className="h-4 w-4" /></span>
      <div className="min-w-0 flex-1 rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3.5 text-sm leading-6 text-slate-700 shadow-sm">
        {message.text}
        {answer?.draft && Object.keys(answer.draft).length > 0 && (
          <div className="mt-3 grid gap-2 rounded-xl bg-slate-50 p-3 sm:grid-cols-2" data-testid="agent-draft">
            {Object.entries(answer.draft).map(([key, value]) => (
              <div key={key}><p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{statusLabel(key)}</p><p className="mt-0.5 text-xs font-semibold text-slate-700">{displayValue(key, value)}</p></div>
            ))}
          </div>
        )}
        {answer?.action_result && (
          <div className="mt-3 flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-emerald-800" data-testid="agent-action-result">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-600 text-white"><Check className="h-4 w-4" /></span>
            <div><p className="text-xs font-bold">{answer.action_result.label}</p><p className="text-[11px]">{statusLabel(answer.action_result.status)} · ID {answer.action_result.id.slice(0, 8)}</p></div>
          </div>
        )}
        {answer?.claims?.map((claim, index) => (
          <div key={`${claim.text}-${index}`} className="mt-3 rounded-xl bg-slate-50 p-3">
            <p>{claim.text}</p>
            {claim.citations.length > 0 && <p className="mt-2 text-xs font-bold text-indigo-600">{claim.citations.join(" · ")}</p>}
            {claim.evidence.map((evidence) => <details key={evidence.label} className="mt-2 text-xs"><summary className="cursor-pointer font-semibold">View supporting text</summary><p className="mt-1 text-slate-500">{evidence.text}</p></details>)}
          </div>
        ))}
        {active && answer && <AgentControls answer={answer} disabled={busy} onTurn={onTurn} />}
      </div>
    </div>
  );
}

export function EmployeeAgentWorkspace({ principal, onLogout }: { principal: Principal; onLogout: () => Promise<void> }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [input, setInput] = useState("");
  const [booting, setBooting] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);

  const refreshDashboard = useCallback(async () => {
    setDashboard(await portalApi<Dashboard>("/dashboard"));
  }, []);

  useEffect(() => {
    Promise.all([portalApi<AssistantHistoryMessage[]>("/assistant/history"), portalApi<Dashboard>("/dashboard")])
      .then(([history, summary]) => { setMessages(history); setDashboard(summary); })
      .catch((cause) => setError(cause instanceof Error ? cause.message : "Could not open your AI workspace."))
      .finally(() => setBooting(false));
  }, []);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  const onTurn = useCallback(async (payload: Record<string, unknown>, visibleText: string) => {
    if (busy) return;
    setBusy(true);
    setError("");
    const optimistic: ChatMessage = { id: `local-${Date.now()}`, role: "user", text: visibleText, response: null, created_at: new Date().toISOString(), pending: true };
    setMessages((current) => [...current, optimistic]);
    try {
      const answer = await portalApi<AssistantAnswer>("/assistant", { method: "POST", ...jsonBody(payload) });
      setMessages((current) => [...current.map((item) => item.id === optimistic.id ? { ...item, pending: false } : item), { id: `assistant-${Date.now()}`, role: "assistant", text: answer.message, response: answer, created_at: new Date().toISOString() }]);
      if (answer.status === "action_completed") await refreshDashboard();
    } catch (cause) {
      const text = cause instanceof Error ? cause.message : "I could not complete that request. Please try again.";
      setMessages((current) => [...current, { id: `error-${Date.now()}`, role: "assistant", text, response: null, created_at: new Date().toISOString() }]);
    } finally {
      setBusy(false);
    }
  }, [busy, refreshDashboard]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    setInput("");
    await onTurn({ question, values: {} }, question);
  }

  function runQuickAction(label: string, prompt: string) {
    if (label === "Ask policy") {
      setInput(prompt);
      window.setTimeout(() => composerRef.current?.focus(), 0);
      return;
    }
    void onTurn({ question: prompt, values: {} }, prompt);
  }

  async function reset() {
    if (busy) return;
    setBusy(true);
    try {
      await portalApi("/assistant/reset", { method: "POST" });
      setMessages([]);
    } finally {
      setBusy(false);
    }
  }

  const firstName = principal.full_name.split(" ")[0];
  const stats = [
    { label: "Leave remaining", value: `${dashboard?.leave_remaining ?? 0} days`, icon: CalendarDays, color: "text-emerald-600 bg-emerald-50" },
    { label: "Pending leave", value: dashboard?.pending_leave_count ?? 0, icon: Clock3, color: "text-amber-600 bg-amber-50" },
    { label: "Open tickets", value: dashboard?.open_ticket_count ?? 0, icon: LifeBuoy, color: "text-sky-600 bg-sky-50" },
    { label: "Expense claims", value: dashboard?.pending_reimbursement_count ?? 0, icon: FileCheck2, color: "text-violet-600 bg-violet-50" },
  ];

  if (booting) return <main className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300"><LoaderCircle className="mr-3 h-5 w-5 animate-spin text-indigo-400" /> Opening your AI workspace…</main>;

  return (
    <main className="min-h-screen bg-[#eef2f8] text-slate-900">
      <div className="grid min-h-screen lg:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="hidden flex-col border-r border-white/10 bg-slate-950 px-4 py-5 text-white lg:flex">
          <div className="flex items-center gap-3 px-2">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-500 shadow-lg shadow-indigo-500/25"><Sparkles className="h-5 w-5" /></span>
            <div><p className="font-bold">AskMyPolicy AI</p><p className="text-xs text-slate-400">Employee workspace</p></div>
          </div>
          <div className="mt-7 rounded-2xl border border-white/10 bg-white/[0.05] p-4">
            <div className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-400/20 font-bold text-indigo-200">{principal.full_name.split(" ").map((item) => item[0]).slice(0, 2).join("")}</span><div className="min-w-0"><p className="truncate text-sm font-semibold">{principal.full_name}</p><p className="truncate text-xs text-slate-400">{principal.employee_code} · {principal.job_title || "Employee"}</p></div></div>
          </div>
          <p className="mb-2 mt-7 px-2 text-[10px] font-bold uppercase tracking-[0.22em] text-slate-500">Ask me to</p>
          <div className="space-y-1">
            {quickActions.slice(0, 5).map(({ label, prompt, icon: Icon }) => <button key={label} disabled={busy} onClick={() => runQuickAction(label, prompt)} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm text-slate-300 transition hover:bg-white/[0.07] hover:text-white disabled:opacity-50"><Icon className="h-4 w-4" /> {label}</button>)}
          </div>
          <div className="mt-auto space-y-1 border-t border-white/10 pt-4">
            <button onClick={reset} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-slate-400 hover:bg-white/[0.06] hover:text-white"><RotateCcw className="h-4 w-4" /> Clear conversation</button>
            <button onClick={() => void onLogout()} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-slate-400 hover:bg-white/[0.06] hover:text-white"><LogOut className="h-4 w-4" /> Sign out</button>
          </div>
        </aside>

        <section className="flex min-h-screen min-w-0 flex-col">
          <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 px-4 py-3 backdrop-blur-xl sm:px-6">
            <div className="mx-auto flex max-w-6xl items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-950 text-indigo-300 lg:hidden"><Bot className="h-5 w-5" /></span>
              <div className="min-w-0"><p className="truncate text-sm font-bold">Good to see you, {firstName}</p><p className="flex items-center gap-1.5 text-xs text-emerald-700"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> AI actions are validated and audited</p></div>
              <div className="ml-auto flex items-center gap-2"><button aria-label="Clear conversation" onClick={reset} className="rounded-xl border border-slate-200 p-2.5 text-slate-500 hover:bg-slate-50"><RotateCcw className="h-4 w-4" /></button><button aria-label="Sign out" onClick={() => void onLogout()} className="rounded-xl border border-slate-200 p-2.5 text-slate-500 hover:bg-slate-50 lg:hidden"><LogOut className="h-4 w-4" /></button></div>
            </div>
          </header>

          <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-3 py-4 sm:px-6 sm:py-6">
            <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-3">
              {stats.map(({ label, value, icon: Icon, color }) => <div key={label} className="rounded-2xl border border-slate-200/80 bg-white p-3 shadow-sm sm:p-4"><div className="flex items-center gap-3"><span className={`flex h-9 w-9 items-center justify-center rounded-xl ${color}`}><Icon className="h-4 w-4" /></span><div><p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{label}</p><p className="mt-0.5 text-sm font-bold text-slate-900 sm:text-base">{value}</p></div></div></div>)}
            </div>

            <section className="flex min-h-[650px] flex-1 flex-col overflow-hidden rounded-[26px] border border-slate-200/80 bg-white shadow-xl shadow-slate-300/30">
              <div className="flex items-center gap-3 border-b border-slate-100 bg-gradient-to-r from-slate-950 to-indigo-950 px-4 py-4 text-white sm:px-6"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 text-indigo-200"><Bot className="h-5 w-5" /></span><div><p className="font-bold">Your HR copilot</p><p className="text-xs text-slate-300">Ask, review, confirm — everything happens here</p></div><span className="ml-auto hidden items-center gap-1.5 rounded-full bg-emerald-400/10 px-3 py-1 text-[11px] font-semibold text-emerald-300 sm:flex"><ShieldCheck className="h-3.5 w-3.5" /> Company private</span></div>
              <div className="flex flex-1 flex-col gap-4 overflow-y-auto bg-slate-50/60 p-4 sm:p-6" aria-live="polite">
                {messages.length === 0 && (
                  <div className="my-auto py-8 text-center">
                    <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-3xl bg-indigo-100 text-indigo-600"><Sparkles className="h-8 w-8" /></span>
                    <h1 className="mt-5 text-2xl font-bold tracking-tight">What can I take care of?</h1>
                    <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-slate-500">Apply for leave, submit an expense, raise an HR request, check status, or ask a policy question. I’ll collect only what’s missing and always show a preview before making changes.</p>
                    <div className="mx-auto mt-6 grid max-w-2xl gap-2 sm:grid-cols-3">{quickActions.map(({ label, prompt, icon: Icon, tone }) => <button key={label} disabled={busy} onClick={() => runQuickAction(label, prompt)} className="group flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-3 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"><span className={`flex h-9 w-9 items-center justify-center rounded-xl ${tone}`}><Icon className="h-4 w-4" /></span><span className="text-xs font-semibold text-slate-700">{label}</span></button>)}</div>
                  </div>
                )}
                {messages.map((message, index) => <AssistantBubble key={message.id} message={message} active={index === messages.length - 1 && message.role === "assistant"} busy={busy} onTurn={onTurn} />)}
                {busy && <div className="mr-auto flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm"><LoaderCircle className="h-4 w-4 animate-spin text-indigo-600" /> Working through the secure workflow…</div>}
                {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700"><X className="mt-0.5 h-4 w-4" /> {error}</div>}
                <div ref={endRef} />
              </div>
              <form onSubmit={submit} className="border-t border-slate-100 bg-white p-3 sm:p-4">
                <div className="flex items-end gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-2 transition focus-within:border-indigo-300 focus-within:bg-white focus-within:ring-4 focus-within:ring-indigo-50"><textarea ref={composerRef} aria-label="Message AskMyPolicy AI" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} className="max-h-32 min-h-10 min-w-0 flex-1 resize-none bg-transparent px-3 py-2 text-sm outline-none" placeholder="Tell me what you need…" maxLength={2000} rows={1} /><button aria-label="Send message" disabled={busy || !input.trim()} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:opacity-40"><Send className="h-4 w-4" /></button></div>
                <p className="mt-2 flex items-center justify-center gap-1.5 text-[10px] text-slate-400"><ShieldCheck className="h-3 w-3" /> Sensitive actions require your confirmation and are written to the audit trail.</p>
              </form>
            </section>
          </div>
        </section>
      </div>
    </main>
  );
}
