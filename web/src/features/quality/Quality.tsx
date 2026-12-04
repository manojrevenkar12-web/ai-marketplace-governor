import { pct } from "../../data/format";
import type { Report } from "../../data/types";
import styles from "../shared.module.css";

const LABEL: Record<string, string> = {
  number: "Changed amount",
  date: "Changed notice period",
  party: "Swapped customer",
  clause: "Invented clause",
  negation: "Reversed meaning",
};

export function Quality({ report }: { report: Report }) {
  const g = report.heldout.grounding;
  const gov = report.heldout.summary.governor;
  return (
    <section className={styles.grid} aria-labelledby="quality-h">
      <div>
        <h2 id="quality-h" className={styles.h}>Hallucination check on Finance and Legal answers</h2>
        <p className={styles.lead}>
          {g.answers.toLocaleString("en-GB")} generated answers. Precision {pct(g.precision)}, recall {pct(g.recall)}, clean answers flagged {pct(g.false_flag_rate)}.
        </p>
        <ul className={styles.bars}>
          {Object.entries(g.caught_by_kind).map(([k, v]) => (
            <li key={k}>
              <span>{LABEL[k] ?? k}</span>
              <span className={styles.track}>
                <span className={v > 0 ? styles.barOk : styles.barAlert} style={{ width: `${Math.max(2, 100 * v)}%` }} />
              </span>
              <span className={styles.n}>{pct(v)}</span>
            </li>
          ))}
        </ul>
        <p className={styles.note}>Reversed meanings share the source's words; they need a model judge.</p>
      </div>
      <div>
        <h2 className={styles.h}>Regression testing</h2>
        <p className={styles.lead}>Every release and every scheduled eval scores the app's golden set; a drop beyond the tolerance holds the release.</p>
        <dl className={styles.facts}>
          <div>
            <dt>Answer-quality exposure under the governor</dt>
            <dd>{(gov.by_kind.quality_regression?.exposure_days ?? 0).toLocaleString("en-GB")} days</dd>
          </div>
          <div>
            <dt>Releases held on noise</dt>
            <dd>{gov.false_regression_blocks}</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
