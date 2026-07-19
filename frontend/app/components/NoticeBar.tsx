"use client";

import { useEffect, useState } from "react";

interface NoticeBarProps {
  notices: string[];
  onDismiss: () => void;
}

export function NoticeBar({ notices, onDismiss }: NoticeBarProps) {
  const [visible, setVisible] = useState(notices.length > 0);

  useEffect(() => {
    if (notices.length === 0) return;
    setVisible(true);
    const id = setTimeout(() => {
      setVisible(false);
      onDismiss();
    }, 5_000);
    return () => clearTimeout(id);
  }, [notices, onDismiss]);

  if (!visible || notices.length === 0) return null;

  return (
    <div className="flex flex-col gap-1 px-4 pt-2">
      {notices.map((notice, i) => (
        <div
          key={i}
          className="rounded-md bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 px-3 py-2 text-sm text-blue-800 dark:text-blue-300"
        >
          {notice}
        </div>
      ))}
    </div>
  );
}
