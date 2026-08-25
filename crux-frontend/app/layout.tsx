import type { Metadata, Viewport } from "next";

import { Providers } from "./providers";
import "./globals.css";

const APP_URL = process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(APP_URL),
  title: {
    default: "CRUX — Turning Problems into Teams",
    template: "%s · CRUX",
  },
  description:
    "CRUX is a problem-first collaboration platform. Find people who share your mission, form a team around a real-world problem, and build the solution together.",
  keywords: [
    "collaboration", "problem solving", "hackathon teams", "research collaborators",
    "startup co-founder", "social impact", "student projects",
  ],
  openGraph: {
    title: "CRUX — Turning Problems into Teams",
    description:
      "Find collaborators around the problems you want to solve, not the content you want to post.",
    url: APP_URL,
    siteName: "CRUX",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "CRUX — Turning Problems into Teams",
    description: "A problem-first collaboration platform for people who want to build.",
  },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  themeColor: "#0B6E88",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
