import "./style.css";
import "./interactions.css";
import "./dialogs.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "HAVEN · Your private drive", description: "A private home for your files" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
