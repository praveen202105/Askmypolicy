"use client";

import { useState, useRef, ChangeEvent } from "react";
import { Upload, FileText, Trash2, Loader2 } from "lucide-react";
import type { CorpusInfo } from "../lib/types";

const MAX_FILES = 5;

interface SidebarProps {
  corpusInfo: CorpusInfo | null;
  isIndexing: boolean;
  hasMessages: boolean;
  onFilesSelected: (files: File[]) => void;
  onClearChat: () => void;
}

export function Sidebar({
  corpusInfo,
  isIndexing,
  hasMessages,
  onFilesSelected,
  onClearChat,
}: SidebarProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []).slice(0, MAX_FILES);
    setPendingFiles(files);
  }

  function handleProcess() {
    if (pendingFiles.length === 0) return;
    onFilesSelected(pendingFiles);
  }

  return (
    <aside className="w-72 shrink-0 flex flex-col border-r border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 h-full">
      <div className="px-4 py-5 border-b border-slate-200 dark:border-slate-700">
        <h1 className="text-lg font-semibold text-slate-900 dark:text-white tracking-tight">
          📘 AskMyPolicy
        </h1>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Upload company policy PDFs and ask questions grounded in their text.
        </p>
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400 mb-2">
            Policy Documents
          </p>
          <input
            ref={inputRef}
            type="file"
            accept=".pdf"
            multiple
            className="hidden"
            onChange={handleChange}
          />
          <button
            onClick={() => inputRef.current?.click()}
            className="w-full flex items-center justify-center gap-2 rounded-lg border-2 border-dashed border-slate-300 dark:border-slate-600 px-3 py-4 text-sm text-slate-500 dark:text-slate-400 hover:border-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors cursor-pointer"
          >
            <Upload className="w-4 h-4" />
            Select PDFs (max {MAX_FILES})
          </button>

          {pendingFiles.length > 0 && (
            <ul className="mt-2 space-y-1">
              {pendingFiles.map((f) => (
                <li
                  key={f.name}
                  className="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400"
                >
                  <FileText className="w-3 h-3 shrink-0" />
                  <span className="truncate">{f.name}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <button
          onClick={handleProcess}
          disabled={pendingFiles.length === 0 || isIndexing}
          className="w-full flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {isIndexing ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" /> Indexing…
            </>
          ) : (
            "Process documents"
          )}
        </button>

        {corpusInfo && (
          <div className="rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 px-3 py-2">
            <p className="text-xs font-medium text-green-800 dark:text-green-300">
              {corpusInfo.documentCount} document
              {corpusInfo.documentCount !== 1 ? "s" : ""} indexed
            </p>
            <p className="text-xs text-green-700 dark:text-green-400">
              {corpusInfo.chunkCount} chunks
            </p>
          </div>
        )}
      </div>

      <div className="px-4 py-3 border-t border-slate-200 dark:border-slate-700">
        <button
          onClick={onClearChat}
          disabled={!hasMessages}
          className="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-300 dark:border-slate-600 px-3 py-2 text-sm text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          <Trash2 className="w-4 h-4" />
          Clear chat
        </button>
      </div>
    </aside>
  );
}
