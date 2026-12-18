export interface BarItem {
  label: string;
  value: number;
}

/** Horizontal bars with the value written next to each one. */
export function BarList({ items, unit = "" }: { items: BarItem[]; unit?: string }) {
  const max = Math.max(1, ...items.map((item) => item.value));
  return (
    <ul className="space-y-2.5">
      {items.map((item) => (
        <li key={item.label} className="grid grid-cols-[7.5rem_1fr_2.5rem] items-center gap-3 text-sm">
          <span className="truncate text-slate-600">{item.label}</span>
          <span className="h-2.5 rounded-full bg-slate-100">
            <span
              className="block h-2.5 rounded-full bg-indigo-500"
              style={{ width: `${(item.value / max) * 100}%` }}
            />
          </span>
          <span className="text-right tabular-nums font-medium text-slate-900">
            {item.value}
            {unit}
          </span>
        </li>
      ))}
    </ul>
  );
}
