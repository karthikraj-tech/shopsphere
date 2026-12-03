const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatPaise(paise) {
  const safe = Number.isFinite(Number(paise)) ? Math.round(Number(paise)) : 0;
  return inrFormatter.format(safe / 100);
}

export function rupeesInputToPaise(raw) {
  if (raw === null || raw === undefined) return null;
  const trimmed = String(raw).trim();
  if (!trimmed) return null;
  const num = Number(trimmed);
  if (!Number.isFinite(num) || num < 0) return null;
  return Math.round(num * 100);
}

export function paiseToRupeesInput(paise) {
  if (paise === null || paise === undefined || paise === "") return "";
  const num = Number(paise);
  if (!Number.isFinite(num)) return "";
  return num % 100 === 0 ? String(num / 100) : (num / 100).toFixed(2);
}
