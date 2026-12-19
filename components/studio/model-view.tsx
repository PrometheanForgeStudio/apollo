"use client";

import dynamic from "next/dynamic";

/** A turnable GLB preview (plain three.js, client only). */
export const ModelView = dynamic(() => import("@/components/studio/glb-view").then((m) => m.GlbView), {
  ssr: false,
  loading: () => <div className="checker aspect-square animate-pulse rounded-lg" />,
});
