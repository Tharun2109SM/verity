"use client";
import stats from "../../stats.json";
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
import { Mark } from "../../mark";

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
            <a href="/research/legacy-lab" className="quiet">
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
              transition={{ duration: 0.28 }}
            >
              <div className="kicker">
                <span /> RAG SECURITY RESEARCH
              </div>
              <h1>IGNOU document lab</h1>
              <p>
                A single altered passage can change an AI answer. Trace what the
                model retrieved, spot conflicting claims and test how two
                independent defences respond.
              </p>
              <div className="links">
                <a className="action" href="/research/legacy-lab">
                  Explore the lab <ArrowRight size={19} />
                </a>
                <a href="#method">
                  How it works <ArrowDown size={16} />
                </a>
              </div>
            </motion.div>
            <div className="heroDiagram">
              <div className="mode-record" data-mode={layers[mode][0]}>
                <h2>{layers[mode][0]}</h2>
                <p>{layers[mode][1]}</p>
              </div>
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
              <a className="quiet" href="/research/legacy-lab#security">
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
            <a href="/research/legacy-lab#evaluation" className="action">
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
