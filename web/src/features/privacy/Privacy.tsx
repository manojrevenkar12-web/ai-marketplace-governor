import { num, pct } from "../../data/format";
import type { Report } from "../../data/types";
import { SHORT } from "../matrix/ExposureMatrix";
import styles from "../shared.module.css";

const PURPOSE: Record<string, string> = {
  campaign_measurement: "Campaign measurement (TCF 7, 9)",
  audience_insights: "Audience insights (TCF 9)",
  product_analytics: "Product analytics (TCF 8, 10)",
};

export function Privacy({ report }: { report: Report }) {
  const r = report.heldout;
  const missed = Object.entries(r.pii.missed_kinds);
  return (
    <section className={styles.grid} aria-labelledby="privacy-h">
      <div>
        <h2 id="privacy-h" className={styles.h}>Consent at query time</h2>
        <p className={styles.lead}>Share of the simulated end users the gateway removes, after decoding each user's TC string.</p>
        <ul className={styles.bars}>
          {Object.entries(r.consent_drop_share).map(([p, v]) => (
            <li key={p}>
              <span>{PURPOSE[p] ?? p}</span>
              <span className={styles.track}>
                <span className={styles.barAlert} style={{ width: `${100 * v}%` }} />
              </span>
              <span className={styles.n}>{pct(v)}</span>
            </li>
          ))}
        </ul>
        <p className={styles.note}>
          {r.tcf.agree.toLocaleString("en-GB")} of {r.tcf.strings.toLocaleString("en-GB")} test strings decode the same as the IAB reference library.
        </p>
      </div>
      <div>
        <h2 className={styles.h}>Personal data that leaves</h2>
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col">Design</th>
              <th scope="col" className={styles.r}>End-user rows without consent</th>
              <th scope="col" className={styles.r}>Personal data items to external models</th>
            </tr>
          </thead>
          <tbody>
            {r.designs.map((d) => (
              <tr key={d}>
                <th scope="row">{SHORT[d]}</th>
                <td className={styles.r}>{num(r.summary[d].end_user_rows_without_consent)}</td>
                <td className={styles.r}>{num(r.summary[d].pii_items_to_external_models)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className={styles.note}>
          Redaction misses {pct(r.pii.miss_rate)} of personal data items in generated prompts:{" "}
          {missed.map(([k, v]) => `${v} ${k === "local_phone" ? "local phone numbers" : k === "name" ? "names" : k}`).join(" and ")}.
        </p>
      </div>
    </section>
  );
}
