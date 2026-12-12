import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "@digdir/designsystemet-theme";
import "@digdir/designsystemet-css";
import "./globals.css";
import { ThemeProvider } from "../components/ThemeProvider";
import AppChrome from "../components/AppChrome";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "TechLingo Admin",
  description: "TechLingo Agent Framework Interface",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${geistSans.variable} ${geistMono.variable}`}>
        <ThemeProvider>
          <AppChrome>{children}</AppChrome>
        </ThemeProvider>
      </body>
    </html>
  );
}
