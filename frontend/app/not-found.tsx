import Link from "next/link";
export default function NotFound() {
  return (
    <main className="atelier st-wrap st-page st-stack">
      <p>VERITY · 404</p>
      <h1>Page unavailable</h1>
      <p>Check the address or start a new comparison.</p>
      <Link className="st-btn" href="/">
        Ask a question
      </Link>
    </main>
  );
}
