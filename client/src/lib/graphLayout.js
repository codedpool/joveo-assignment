/**
 * Where each node of the compiled graph is drawn. Names must match the server's graph
 * (a server test pins the node list). Coordinates are box centres in a 1100 x 390 canvas.
 */
export const BOX = { w: 116, h: 38 };
export const CANVAS = { x: 0, y: -30, w: 1100, h: 440 };

export const POSITIONS = {
  __start__: [34, 70],
  load_preferences: [112, 70],
  intake: [256, 70],
  assess_clarity: [400, 70],
  plan_search: [548, 70],
  approve_plan: [696, 70],
  fetch_agent: [846, 70],
  dedupe_filter: [1000, 70],
  clarify: [400, 190],
  tools: [846, 190],
  broaden_search: [690, 190],
  check_enough: [1000, 310],
  analyze_batch: [810, 310],
  merge_analysis: [660, 310],
  write_brief: [520, 310],
  save_preferences: [380, 310],
  __end__: [250, 310],
};

/** The jobs each node type does in the picture. */
export const KIND = {
  clarify: "pause",
  approve_plan: "pause",
  assess_clarity: "decision",
  check_enough: "decision",
  analyze_batch: "parallel",
  __start__: "terminal",
  __end__: "terminal",
};

export const LABELS = {
  __start__: "start",
  __end__: "end",
};

/** Short words on the edges that carry a decision. Key: "source>target". */
export const EDGE_LABELS = {
  "assess_clarity>clarify": "unclear",
  "assess_clarity>plan_search": "clear",
  "approve_plan>plan_search": "rejected",
  "fetch_agent>tools": "tool call",
  "check_enough>broaden_search": "too few",
  "check_enough>analyze_batch": "Send x N",
  "check_enough>merge_analysis": "nothing to analyse",
};

/** Edges that need a bend to avoid crossing nodes. Value: [dx, dy] added to the midpoint control. */
export const BENDS = {
  "approve_plan>plan_search": [0, -62],
  "check_enough>merge_analysis": [0, 84],
  "assess_clarity>clarify": [-16, 0],
  "clarify>assess_clarity": [16, 0],
  "fetch_agent>tools": [-16, 0],
  "tools>fetch_agent": [16, 0],
};
