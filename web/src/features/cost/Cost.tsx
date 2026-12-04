import { num } from "../../data/format";
import type { Report } from "../../data/types";
import { SHORT } from "../matrix/ExposureMatrix";
import styles from "../shared.module.css";

export function Cost({ report }: { report: Report }) {
  const r = report.heldout;
  const g = r.gateway;
  return (
    <section aria-labelledby="cost-h">
      <h2 id="cost-h" className={styles.h}>What it costs</h2>
      <p className={styles.lead}>
        Reviewer hours include triaging every finding. Blocked calls are legitimate new uses refused until the team updates the manifest.
      </p>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Design</th>
            <th scope="col" className={styles.r}>Reviewer hours</th>
            <th scope="col" className={styles.r}>Legitimate calls blocked</th>
            <th scope="col" className={styles.r}>Releases held on noise</th>
            <th scope="col" className={styles.r}>Issues open at year end</th>
          </tr>
        </thead>
        <tbody>
          {r.designs.map((d) => (
            <tr key={d}>
              <th scope="row">{SHORT[d]}</th>
              <td className={styles.r}>{num(r.summary[d].reviewer_hours)}</td>
              <td className={styles.r}>{num(r.summary[d].blocked_legit_calls)}</td>
              <td className={styles.r}>{r.summary[d].false_regression_blocks}</td>
              <td className={styles.r}>{r.summary[d].never_caught}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        A gateway decision takes {(g.p50_ms * 1000).toFixed(0)} µs at p50 and {g.p99_ms.toFixed(1)} ms at p99 in-process, measured over{" "}
        {g.calls.toLocaleString("en-GB")} calls.
      </p>
    </section>
  );
}
