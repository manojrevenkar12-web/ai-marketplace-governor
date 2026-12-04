import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { ErrorState, Loading } from "../components/StateView";
import { Tabs } from "../components/Tabs";
import { num } from "../data/format";
import { useReport } from "../data/useReport";
import { Contract } from "../features/contract/Contract";
import { Cost } from "../features/cost/Cost";
import { ExposureMatrix } from "../features/matrix/ExposureMatrix";
import { Privacy } from "../features/privacy/Privacy";
import { Quality } from "../features/quality/Quality";
import { quick } from "../theme/motion";
import styles from "./App.module.css";

type Tab = "privacy" | "quality" | "cost" | "contract";
const TABS: { id: Tab; label: string }[] = [
  { id: "privacy", label: "Consent and personal data" },
  { id: "quality", label: "Answer quality" },
  { id: "cost", label: "Cost and friction" },
  { id: "contract", label: "Contract" },
];

export function App() {
  const [load, retry] = useReport();
  const [tab, setTab] = useState<Tab>("privacy");
  return (
    <main className={styles.page}>
      <header>
        <p className={styles.name}>ai-marketplace-governor</p>
        <h1 className={styles.title}>Every internal AI app, kept to what it declared</h1>
      </header>
      {load.state === "loading" && <Loading what="the held-out years" />}
      {load.state === "error" && <ErrorState message={load.message} onRetry={retry} />}
      {load.state === "ready" && (
        <>
          <p className={styles.lead}>
            Three held-out simulated years of a 400-person privacy company and its AI marketplace. Quarterly reviews left issues
            exposed for {num(load.data.heldout.summary.quarterly_review.exposure_days)} days in total; the governor, for{" "}
            {num(load.data.heldout.summary.governor.exposure_days)}.
          </p>
          <ExposureMatrix report={load.data} />
          <Tabs tabs={TABS} value={tab} onChange={setTab} />
          <AnimatePresence mode="wait">
            <motion.div key={tab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={quick}>
              {tab === "privacy" && <Privacy report={load.data} />}
              {tab === "quality" && <Quality report={load.data} />}
              {tab === "cost" && <Cost report={load.data} />}
              {tab === "contract" && <Contract report={load.data} />}
            </motion.div>
          </AnimatePresence>
        </>
      )}
      <footer className={styles.footer}>
        Generated from {load.state === "ready" ? load.data.generated_from : "reports/heldout.json"} by <code>gov report</code>. The company is simulated;
        the gateway, consent decoding, redaction and grounding check are real code.
      </footer>
    </main>
  );
}
