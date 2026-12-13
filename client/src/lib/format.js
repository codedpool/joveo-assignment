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
