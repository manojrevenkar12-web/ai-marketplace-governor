import { Empty } from "../../components/StateView";
import type { Report } from "../../data/types";
import styles from "../shared.module.css";

export function Contract({ report }: { report: Report }) {
  const checks = report.contract.heldout;
  if (!checks.length) return <Empty title="No contract checks yet." hint="Add checks to config/evals.yml and run gov report." />;
  return (
    <section aria-labelledby="contract-h">
      <h2 id="contract-h" className={styles.h}>Eval contract, held-out</h2>
      <ul className={styles.checks}>
        {checks.map((c) => (
          <li key={c.id} className={c.passed ? styles.pass : styles.fail}>
            <span className={styles.state}>{c.passed ? "Passes" : "Fails"}</span>
            <span>{c.claim}</span>
            <span className={styles.owner}>{c.owner}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
