"use client";

import { useDrip } from "@/hooks/useDrip";
import { BENDS, BOX, CANVAS, EDGE_LABELS, KIND, LABELS, POSITIONS } from "@/lib/graphLayout";

const { w: BW, h: BH } = BOX;

/** Point where the line from a box centre towards `to` leaves the box. */
function exitPoint([cx, cy], [tx, ty], pad = 0) {
  const dx = tx - cx;
  const dy = ty - cy;
  if (!dx && !dy) return [cx, cy];
  const hw = BW / 2 + pad;
  const hh = BH / 2 + pad;
  const t = Math.min(dx ? hw / Math.abs(dx) : Infinity, dy ? hh / Math.abs(dy) : Infinity);
  return [cx + dx * t, cy + dy * t];
}

function edgeGeometry(edge) {
  const a = POSITIONS[edge.source];
  const b = POSITIONS[edge.target];
  if (!a || !b) return null;
  const [bx, by] = BENDS[`${edge.source}>${edge.target}`] ?? [0, 0];
  const mid = [(a[0] + b[0]) / 2 + bx, (a[1] + b[1]) / 2 + by];
  const bent = bx || by;
  const aim = bent ? mid : b;
  const start = exitPoint(a, edge.source.startsWith("__") ? b : aim, 0);
  const end = exitPoint(b, bent ? mid : a, 5);
  const ctrl = bent ? [mid[0] * 2 - (start[0] + end[0]) / 2, mid[1] * 2 - (start[1] + end[1]) / 2] : null;
  const d = ctrl
    ? `M${start[0]},${start[1]} Q${ctrl[0]},${ctrl[1]} ${end[0]},${end[1]}`
    : `M${start[0]},${start[1]} L${end[0]},${end[1]}`;
  const label = ctrl
    ? [(start[0] + 2 * ctrl[0] + end[0]) / 4, (start[1] + 2 * ctrl[1] + end[1]) / 4]
    : [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2];
  return { d, label };
}

function Node({ id, state, count }) {
  const [x, y] = POSITIONS[id];
  const kind = KIND[id];
  const text = LABELS[id] ?? id;

  if (kind === "terminal") {
    return (
      <g>
        <circle cx={x} cy={y} r={11} className={state === "visited" ? "fill-ink" : "fill-white/70 stroke-ink/30"} strokeWidth={1.5} />
        <text x={x} y={y + 28} textAnchor="middle" className="fill-slate text-[12px]">{text}</text>
      </g>
    );
  }

  const left = x - BW / 2;
  const top = y - BH / 2;
  const stroke =
    state === "waiting" ? "#cf4219" : state === "active" ? "#cf4219" : state === "visited" ? "#1f2430" : "rgba(31,36,48,0.28)";
  const fill = state === "waiting" ? "#fbe7df" : state === "active" ? "#ffffff" : state === "visited" ? "rgba(255,255,255,0.95)" : "rgba(255,255,255,0.55)";
  const clip = 9;
  const shape =
    kind === "decision"
      ? `${left + clip},${top} ${left + BW - clip},${top} ${left + BW},${y} ${left + BW - clip},${top + BH} ${left + clip},${top + BH} ${left},${y}`
      : null;

  return (
    <g>
      {kind === "parallel" &&
        [10, 5].map((o) => (
          <rect key={o} x={left + o} y={top - o * 0.6} width={BW} height={BH} rx={9} fill="rgba(255,255,255,0.6)" stroke={stroke} strokeOpacity={0.45} />
        ))}
      {shape ? (
        <polygon points={shape} fill={fill} stroke={stroke} strokeWidth={state === "unvisited" ? 1.2 : 1.8} />
      ) : (
        <rect x={left} y={top} width={BW} height={BH} rx={9} fill={fill} stroke={stroke} strokeWidth={state === "unvisited" ? 1.2 : 1.8} strokeDasharray={kind === "pause" && state === "unvisited" ? "4 3" : undefined} />
      )}
      {state === "active" && (
        <rect x={left - 4} y={top - 4} width={BW + 8} height={BH + 8} rx={12} fill="none" stroke="#cf4219" strokeWidth={2} className="graph-pulse" />
      )}
      {kind === "pause" && (
        <g fill={state === "unvisited" ? "rgba(207,66,25,0.55)" : "#cf4219"}>
          <rect x={left + 9} y={y - 6} width={3} height={12} rx={1} />
          <rect x={left + 15} y={y - 6} width={3} height={12} rx={1} />
        </g>
      )}
      <text
        x={kind === "pause" ? x + 9 : x}
        y={y + 4.5}
        textAnchor="middle"
        className={`text-[12.5px] ${state === "unvisited" ? "fill-slate" : "fill-ink"} font-medium`}
      >
        {text}
      </text>
      {count > 1 && (
        <g>
          <circle cx={left + BW - 2} cy={top + 2} r={10} fill="#1f2430" />
          <text x={left + BW - 2} y={top + 6} textAnchor="middle" className="fill-white text-[11px] font-medium">{count}</text>
        </g>
      )}
    </g>
  );
}

/**
 * The real compiled graph, drawn. Nodes fill in as the run reaches them, the node the agent is
 * on pulses, and a node that needs the user is shown as waiting.
 * @param {{nodes:{id:string}[], edges:{source:string,target:string,conditional:boolean}[]}|null} graph
 * @param {Array<{node:string}>} events node events received so far
 * @param {string|null} waiting node id the run is paused at
 */
export default function GraphView({ graph, events = [], waiting = null, done = false, live = true }) {
  const shown = useDrip(events);
  const seen = live ? shown : events;
  if (!graph) {
    return <p className="text-slate">The graph is not available until the server answers.</p>;
  }

  const counts = {};
  for (const e of seen) counts[e.node] = (counts[e.node] ?? 0) + 1;
  if (seen.length) counts.__start__ = 1;
  if (done) counts.__end__ = 1;
  const last = seen.length ? seen[seen.length - 1].node : null;
  const state = (id) =>
    waiting === id ? "waiting" : !done && !waiting && last === id ? "active" : counts[id] ? "visited" : "unvisited";

  const edges = graph.edges.filter((e) => POSITIONS[e.source] && POSITIONS[e.target]);
  const ids = graph.nodes.map((n) => n.id).filter((id) => POSITIONS[id]);

  return (
    <svg viewBox={`${CANVAS.x} ${CANVAS.y} ${CANVAS.w} ${CANVAS.h}`} role="img" aria-label="The agent's graph of steps" className="block w-full h-auto">
      <defs>
        {[["a-dim", "rgba(31,36,48,0.3)"], ["a-on", "#1f2430"]].map(([id, color]) => (
          <marker key={id} id={id} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,1 L9,5 L0,9 z" fill={color} />
          </marker>
        ))}
      </defs>

      {edges.map((e) => {
        const geo = edgeGeometry(e);
        if (!geo) return null;
        const on = counts[e.source] && counts[e.target];
        const key = `${e.source}>${e.target}`;
        const label = EDGE_LABELS[key];
        return (
          <g key={key}>
            <path
              d={geo.d}
              fill="none"
              stroke={on ? "#1f2430" : "rgba(31,36,48,0.28)"}
              strokeWidth={on ? 1.7 : 1.2}
              strokeDasharray={e.conditional ? "5 4" : undefined}
              markerEnd={`url(#${on ? "a-on" : "a-dim"})`}
              className="transition-[stroke] duration-500"
            />
            {label && (
              <text x={geo.label[0]} y={geo.label[1] - 6} textAnchor="middle" className="fill-slate text-[11px] italic" paintOrder="stroke" stroke="rgba(244,246,253,0.9)" strokeWidth={4}>
                {label}
              </text>
            )}
          </g>
        );
      })}

      {ids.map((id) => (
        <Node key={id} id={id} state={state(id)} count={counts[id] ?? 0} />
      ))}
    </svg>
  );
}
