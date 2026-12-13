const SYMBOLS = { USD: "$", GBP: "£", EUR: "€", INR: "₹", AUD: "A$", CAD: "C$" };

/** Format an annual amount the same way the server does (lakh for large INR values). */
export function money(value, currency) {
  if (value == null) return null;
  const symbol = SYMBOLS[currency] ?? `${currency} `;
  const text = `${symbol}${Math.round(value).toLocaleString("en-US")}`;
  return currency === "INR" && value >= 100000 ? `${text} (${(value / 100000).toFixed(1)} lakh)` : text;
}

/** Short form for chart axes: 14.5L, 173k. */
export function moneyShort(value, currency) {
  if (value == null) return "";
  const symbol = SYMBOLS[currency] ?? "";
  if (currency === "INR" && value >= 100000) return `${symbol}${(value / 100000).toFixed(1)}L`;
  if (value >= 1000) return `${symbol}${Math.round(value / 1000)}k`;
  return `${symbol}${Math.round(value)}`;
}

export const percent = (share) => `${Math.round(share * 100)}%`;

/** "just now", "5 minutes ago", "2 days ago". */
export function timeAgo(when) {
  const seconds = Math.max(0, (Date.now() - new Date(when).getTime()) / 1000);
  const units = [["day", 86400], ["hour", 3600], ["minute", 60]];
  for (const [name, size] of units) {
    const n = Math.floor(seconds / size);
    if (n >= 1) return `${n} ${name}${n === 1 ? "" : "s"} ago`;
  }
  return "just now";
}
