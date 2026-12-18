import type { ScoreBreakdown as Breakdown } from "@repo/shared-types/domain";

export function ScoreBreakdown({ breakdown }: { breakdown: Breakdown }) {
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">Score breakdown</caption>
      <tbody className="divide-y divide-slate-100">
        {breakdown.components.map((part) => (
          <tr key={part.criterion}>
            <th scope="row" className="w-28 py-2 pr-3 text-left font-medium text-slate-700">{part.criterion}</th>
            <td className="w-40 py-2 pr-3">
              <span className="block h-2 rounded-full bg-slate-100" aria-hidden="true">
                <span
                  className={`block h-2 rounded-full ${part.points === part.maxPoints ? "bg-emerald-500" : part.points > 0 ? "bg-amber-400" : "bg-rose-400"}`}
                  style={{ width: `${(part.points / part.maxPoints) * 100}%` }}
                />
              </span>
            </td>
            <td className="w-16 py-2 pr-3 text-right tabular-nums text-slate-900">{part.points}/{part.maxPoints}</td>
            <td className="py-2 text-slate-600">{part.reason}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
