"use client";

import { useTheme } from "next-themes";
import { useCallback, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";

const subscribe = () => () => {};

const DURATION = 1050;
const EASING = "cubic-bezier(0.76, 0, 0.24, 1)";

/*
  The eclipse: a viewport-sized layer drawn only in the new snapshot. Its background is two light rings and a flare,
  centred on the button. Their radii are registered custom properties (see globals.css), so they animate smoothly and
  the rings track the edge of the circle that reveals the new theme.
*/
function waveLayer(x: number, y: number) {
  const layer = document.createElement("div");
  layer.setAttribute("aria-hidden", "true");
  layer.className = "theme-wave";
  layer.style.setProperty("--wave-x", `${x}px`);
  layer.style.setProperty("--wave-y", `${y}px`);
  return layer;
}

/* Theme state plus a toggle that opens the new theme as an eclipse from a point on screen */
export function useLiquidTheme() {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(subscribe, () => true, () => false);
  const dark = mounted ? resolvedTheme === "dark" : true;
  const next = dark ? "light" : "dark";

  const toggle = useCallback(
    (origin?: { x: number; y: number }) => {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!document.startViewTransition || reduce) {
        setTheme(next);
        return;
      }
      const x = origin?.x ?? innerWidth / 2;
      const y = origin?.y ?? innerHeight / 2;
      const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) * 1.04;
      const layer = waveLayer(x, y);

      const transition = document.startViewTransition(() => {
        flushSync(() => setTheme(next));
        document.body.append(layer);
      });

      transition.ready
        .then(() => {
          const root = document.documentElement;
          const timing = { duration: DURATION, easing: EASING, fill: "forwards" as const };
          root.animate(
            { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
            { ...timing, pseudoElement: "::view-transition-new(root)" },
          );
          root.animate(
            { filter: ["brightness(1) saturate(1)", "brightness(0.42) saturate(0.6)"] },
            { ...timing, pseudoElement: "::view-transition-old(root)" },
          );
          // The rings live inside the new snapshot, which stays live while the transition runs
          layer.animate({ "--wave-r": ["0px", `${radius}px`] }, timing);
          layer.animate({ "--wave-r2": ["0px", `${radius * 0.97}px`] }, { ...timing, delay: 110 });
          layer.animate({ "--wave-flare": ["0px", "260px", "0px"] }, { duration: 760, easing: "cubic-bezier(0.22, 1, 0.36, 1)" });
          layer.animate({ opacity: [1, 1, 0] }, { duration: DURATION + 110, easing: "linear", fill: "forwards" });
        })
        .catch(() => undefined);

      transition.finished.finally(() => layer.remove());
    },
    [next, setTheme],
  );

  return { dark, next, toggle };
}
