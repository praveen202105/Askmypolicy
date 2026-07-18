import { cn } from "../lib/utils";
import type { AnswerStatus } from "../lib/types";

const STATUS_CONFIG: Record<AnswerStatus, { label: string; classes: string }> = {
  answered: {
    label: "Answered",
    classes: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300",
  },
  conflicting_evidence: {
    label: "Conflicting",
    classes: "bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300",
  },
  insufficient_evidence: {
    label: "Insufficient evidence",
    classes: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300",
  },
  clarification_needed: {
    label: "Needs clarification",
    classes: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300",
  },
  out_of_scope: {
    label: "Out of scope",
    classes: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300",
  },
  legal_advice_refused: {
    label: "Legal — consult HR",
    classes: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300",
  },
};

interface StatusBadgeProps {
  status: AnswerStatus;
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const config = STATUS_CONFIG[status];
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        config.classes
      )}
    >
      {config.label}
    </span>
  );
}
