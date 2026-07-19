import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "AskMyPolicy HR | Secure HR workspace",
  description: "A private, AI-assisted HR workspace for your company.",
};

export default function PortalLayout({ children }: { children: React.ReactNode }) {
  return children;
}

