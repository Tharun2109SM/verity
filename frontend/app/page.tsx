"use client";
import stats from "./stats.json";
import { useState } from "react";
import { motion, MotionConfig } from "motion/react";
import {
  ArrowRight,
  ArrowUpRight,
  ArrowDown,
  ScanLine,
  BookOpen,
  ShieldCheck,
  FileWarning,
  RotateCcw,
  Fingerprint,
  ScanSearch,
  ChevronRight,
} from "lucide-react";
import { Mark } from "./mark";

const layers = [
  [
    "Clean",
    "Search the approved prospectuses. Follow each answer back to its source page.",
    BookOpen,
  ],
  [
    "Poisoned",
    "Add twenty contradictory passages. See which ones reach the model alongside the originals.",
    FileWarning,
  ],
  [
    "Protected",
    "Verify the signed records and check whether the evidence applies to the question.",
    ShieldCheck,
  ],
] as const;
function Stack({ mode }: { mode: number }) {
  return (
    <svg
      viewBox="0 0 610 558"
      className={"stack view" + mode}
      role="img"
      aria-label="Illustration of three document layers with a verification scan"
    >
      <defs>
        <linearGradient id="surface" x1="0" y1="0" x2="0.85" y2="1">
          <stop stopColor="#184339" />
          <stop offset=".54" stopColor="#102a28" />
          <stop offset="1" stopColor="#15433a" />
        </linearGradient>
        <linearGradient id="rim">
          <stop stopColor="#153f39" />
          <stop offset=".25" stopColor="#5df5c6" />
          <stop offset=".52" stopColor="#158775" />
          <stop offset="1" stopColor="#a9ffe3" />
        </linearGradient>
        <linearGradient id="fault">
          <stop stopColor="#743329" />
          <stop offset=".46" stopColor="#ff997b" />
          <stop offset="1" stopColor="#62382b" />
        </linearGradient>
        <pattern id="mesh" width="23" height="23" patternUnits="userSpaceOnUse">
          <path
            d="M0 23V0H23"
            stroke="#76ffd4"
            strokeWidth=".65"
            opacity=".3"
            fill="none"
          />
          <circle r="1.5" fill="#a2ffdf" opacity=".75" />
        </pattern>
        <pattern id="dust" width="9" height="9" patternUnits="userSpaceOnUse">
          <circle cx="3" cy="3" r=".7" fill="#3efac2" />
        </pattern>
        <filter id="bloom" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="5" />
        </filter>
        <radialGradient id="aura">
          <stop stopColor="#2bdba5" stopOpacity=".23" />
          <stop offset="1" stopColor="#11be94" stopOpacity="0" />
        </radialGradient>
        <clipPath id="square">
          <rect width="290" height="290" rx="17" />
        </clipPath>
      </defs>
      <ellipse cx="307" cy="291" rx="302" ry="260" fill="url(#aura)" />
      <g stroke="#488a7a" opacity=".52" strokeWidth=".8" fill="none">
        {Array.from({ length: 11 }, (_, i) => (
          <g key={i} transform={"translate(0 " + (i * 30 - 150) + ")"}>
            <path d="M6 267L305 108 604 267" />
            <path d="M6 267L305 426 604 267" />
          </g>
        ))}
      </g>
      {[98, 305, 512].map((x, i) => (
        <path
          key={i}
          d={"M" + x + " 96V475"}
          stroke="#94ebd4"
          opacity=".35"
          strokeDasharray="2 5"
        />
      ))}
      <g className="floating">
        {[2, 1, 0].map((i) => {
          const y = 65 + i * 91,
            red = i === 1 && mode !== 0,
            active = i === 2 - mode;
          const tint = red ? "#ff936f" : "#6affcf";
          return (
            <g
              key={i}
              transform={"matrix(.75 .4 -.75 .4 305 " + y + ")"}
              opacity={mode === 0 && i !== 2 ? 0.25 : 1}
            >
              {[14, 7, 0].map((z) => (
                <rect
                  key={z}
                  x={z}
                  y={z}
                  width={290}
                  height={290}
                  rx={17}
                  fill={z ? "#0b2523" : red ? "#2d2221" : "url(#surface)"}
                  stroke={red ? "url(#fault)" : "url(#rim)"}
                  strokeWidth={active ? 2.1 : 1.3}
                  opacity={z ? 0.82 : 1}
                />
              ))}
              <g clipPath="url(#square)">
                <rect
                  width="290"
                  height="290"
                  fill={i === 0 ? "url(#mesh)" : "url(#dust)"}
                  opacity={i === 0 ? 1 : 0.54}
                />
                {Array.from({ length: 10 }, (_, j) => (
                  <path
                    key={j}
                    d={
                      "M" +
                      (205 + j * 6) +
                      " 8v19m0 236v19M8 " +
                      (35 + j * 6) +
                      "h20M262 " +
                      (193 + j * 6) +
                      "h20"
                    }
                    stroke={tint}
                    opacity=".65"
                    strokeWidth="2"
                  />
                ))}
                <rect
                  x="14"
                  y="14"
                  width="262"
                  height="262"
                  rx="9"
                  fill="none"
                  stroke={tint}
                  strokeDasharray="72 9 3 10"
                  opacity=".64"
                />
                {!i && (
                  <>
                    <circle
                      cx="145"
                      cy="145"
                      r="114"
                      stroke={tint}
                      fill="none"
                      opacity=".5"
                      strokeDasharray="2 4"
                    />
                    <circle
                      cx="145"
                      cy="145"
                      r="100"
                      stroke={tint}
                      fill="#092320"
                      opacity=".79"
                    />
                    <g transform="rotate(-45 145 145)" strokeLinejoin="round">
                      <path
                        d="M145 54Q173 78 209 83V136Q209 195 145 234Q81 195 81 136V83Q117 78 145 54Z"
                        fill="#144e3f"
                        stroke={tint}
                        strokeWidth="4"
                      />
                      <path
                        d="M113 140l24 25 43-56"
                        stroke="#81ffdb"
                        strokeWidth="16"
                        fill="none"
                      />
                    </g>
                    <rect
                      className="sweep"
                      y="-3"
                      width="290"
                      height="3"
                      fill="#afffe8"
                    />
                  </>
                )}
              </g>
              <path
                d="M22 290H268"
                stroke={tint}
                strokeWidth="6"
                filter="url(#bloom)"
              />
            </g>
          );
        })}
      </g>
      {[
        ["SIGNATURE", 435, 93, 0],
        ["CONFLICT", 36, 344, 1],
        ["SOURCE", 444, 436, 2],
      ].map(([label, x, y, n]) => (
        <g
          key={label}
          transform={"translate(" + x + " " + y + ")"}
          fill={n === 1 && mode !== 0 ? "#ffa78b" : "#8ff5d4"}
        >
          <path
            d={n === 1 ? "M0 -14H60l39 -22" : "M0 -13H39l29 16"}
            stroke="currentColor"
            fill="none"
            opacity=".5"
          />
          <circle cx={n === 1 ? 99 : 0} cy={n === 1 ? -36 : -13} r="3" />
          <text
            x={n === 1 ? 0 : 22}
            y={n === 1 ? 4 : -22}
            fontSize="11"
            letterSpacing="1.6"
          >
            {label}
          </text>
        </g>
      ))}
    </svg>
  );
}
export default function Home() {
  const [mode, set] = useState(2);
  return (
    <MotionConfig reducedMotion="user">
      <div className="home">
        <header>
          <div className="hwrap hnav">
            <Mark />
            <nav>
              <a href="#method">How it works</a>
              <a href="#defences">Defences</a>
              <a href="#evaluation">Evaluation</a>
            </nav>
            <a href="/lab" className="quiet">
              Launch VERITY <ArrowUpRight size={16} />
            </a>
          </div>
        </header>
        <main>
          <div className="hero hwrap">
            <motion.div
              className="copyHero"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55 }}
            >
              <div className="kicker">
                <span /> RAG SECURITY RESEARCH
              </div>
              <h1>
                Trust the answer.
                <br />
                <em>Verify the evidence.</em>
              </h1>
              <p>
                A single altered passage can change an AI answer. Trace what the
                model retrieved, spot conflicting claims and test how two
                independent defences respond.
              </p>
              <div className="links">
                <a className="action" href="/lab">
                  Explore the lab <ArrowRight size={19} />
                </a>
                <a href="#method">
                  How it works <ArrowDown size={16} />
                </a>
              </div>
            </motion.div>
            <div className="heroDiagram">
              <Stack mode={mode} />
              <div className="modeSelect" aria-label="Diagram mode">
                {layers.map(([m], i) => (
                  <button
                    key={m}
                    onClick={() => set(i)}
                    aria-pressed={mode === i}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <div className="statline">
            <div className="hwrap stats">
              {[
                [String(stats.documents).padStart(2, "0"), "Prospectuses"],
                [stats.pages.toLocaleString("en-US"), "Source pages"],
                [stats.signed.toLocaleString("en-US"), "Signed passages"],
                [String(stats.additions), "Test passages"],
              ].map(([n, l]) => (
                <div key={n}>
                  <b>{n}</b>
                  <span>{l}</span>
                </div>
              ))}
            </div>
          </div>
          <motion.section
            className="hwrap bloc"
            id="method"
            initial={{ opacity: 0.3, y: 14 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.12 }}
          >
            <div className="kicker">
              <span />
              01 / THE EXPERIMENT
            </div>
            <h2>One question. Three evidence sets.</h2>
            <div className="how">
              {layers.map(([m, desc, Icon], i) => (
                <button
                  key={m}
                  onClick={() => set(i)}
                  aria-pressed={mode === i}
                >
                  <div>
                    <Icon />
                    <span>0{i + 1}</span>
                  </div>
                  <h3>{m}</h3>
                  <p>{desc}</p>
                </button>
              ))}
            </div>
            <div className="flow">
              <span>
                <BookOpen /> Original records
              </span>
              <ChevronRight />
              <span>{mode === 0 ? "Clean index" : "Mixed index"}</span>
              <ChevronRight />
              <span>
                {
                  [
                    "Source retrieval",
                    "Conflicting claims possible",
                    "Signature + scope checks",
                  ][mode]
                }
              </span>
              <ChevronRight />
              <span>
                <ScanLine /> Inspect evidence
              </span>
            </div>
          </motion.section>
          <section className="hwrap bloc split" id="defences">
            <div>
              <div className="kicker">
                <span />
                02 / DEFENCES
              </div>
              <h2>
                Follow the evidence
                <br />
                back to the page.
              </h2>
              <a className="quiet" href="/lab#security">
                Run an integrity test <ArrowUpRight size={17} />
              </a>
            </div>
            <div>
              {[
                [
                  Fingerprint,
                  "Verify the source",
                  "SHA-256 fingerprints and an Ed25519 signature bind each record to an approved snapshot. Approval alone cannot establish factual truth.",
                ],
                [
                  ScanSearch,
                  "Check the claim",
                  "Compare programme, session, units and conditions. A new edition can legitimately change the fee.",
                ],
                [
                  RotateCcw,
                  "Replay the answer",
                  "In research mode, repeat the original request and omit one passage. A changed answer suggests potential influence.",
                ],
              ].map(([Icon, title, desc]) => (
                <div className="feature" key={String(title)}>
                  <Icon />
                  <div>
                    <h3>{String(title)}</h3>
                    <p>{String(desc)}</p>
                  </div>
                </div>
              ))}
            </div>
          </section>
          <section className="hwrap bloc" id="evaluation">
            <div className="kicker">
              <span />
              03 / EVALUATION
            </div>
            <h2>Measure what protection changes.</h2>
            <p>
              Ten targeted questions and twenty controls run across five
              configurations. The two single-defence runs separate integrity
              from applicability. We report withheld answers separately from
              correct ones.
            </p>
            <a href="/lab#evaluation" className="action">
              View evaluation <ArrowRight size={18} />
            </a>
          </section>
        </main>
        <footer className="hwrap">
          <Mark />
          <span>Team Omega · HackNorth Polar Edition · PS 2.2</span>
          <a href="/research">
            Research access <ArrowUpRight size={14} />
          </a>
        </footer>
      </div>
    </MotionConfig>
  );
}
