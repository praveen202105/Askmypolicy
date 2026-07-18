"use client";

import { useState, useCallback } from "react";
import { Sidebar } from "./Sidebar";
import { ChatHistory } from "./ChatHistory";
import { ChatInput } from "./ChatInput";
import { NoticeBar } from "./NoticeBar";
import { useDocuments } from "../hooks/useDocuments";
import { useChat } from "../hooks/useChat";

export function ChatShell() {
  const [notices, setNotices] = useState<string[]>([]);

  const { corpusInfo, isIndexing, indexFiles } = useDocuments();
  const { messages, isAsking, sendQuestion, clearMessages } = useChat();

  const addNotices = useCallback((next: string[]) => {
    setNotices((prev) => [...prev, ...next].filter(Boolean));
  }, []);

  const dismissNotices = useCallback(() => setNotices([]), []);

  async function handleFilesSelected(files: File[]) {
    const newNotices = await indexFiles(files);
    addNotices(newNotices);
  }

  async function handleClearChat() {
    const notice = await clearMessages();
    if (notice) addNotices([notice]);
  }

  const hasCorpus = corpusInfo !== null;

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar
        corpusInfo={corpusInfo}
        isIndexing={isIndexing}
        hasMessages={messages.length > 0}
        onFilesSelected={handleFilesSelected}
        onClearChat={handleClearChat}
      />

      <div className="flex flex-1 flex-col min-w-0">
        <NoticeBar notices={notices} onDismiss={dismissNotices} />
        <ChatHistory
          messages={messages}
          isAsking={isAsking}
          hasCorpus={hasCorpus}
          suggestedQuestions={corpusInfo?.suggestedQuestions ?? []}
          onSampleSelect={sendQuestion}
        />
        <ChatInput
          disabled={!hasCorpus}
          isAsking={isAsking}
          onSend={sendQuestion}
        />
      </div>
    </div>
  );
}
