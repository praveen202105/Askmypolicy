"use client";

import { useState } from "react";
import { v4 as uuidv4 } from "uuid";
import { sendChat, clearChat } from "../lib/api";
import type { ChatMessage, ApiError } from "../lib/types";

interface UseChatResult {
  messages: ChatMessage[];
  isAsking: boolean;
  error: ApiError | null;
  sendQuestion: (question: string) => Promise<void>;
  clearMessages: () => Promise<string>;
}

export function useChat(): UseChatResult {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isAsking, setIsAsking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function sendQuestion(question: string): Promise<void> {
    const userMsg: ChatMessage = {
      id: uuidv4(),
      role: "user",
      content: question,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsAsking(true);
    setError(null);

    try {
      const res = await sendChat(question);
      const assistantMsg: ChatMessage = {
        id: uuidv4(),
        role: "assistant",
        content: res.message,
        status: res.status,
        message: res.message,
        claims: res.claims,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setError(err as ApiError);
      const errMsg: ChatMessage = {
        id: uuidv4(),
        role: "assistant",
        content: (err as ApiError).message ?? "An error occurred.",
        status: "insufficient_evidence",
        message: (err as ApiError).message ?? "An error occurred.",
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setIsAsking(false);
    }
  }

  async function clearMessages(): Promise<string> {
    const res = await clearChat();
    setMessages([]);
    setError(null);
    return res.notice;
  }

  return { messages, isAsking, error, sendQuestion, clearMessages };
}
