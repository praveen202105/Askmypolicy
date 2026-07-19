"use client";

import { useState, useRef, KeyboardEvent } from "react";
import { SendHorizonal } from "lucide-react";

interface ChatInputProps {
  disabled: boolean;
  isAsking: boolean;
  onSend: (question: string) => void;
}

export function ChatInput({ disabled, isAsking, onSend }: ChatInputProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  function submit() {
    const q = value.trim();
    if (!q || disabled || isAsking) return;
    onSend(q);
    setValue("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  }

  function handleInput() {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }

  return (
    <div className="border-t border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-3">
      <div className="flex items-end gap-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-slate-50 dark:bg-slate-800 px-3 py-2 focus-within:border-indigo-500 dark:focus-within:border-indigo-400 transition-colors">
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onInput={handleInput}
          onKeyDown={handleKeyDown}
          disabled={disabled || isAsking}
          placeholder={
            disabled
              ? "Upload and process documents to start chatting…"
              : "Ask a policy question… (Enter to send, Shift+Enter for newline)"
          }
          className="flex-1 resize-none bg-transparent text-sm text-slate-800 dark:text-slate-100 placeholder:text-slate-400 dark:placeholder:text-slate-500 focus:outline-none disabled:opacity-50 max-h-40"
        />
        <button
          onClick={submit}
          disabled={disabled || isAsking || !value.trim()}
          className="shrink-0 rounded-lg bg-indigo-600 p-1.5 text-white shadow-sm hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          aria-label="Send"
        >
          <SendHorizonal className="w-4 h-4" />
        </button>
      </div>
      <p className="mt-1 text-center text-[11px] text-slate-400 dark:text-slate-500">
        Answers are grounded in uploaded documents only. Not legal advice.
      </p>
    </div>
  );
}
