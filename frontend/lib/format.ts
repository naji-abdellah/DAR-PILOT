// A fixed locale, so the server and the browser format prices the same way
// (a different default locale would cause a hydration mismatch).
const MAD = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

/** 5000000 -> "5,000,000 MAD" */
export function formatMad(amount: number): string {
  return `${MAD.format(amount)} MAD`;
}
