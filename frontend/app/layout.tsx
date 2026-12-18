import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import "./style.css";
import "./design.css";
import "./v3.css";
import "lenis/dist/lenis.css";
import "./studio/paper.css";
import "./studio/research.css";
import "./studio/records.css";
import "./studio/theme.css";
import { ScrollController } from "./studio/scroll";
export const metadata = {
  title: "VERITY · Document security lab",
  description:
    "Compare source documents, inspect contradictions and replay evidence.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html
      suppressHydrationWarning
      lang="en"
      className={GeistSans.variable + " " + GeistMono.variable}
    >
      <head>
        {/* Apply the saved preference before paint, including on direct links. */}
        <script
          dangerouslySetInnerHTML={{
            __html: `try { if (localStorage.getItem("verity-theme") === "dark") document.documentElement.dataset.theme = "dark" } catch {}`,
          }}
        />
      </head>
      <body>
        <ScrollController />
        {children}
      </body>
    </html>
  );
}
