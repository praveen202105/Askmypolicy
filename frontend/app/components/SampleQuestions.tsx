"use client";

interface SampleQuestionsProps {
  questions: string[];
  onSelect: (question: string) => void;
  disabled: boolean;
}

export function SampleQuestions({ questions, onSelect, disabled }: SampleQuestionsProps) {
  return (
    <div className="flex flex-col items-center gap-4 p-8 max-w-2xl mx-auto">
      <p className="text-sm font-medium text-slate-500 dark:text-slate-400">
        Try asking one of these questions:
      </p>
      <div className="flex flex-col gap-2 w-full">
        {questions.map((q) => (
          <button
            key={q}
            onClick={() => onSelect(q)}
            disabled={disabled}
            className="w-full text-left px-4 py-3 rounded-xl border border-indigo-200 dark:border-indigo-800 bg-white dark:bg-slate-900 text-sm text-slate-700 dark:text-slate-300 hover:bg-indigo-50 dark:hover:bg-indigo-950 hover:border-indigo-400 dark:hover:border-indigo-600 hover:text-indigo-700 dark:hover:text-indigo-300 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}
