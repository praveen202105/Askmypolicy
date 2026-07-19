"use client";

import { useCallback, useEffect, useState } from "react";
import {
  indexDocuments,
  getDocumentStatus,
  toCorpusInfo,
} from "../lib/api";
import type { CorpusInfo, ApiError } from "../lib/types";

interface UseDocumentsResult {
  corpusInfo: CorpusInfo | null;
  isIndexing: boolean;
  error: ApiError | null;
  indexFiles: (files: File[]) => Promise<string[]>;
  refreshStatus: () => Promise<void>;
}

export function useDocuments(): UseDocumentsResult {
  const [corpusInfo, setCorpusInfo] = useState<CorpusInfo | null>(null);
  const [isIndexing, setIsIndexing] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function indexFiles(files: File[]): Promise<string[]> {
    setIsIndexing(true);
    setError(null);
    try {
      const result = await indexDocuments(files);
      setCorpusInfo({
        signature: result.signature,
        documentCount: result.document_count,
        chunkCount: result.chunk_count,
        suggestedQuestions: result.suggested_questions,
      });
      return result.notices;
    } catch (err) {
      const apiError = err as ApiError;
      setError(apiError);
      return [
        apiError.message ||
          "The documents could not be processed. Please check the files and try again.",
      ];
    } finally {
      setIsIndexing(false);
    }
  }

  const refreshStatus = useCallback(async (): Promise<void> => {
    try {
      const status = await getDocumentStatus();
      setCorpusInfo(toCorpusInfo(status));
    } catch {
      // silently ignore — no corpus
    }
  }, []);

  useEffect(() => {
    void refreshStatus();
  }, [refreshStatus]);

  return { corpusInfo, isIndexing, error, indexFiles, refreshStatus };
}
