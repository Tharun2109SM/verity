"use client";
import Link from "next/link";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main className="atelier st-wrap st-page st-stack">
      <p>VERITY · Document security lab</p>
      <h1>Couldn’t open this view</h1>
      <p role="alert">Check your connection and try again.</p>
      <div className="st-row">
        <button className="st-btn" onClick={reset}>
          Try again
        </button>
        <Link href="/">Back to Ask</Link>
      </div>
    </main>
  );
}
