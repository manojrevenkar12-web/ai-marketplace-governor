export const pct = (x: number | null | undefined, d = 0) => (x == null ? "–" : `${(100 * x).toFixed(d)}%`);
export const num = (x: number, d = 0) => x.toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d });
