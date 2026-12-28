import type { Metadata } from "next";
import { IBM_Plex_Mono, Newsreader, Source_Sans_3 } from "next/font/google";
import Script from "next/script";
import type { ReactNode } from "react";

import { AppShell } from "@/components/AppShell";
import { BackendHealth } from "@/components/BackendHealth";
import { THEME_INIT_SCRIPT } from "@/lib/theme";

import "./globals.css";
import "./shell.css";

const newsreader = Newsreader({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-newsreader",
});

const sourceSans = Source_Sans_3({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-source-sans",
});

const ibmPlexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  display: "swap",
  weight: ["400", "500"],
  variable: "--font-ibm-plex-mono",
});

/** Document metadata for the placeholder console. */
export const metadata: Metadata = {
  title: "Wiki RAG",
  description: "Wiki RAG operations console. Console features arrive in a later sprint.",
};

type RootLayoutProps = {
  children: ReactNode;
};

/**
 * Root layout for the App Router frontend.
 *
 * @param props - Layout props.
 * @param props.children - Nested route content.
 * @returns HTML document shell.
 */
export default function RootLayout({ children }: RootLayoutProps): React.JSX.Element {
  return (
    <html
      lang="en"
      className={`${newsreader.variable} ${sourceSans.variable} ${ibmPlexMono.variable}`}
      data-theme="ithaca"
      suppressHydrationWarning
    >
      <body>
        <Script id="theme-init" strategy="beforeInteractive">
          {THEME_INIT_SCRIPT}
        </Script>
        <AppShell status={<BackendHealth />}>{children}</AppShell>
      </body>
    </html>
  );
}
