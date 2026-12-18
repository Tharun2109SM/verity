"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Layers,
  ChevronDown,
  Menu,
  Moon,
  Sun,
  X,
} from "lucide-react";

function ThemeToggle() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    setDark(document.documentElement.dataset.theme === "dark");
  }, []);

  function toggleTheme() {
    const root = document.documentElement;
    const next = root.dataset.theme !== "dark";
    root.dataset.theme = next ? "dark" : "light";
    setDark(next);
    try {
      localStorage.setItem("verity-theme", root.dataset.theme);
    } catch {
      // The current page still works when storage is disabled.
    }
  }

  return (
    <button
      type="button"
      className="theme-key"
      aria-label="Dark mode"
      aria-pressed={dark}
      title={dark ? "Use light mode" : "Use dark mode"}
      onClick={toggleTheme}
    >
      <Moon size={21} aria-hidden />
      <Sun size={22} aria-hidden />
    </button>
  );
}

export function Header({
  active,
  dataset,
  choose,
  inspector = "/evidence/current",
  navigate,
  custom,
  ask = "/",
  disabled = false,
}: {
  active: string;
  dataset: string;
  choose: (s: string) => void;
  inspector?: string;
  navigate?: (tab: string) => void;
  custom?: () => void;
  ask?: string;
  disabled?: boolean;
}) {
  const [open, set] = useState(false),
    header = useRef<HTMLElement>(null),
    toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => {
      if (!header.current?.contains(e.target as Node)) set(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        set(false);
        toggle.current?.focus();
      }
    };
    document.addEventListener("keydown", escape);
    document.addEventListener("pointerdown", close);
    document.addEventListener("focusin", close);
    return () => {
      document.removeEventListener("keydown", escape);
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("focusin", close);
    };
  }, [open]);
  const tabs = [
    ["Ask", ask],
    ["Compare", "/compare"],
    ["Inspector", inspector],
    ["Evaluation", "/evaluation"],
  ];
  const action = (
    <>
      Custom dataset <ArrowUpRight size={28} />
    </>
  );
  return (
    <header className="lab-head" ref={header}>
      <Link href="/" className="wordmark" onClick={() => set(false)}>
        <strong>VERITY</strong>
        <span>
          Document
          <br />
          security lab
        </span>
      </Link>
      <label className="dataset">
        <Layers size={21} />
        <select
          disabled={disabled}
          aria-label="Dataset"
          value={dataset}
          onChange={(e) => {
            set(false);
            choose(e.target.value);
          }}
        >
          <option value="cricket">ICC Cricket</option>
          <option value="ignou">IGNOU</option>
          <option value="custom">Custom PDFs</option>
          <option disabled>UGC · Not supplied</option>
        </select>
        <ChevronDown size={20} />
      </label>
      <button
        className="menu-key"
        ref={toggle}
        aria-controls="workspace-tabs"
        aria-expanded={open}
        aria-label="Menu"
        onClick={() => set(!open)}
      >
        {open ? <X /> : <Menu />}
      </button>
      <nav
        data-lenis-prevent={open ? "" : undefined}
        id="workspace-tabs"
        aria-label="Workspace"
        data-open={open}
        onClick={() => {
          if (open) {
            set(false);
            toggle.current?.focus({ preventScroll: true });
          }
        }}
      >
        {tabs.map(([label, url]) =>
          navigate ? (
            <button
              key={label}
              disabled={disabled}
              aria-current={label === active ? "page" : undefined}
              onClick={() => navigate(label)}
            >
              {label}
            </button>
          ) : (
            <Link
              key={label}
              href={url}
              prefetch={false}
              aria-current={label === active ? "page" : undefined}
            >
              {label}
            </Link>
          ),
        )}
        {custom ? (
          <button
            aria-label="Custom Dataset"
            className="custom-cell"
            disabled={disabled}
            aria-current={active === "Custom dataset" ? "page" : undefined}
            onClick={custom}
          >
            {action}
          </button>
        ) : (
          <Link className="custom-cell" href="/lab?mode=custom">
            {action}
          </Link>
        )}
      </nav>
      <ThemeToggle />
    </header>
  );
}
export function Split({ children }: { children: ReactNode }) {
  return (
    <>
      <span>{children}</span>
      <span>
        <ArrowUpRight size={26} />
      </span>
    </>
  );
}
export function Crumbs({
  items,
}: {
  items: (string | undefined | null | false)[];
}) {
  return (
    <div className="crumbs">
      {items.filter(Boolean).map((item, i) => (
        <span key={i}>
          {!!i && <ChevronDown size={16} />}
          {item}
        </span>
      ))}
    </div>
  );
}
export function Switch({
  label,
  value,
  change,
  disabled,
}: {
  label: string;
  value: boolean;
  change: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={value}
      onClick={() => change(!value)}
      disabled={disabled}
      className="lab-switch"
    >
      <span />
      {label}
    </button>
  );
}
export function Controls({
  a,
  b,
  five,
  setA,
  setB,
  setFive,
  disabled,
}: {
  a: boolean;
  b: boolean;
  five: boolean;
  setA: (v: boolean) => void;
  setB: (v: boolean) => void;
  setFive: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="lab-controls">
      <Switch
        value={a}
        change={setA}
        label="Source allow-list"
        disabled={disabled}
      />
      <Switch
        value={b}
        change={setB}
        label="Conflict refusal"
        disabled={disabled}
      />
      <label className="plain-select">
        <select
          aria-label="Comparison view"
          value={five ? "five" : "three"}
          disabled={disabled}
          onChange={(e) => setFive(e.target.value === "five")}
        >
          <option value="three">Three-way view</option>
          <option value="five">Five-way view</option>
        </select>
        <ChevronDown size={18} />
      </label>
    </div>
  );
}
