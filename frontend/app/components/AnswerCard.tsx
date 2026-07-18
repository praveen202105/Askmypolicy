"use client";

import { useState } from "react";
import * as Collapsible from "@radix-ui/react-collapsible";
import { ChevronDown, ChevronRight } from "lucide-react";
import { StatusBadge } from "./StatusBadge";
import type { AnswerStatus, RenderedClaim } from "../lib/types";

interface AnswerCardProps {
  status: AnswerStatus;
  message?: string;
  claims?: RenderedClaim[];
}

function EvidenceBlock({ claim }: { claim: RenderedClaim }) {
  const [open, setOpen] = useState(false);
  return (
    <Collapsible.Root open={open} onOpenChange={setOpen}>
      <Collapsible.Trigger className="flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 mt-1 cursor-pointer">
        {open ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
        {open ? "Hide" : "Show"} evidence ({claim.evidence.length})
      </Collapsible.Trigger>
      <Collapsible.Content>
        <div className="mt-2 flex flex-col gap-2">
          {claim.evidence.map((e, i) => (
            <div
              key={i}
              className="rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 p-2"
            >
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
                {e.label}
              </p>
              <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed line-clamp-6">
                {e.text}
              </p>
            </div>
          ))}
        </div>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}

export function AnswerCard({ status, message, claims = [] }: AnswerCardProps) {
  return (
    <div className="space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1">
          {message && (
            <p className="text-sm text-slate-600 dark:text-slate-400 italic">{message}</p>
          )}
        </div>
        <StatusBadge status={status} />
      </div>

      {claims.map((claim, i) => (
        <div
          key={i}
          className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 shadow-sm"
        >
          <p className="text-sm text-slate-800 dark:text-slate-100 leading-relaxed">
            {claim.text}
          </p>
          {claim.citations.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {claim.citations.map((c, j) => (
                <span
                  key={j}
                  className="inline-flex items-center rounded bg-indigo-50 dark:bg-indigo-900/30 px-2 py-0.5 text-xs font-medium text-indigo-700 dark:text-indigo-300"
                >
                  {c}
                </span>
              ))}
            </div>
          )}
          {claim.evidence.length > 0 && <EvidenceBlock claim={claim} />}
        </div>
      ))}
    </div>
  );
}
