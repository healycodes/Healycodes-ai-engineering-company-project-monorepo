"use client";

import { roundUp } from "@/lib/telemetryReport";

export interface Bar {
  date: string;
  /** null = there was nothing to measure that day, which is not the same as 0. */
  value: number | null;
  detail: string;
}

const short = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
export const dayLabel = (date: string) => short.format(new Date(`${date}T00:00:00Z`));

/** One bar per day. Hover or focus a day to read it. The tables on the page have the same numbers. */
export function DailyBars({ label, bars, max, format }: {
  label: string; bars: Bar[]; max: number; format: (value: number) => string;
}) {
  const every = Math.ceil(bars.length / 10); // long periods: not every day fits under its bar
  const top = roundUp(max);
  return (
    <div className="flex gap-3">
      <div aria-hidden className="flex h-40 flex-col justify-between text-right text-xs tabular-nums text-slate-500">
        <span className="-translate-y-1/2">{format(top)}</span>
        <span className="translate-y-1/2">{format(0)}</span>
      </div>
      <ul aria-label={label} className="flex min-w-0 flex-1">
        {bars.map((bar, i) => {
          const text = `${dayLabel(bar.date)}: ${bar.value === null ? "no data" : format(bar.value)}`;
          const side = i < bars.length / 3 ? "left-0" : i >= (bars.length * 2) / 3 ? "right-0" : "left-1/2 -translate-x-1/2";
          return (
            <li key={bar.date} tabIndex={0} aria-label={`${text}. ${bar.detail}`} className="group relative min-w-0 flex-1 rounded-sm">
              <div className="flex h-40 items-end justify-center border-y border-slate-200 px-px">
                <span
                  className="block w-full max-w-6 rounded-t bg-indigo-500 group-hover:bg-indigo-700 group-focus:bg-indigo-700"
                  style={{ height: bar.value ? `max(2px, ${(Math.min(bar.value, top) / top) * 100}%)` : 0 }}
                />
              </div>
              <span aria-hidden className={`mt-1.5 flex justify-center whitespace-nowrap text-xs text-slate-500 ${i % (every * 2) ? "max-sm:invisible" : ""}`}>
                {i % every === 0 ? dayLabel(bar.date) : ""}
              </span>
              <span
                aria-hidden
                className={`pointer-events-none absolute bottom-full z-10 mb-1 hidden whitespace-nowrap rounded-lg bg-slate-900 px-3 py-2 text-xs text-slate-300 shadow-lg group-hover:block group-focus:block ${side}`}
              >
                <strong className="block text-sm text-white">{bar.value === null ? "No data" : format(bar.value)}</strong>
                {dayLabel(bar.date)} · {bar.detail}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
