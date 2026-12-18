/** Names the Milestone 2 function (packages/shared/domain) that produced what is on screen. */
export function Source({ fn }: { fn: string | string[] }) {
  const names = Array.isArray(fn) ? fn : [fn];
  return (
    <span className="text-[11px] text-slate-400">
      {names.map((name, index) => (
        <span key={name}>
          {index > 0 && " + "}
          <code className="font-mono text-indigo-600">{name}()</code>
        </span>
      ))}
    </span>
  );
}
