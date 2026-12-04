import { motion, useReducedMotion } from "framer-motion";
import { num } from "../../data/format";
import type { Design, Report } from "../../data/types";
import { standard } from "../../theme/motion";
import styles from "./ExposureMatrix.module.css";

export const SHORT: Record<Design, string> = {
  quarterly_review: "Quarterly review",
  deploy_gate: "Release checks + review",
  governor_no_gateway: "Governor, no gateway",
  governor: "Governor",
};

function step(v: number, max: number): number {
  if (v <= 0) return 0;
  return Math.min(6, 1 + Math.floor((5 * Math.log10(v + 1)) / Math.log10(max + 1)));
}

export function ExposureMatrix({ report }: { report: Report }) {
  const reduce = useReducedMotion();
  const r = report.heldout;
  const kinds = Object.keys(report.kind_labels).filter((k) => (r.summary.quarterly_review.by_kind[k]?.issues ?? 0) > 0);
  const max = Math.max(...r.designs.flatMap((d) => kinds.map((k) => r.summary[d].by_kind[k]?.exposure_days ?? 0)));
  return (
    <figure className={styles.figure}>
      <div className={styles.scroll}>
        <table className={styles.table}>
          <caption className={styles.caption}>Exposure-days by issue, held-out years. Darker means longer exposed.</caption>
          <thead>
            <tr>
              <th scope="col" className={styles.kindHead}>Issue</th>
              <th scope="col" className={styles.num}>Issues</th>
              {r.designs.map((d) => (
                <th key={d} scope="col" className={d === "governor" ? styles.designStrong : styles.design}>
                  {SHORT[d]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {kinds.map((k) => (
              <tr key={k}>
                <th scope="row" className={styles.kind}>
                  {report.kind_labels[k]}
                </th>
                <td className={styles.num}>{r.summary.quarterly_review.by_kind[k]?.issues ?? 0}</td>
                {r.designs.map((d, i) => {
                  const v = r.summary[d].by_kind[k]?.exposure_days ?? 0;
                  const s = step(v, max);
                  return (
                    <motion.td
                      key={d}
                      className={`${styles.cell} ${s >= 4 ? styles.light : ""}`}
                      style={{ background: `var(--seq-${s})` }}
                      initial={reduce ? false : { opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ ...standard, delay: reduce ? 0 : 0.1 + i * 0.12 }}
                    >
                      {v === 0 ? "0" : num(v)}
                    </motion.td>
                  );
                })}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" className={styles.kind}>All issues</th>
              <td className={styles.num}>{r.summary.quarterly_review.issues}</td>
              {r.designs.map((d) => (
                <td key={d} className={`${styles.total} ${d === "governor" ? styles.totalStrong : ""}`}>
                  {num(r.summary[d].exposure_days)}
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
    </figure>
  );
}
