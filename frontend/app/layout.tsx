import "@fontsource-variable/manrope/index.css";
import "./style.css";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/source-serif-4/index.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./design.css";
export const metadata = {
  title: "VERITY · Evidence lab",
  description: "Inspect the evidence behind historical prospectus answers.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
