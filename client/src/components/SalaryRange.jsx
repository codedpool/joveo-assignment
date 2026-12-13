import { money, moneyShort } from "@/lib/format";

/** The middle 50% of disclosed pay as a bar, with a tick at the median. */
export default function SalaryRange({ band }) {
  const { low, median, high, currency, period, n_postings: n } = band;
  if (median == null) {
    return <p className="text-slate">No usable pay data in these postings, so no band is given.</p>;
  }
  if (n < 3) {
    return (
      <p className="text-slate">
        Only {n} posting{n === 1 ? "" : "s"} listed pay (one example: {money(median, currency)} per {period}), too few
        to recommend a band.
      </p>
    );
  }
  const span = Math.max(high - low, median * 0.1);
  const min = Math.max(low - span * 0.6, 0);
  const max = high + span * 0.6;
  const pos = (v) => `${((v - min) / (max - min)) * 100}%`;

  return (
    <figure>
      <div className="relative h-12" role="img" aria-label={`Middle 50% of pay: ${money(low, currency)} to ${money(high, currency)}, median ${money(median, currency)}`}>
        <div className="absolute inset-x-0 top-6 h-0.5 bg-rule" />
        <div className="absolute top-4 h-4 rounded-sm bg-trail-soft border border-trail" style={{ left: pos(low), width: `calc(${pos(high)} - ${pos(low)})` }} />
        <div className="absolute top-2 h-8 w-0.5 bg-trail" style={{ left: pos(median) }} />
        <span className="absolute -top-1 -translate-x-1/2 text-sm font-medium text-trail" style={{ left: pos(median) }}>
          {moneyShort(median, currency)}
        </span>
      </div>
      <div className="flex justify-between text-sm text-slate -mt-1">
        <span>{moneyShort(low, currency)}</span>
        <span>{moneyShort(high, currency)}</span>
      </div>
      <figcaption className="mt-2 text-sm text-slate">
        Middle 50% of disclosed pay, per {period}. Median {money(median, currency)}, from {n} postings.
      </figcaption>
    </figure>
  );
}
