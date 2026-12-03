import "./style.css";
import "./interactions.css";
import "./dialogs.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "HAVEN · Your private drive", description: "A private home for your files" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><head><script dangerouslySetInnerHTML={{ __html: `try { const saved = localStorage.getItem("haven-theme"); document.documentElement.dataset.theme = saved === "light" || saved === "dark" ? saved : window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; } catch { document.documentElement.dataset.theme = "light"; }` }} /></head><body>{children}</body></html>;
}
