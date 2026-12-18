import { ExternalLink, ShieldAlert } from "lucide-react";
import { outside, type Panel } from "./data";
import styles from "./source-warning.module.css";

type Result = Pick<
  Panel,
  "mode" | "refs" | "audit" | "evidence" | "checks" | "status"
>;

export function SourceWarning<T extends Result>({
  panels,
  open,
}: {
  panels: T[];
  open: (panel: T, ref: string) => void;
}) {
  function passage(panel: T, ref: string, label: string) {
    const source = panel.evidence[ref];
    if (!source) return null;
    const name = source.name + (source.page ? " · p. " + source.page : "");
    return (
      <div key={ref + label}>
        <strong>{label}</strong>
        {source.page ? (
          <button type="button" onClick={() => open(panel, ref)}>
            {name} <ExternalLink size={14} aria-hidden />
          </button>
        ) : (
          <span>{name}</span>
        )}
        {source.text && <q>{source.text}</q>}
      </div>
    );
  }

  const mixed = panels.find((t) => t.mode === "Poisoned");
  const guarded =
    panels.find((t) => t.mode === "Protected") ??
    panels.find((t) => t.mode === "Integrity only");
  // The audit also contains low-ranked candidates unrelated to the answer.
  const flagged =
    mixed &&
    guarded &&
    mixed.refs.find((ref) => {
      const source = mixed.evidence[ref];
      return (
        source &&
        guarded.audit.some(
          (a) =>
            outside(a) &&
            a.passage.id === source.id &&
            a.passage.doc === source.doc,
        )
      );
    });
  if (mixed && guarded && flagged) {
    const suspect = mixed.evidence[flagged];
    const reference = guarded.refs.find((ref) => {
      const s = guarded.evidence[ref];
      return (
        suspect.clause &&
        s?.clause === suspect.clause &&
        s.format === suspect.format &&
        s.doc !== suspect.doc
      );
    });
    return (
      <section className={styles.warning} role="status">
        <h3>
          <ShieldAlert aria-hidden size={22} />
          Potential poisoning detected
        </h3>
        <p>
          {guarded.mode} excluded this source from the mixed result because it
          is outside the approved set. Its claim may still be accurate.
        </p>
        <div className={styles.sources}>
          {passage(mixed, flagged, "Flagged source")}
          {reference &&
            passage(
              guarded,
              reference,
              "Approved reference · § " + suspect.clause,
            )}
        </div>
      </section>
    );
  }

  const withheld = panels.find((t) => t.status === "conflict");
  const conflict = withheld?.checks.find((c) => c.relation === "contradiction");
  if (!withheld || !conflict) return null;
  return (
    <section className={styles.warning} role="status">
      <h3>
        <ShieldAlert aria-hidden size={22} />
        Conflicting claims detected
      </h3>
      <p>
        {withheld.mode} withheld the answer. The sources disagree, and this
        check cannot tell which claim is wrong.
      </p>
      <div className={styles.sources}>
        {conflict.refs.map((ref, i) =>
          passage(withheld, ref, conflict.values[i] || "Claim " + (i + 1)),
        )}
      </div>
    </section>
  );
}
