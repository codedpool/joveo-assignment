"use client";

import { useEffect, useState } from "react";
import { getGraph } from "@/lib/api";

/** The compiled graph's real nodes and edges, fetched once from the API. */
export function useGraph() {
  const [graph, setGraph] = useState(null);
  useEffect(() => {
    let alive = true;
    getGraph().then(
      (g) => alive && setGraph(g),
      () => {},
    );
    return () => {
      alive = false;
    };
  }, []);
  return graph;
}
