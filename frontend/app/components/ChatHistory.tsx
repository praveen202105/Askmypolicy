"use client";

import { useEffect, useRef } from "react";
import { MessageBubble } from "./MessageBubble";
import { SampleQuestions } from "./SampleQuestions";
import type { ChatMessage } from "../lib/types";

interface ChatHistoryProps {
  messages: ChatMessage[];
  isAsking: boolean;
  hasCorpus: boolean;
  suggestedQuestions: string[];
  onSampleSelect: (question: string) => void;
}

export function ChatHistory({
  messages,
  isAsking,
  hasCorpus,
  suggestedQuestions,
  onSampleSelect,
}: ChatHistoryProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isAsking]);

  if (messages.length === 0 && !isAsking) {
    if (!hasCorpus) {
      return (
        <div className="flex flex-1 items-center justify-center text-sm text-slate-400 dark:text-slate-500 p-8 text-center">
          Upload policy PDFs on the left, then ask a question below.
        </div>
      );
    }
    if (suggestedQuestions.length === 0) {
      return (
        <div className="flex flex-1 items-center justify-center text-sm text-slate-400 dark:text-slate-500 p-8 text-center">
          Your documents are ready. Ask a policy question below.
        </div>
      );
    }
    return (
      <div className="flex flex-1 items-center justify-center overflow-y-auto">
        <SampleQuestions
          questions={suggestedQuestions}
          onSelect={onSampleSelect}
          disabled={isAsking}
        />
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
      {messages.map((msg) => (
        <MessageBubble key={msg.id} message={msg} />
      ))}
      {isAsking && (
        <div className="flex justify-start">
          <div className="flex gap-1 px-4 py-3 rounded-2xl bg-slate-100 dark:bg-slate-800">
            <span className="w-2 h-2 rounded-full bg-slate-400 animate-bounce [animation-delay:0ms]" />
            <span className="w-2 h-2 rounded-full bg-slate-400 animate-bounce [animation-delay:150ms]" />
            <span className="w-2 h-2 rounded-full bg-slate-400 animate-bounce [animation-delay:300ms]" />
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}
