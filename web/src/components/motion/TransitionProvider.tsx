"use client";

import gsap from "gsap";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, type ReactNode } from "react";

import { Mark } from "@/components/site/Logo";
import { blobPath } from "@/components/theme/liquid";

import { smoothScrollToElement, smoothScrollToTop } from "./SmoothScroll";
import { useReducedMotion } from "./useReducedMotion";

/*
  Page transitions.
  - Same-page links glide to their section, and search results do the same.
  - A different page is revealed through a liquid hole growing from the link, using
    the same blob shape as the theme switch, with no logo.
  - Signing in to the workspace keeps the curtain with the mark, so the logo only
    appears when a session starts.
  With reduced motion every navigation is immediate.
*/

type GoOptions = { replace?: boolean; origin?: { x: number; y: number }; mark?: boolean };
type Transition = {
  go: (href: string, options?: GoOptions) => void;
  wave: (origin: { x: number; y: number } | undefined, action: () => void) => void;
};
const TransitionContext = createContext<Transition | null>(null);

export function useTransitionRouter() {
  const value = useContext(TransitionContext);
  if (!value) throw new Error("useTransitionRouter must be used inside TransitionProvider");
  return value;
}

const POINTS = 56;
const FROM = 112;
const TO = -16;

/* Region between a wavy top edge and a wavy bottom edge, in a 100 x 100 box */
function curtainPath(top: number, bottom: number, phase: number) {
  const span = FROM - TO;
  const wave = (edge: number, offset: number) => 8 * Math.sin(Math.PI * Math.min(1, Math.max(0, (FROM - edge) / span))) * Math.sin(offset);
  let d = "";
  for (let i = 0; i <= POINTS; i++) {
    const x = (i / POINTS) * 100;
    const y = top + wave(top, (x / 100) * Math.PI * 2.4 + phase);
    d += `${i === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)} `;
  }
  for (let i = POINTS; i >= 0; i--) {
    const x = (i / POINTS) * 100;
    const y = bottom + wave(bottom, (x / 100) * Math.PI * 2.1 + phase + 1.4);
    d += `L${x.toFixed(2)} ${y.toFixed(2)} `;
  }
  return `${d}Z`;
}

/* A full-screen sheet of ink with a blob-shaped hole cut out of it */
function inkWithHole(w: number, h: number, cx: number, cy: number, radius: number, wobble: number, phase: number) {
  return `M0 0H${w}V${h}H0Z${blobPath(cx, cy, radius, wobble, phase)}`;
}

function inWorkspace(path: string) {
  return path === "/workspace" || path.startsWith("/workspace/");
}

export function TransitionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const reduced = useReducedMotion();

  const curtainRoot = useRef<HTMLDivElement>(null);
  const curtainShape = useRef<SVGPathElement>(null);
  const curtainMark = useRef<HTMLDivElement>(null);
  const curtainState = useRef({ top: FROM, bottom: FROM + 8, phase: 0 });

  const liquidRoot = useRef<HTMLDivElement>(null);
  const liquidSvg = useRef<SVGSVGElement>(null);
  const liquidShape = useRef<SVGPathElement>(null);
  const liquidState = useRef({ w: 0, h: 0, cx: 0, cy: 0, r: 0, max: 1, phase: 0, closing: true });
  const liquidTarget = useRef<string | null>(null);
  const liquidCovered = useRef(false);
  const liquidArrived = useRef(false);
  const liquidRevealing = useRef(false);

  const busy = useRef(false);
  const mode = useRef<"curtain" | "liquid" | null>(null);
  const waiting = useRef(false);
  const failsafe = useRef<number | undefined>(undefined);
  const current = useRef(pathname);

  const drawCurtain = useCallback(() => {
    const s = curtainState.current;
    curtainShape.current?.setAttribute("d", curtainPath(s.top, s.bottom, s.phase));
  }, []);

  const revealCurtain = useCallback(() => {
    window.clearTimeout(failsafe.current);
    waiting.current = false;
    document.getElementById("main")?.focus({ preventScroll: true });
    gsap.to(curtainMark.current, { autoAlpha: 0, duration: 0.2 });
    gsap.to(curtainState.current, {
      bottom: TO,
      phase: "+=2.4",
      duration: 0.7,
      ease: "power3.inOut",
      onUpdate: drawCurtain,
      onComplete: () => {
        gsap.set(curtainRoot.current, { visibility: "hidden" });
        curtainState.current = { top: FROM, bottom: FROM + 8, phase: 0 };
        busy.current = false;
        mode.current = null;
      },
    });
  }, [drawCurtain]);

  const drawLiquid = useCallback(() => {
    const s = liquidState.current;
    const t = s.closing ? 1 - s.r / s.max : s.r / s.max;
    const wobble = 0.17 * Math.sin(Math.PI * Math.min(1, Math.max(0, t))) ** 1.2;
    liquidShape.current?.setAttribute("d", inkWithHole(s.w, s.h, s.cx, s.cy, s.r, wobble, s.phase));
  }, []);

  const revealLiquid = useCallback(() => {
    if (liquidRevealing.current) return;
    liquidRevealing.current = true;
    window.clearTimeout(failsafe.current);
    waiting.current = false;
    const s = liquidState.current;
    s.closing = false;
    gsap.to(s, {
      r: s.max,
      phase: "+=2.4",
      duration: 0.72,
      ease: "power3.inOut",
      onUpdate: drawLiquid,
      onComplete: () => {
        gsap.set(liquidRoot.current, { visibility: "hidden" });
        busy.current = false;
        mode.current = null;
        liquidRevealing.current = false;
        document.getElementById("main")?.focus({ preventScroll: true });
      },
    });
  }, [drawLiquid]);

  const reveal = useCallback(() => {
    if (mode.current === "liquid") revealLiquid();
    else revealCurtain();
  }, [revealCurtain, revealLiquid]);

  // A one-off wave for an in-place change (the language switch).
  const wave = useCallback(
    (origin: { x: number; y: number } | undefined, action: () => void) => {
      if (reduced || busy.current || !liquidRoot.current) {
        action();
        return;
      }
      const w = window.innerWidth;
      const h = window.innerHeight;
      const x = origin?.x ?? w / 2;
      const y = origin?.y ?? h / 2;
      const s = liquidState.current;
      s.w = w;
      s.h = h;
      s.cx = x;
      s.cy = y;
      s.max = Math.hypot(Math.max(x, w - x), Math.max(y, h - y)) * 1.14;
      s.r = s.max;
      s.phase = 0;
      s.closing = true;
      liquidSvg.current?.setAttribute("viewBox", `0 0 ${w} ${h}`);
      gsap.set(liquidRoot.current, { visibility: "visible" });
      drawLiquid();
      busy.current = true;
      gsap.to(s, {
        r: 0,
        phase: "+=2.4",
        duration: 0.4,
        ease: "power2.inOut",
        onUpdate: drawLiquid,
        onComplete: () => {
          action();
          requestAnimationFrame(() =>
            requestAnimationFrame(() => {
              s.closing = false;
              gsap.to(s, {
                r: s.max,
                phase: "+=2.4",
                duration: 0.7,
                ease: "power3.inOut",
                onUpdate: drawLiquid,
                onComplete: () => {
                  gsap.set(liquidRoot.current, { visibility: "hidden" });
                  busy.current = false;
                },
              });
            }),
          );
        },
      });
    },
    [drawLiquid, reduced],
  );

  // The route has changed underneath the transition: let it drain away
  useEffect(() => {
    current.current = pathname;
    if (waiting.current) {
      const frame = requestAnimationFrame(revealCurtain);
      return () => cancelAnimationFrame(frame);
    }
    if (mode.current === "liquid" && liquidTarget.current === pathname) {
      liquidArrived.current = true;
      if (liquidCovered.current) requestAnimationFrame(revealLiquid);
    }
  }, [pathname, revealCurtain, revealLiquid]);

  const push = useCallback(
    (href: string, options?: GoOptions) => {
      if (options?.replace) router.replace(href);
      else router.push(href);
    },
    [router],
  );

  // A link that stays on this page scrolls instead of navigating
  const goSamePage = useCallback((target: URL) => {
    if (target.hash) {
      const el = document.getElementById(decodeURIComponent(target.hash.slice(1)));
      if (!el) return false;
      smoothScrollToElement(el);
      history.pushState(null, "", `${target.pathname}${target.search}${target.hash}`);
      if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
      el.focus({ preventScroll: true });
      return true;
    }
    if (target.search && target.search !== window.location.search) return false;
    smoothScrollToTop();
    if (window.location.hash || window.location.search !== target.search) {
      history.pushState(null, "", `${target.pathname}${target.search}`);
    }
    return true;
  }, []);

  const startCurtain = useCallback(
    (href: string, options?: GoOptions) => {
      busy.current = true;
      mode.current = "curtain";
      curtainState.current = { top: FROM, bottom: FROM + 8, phase: 0 };
      gsap.set(curtainRoot.current, { visibility: "visible" });
      gsap.set(curtainMark.current, { autoAlpha: 0 });
      drawCurtain();
      gsap.to(curtainState.current, {
        top: TO,
        phase: "+=2.4",
        duration: 0.62,
        ease: "power3.inOut",
        onUpdate: drawCurtain,
        onComplete: () => {
          gsap.to(curtainMark.current, { autoAlpha: 1, duration: 0.18 });
          waiting.current = true;
          push(href, options);
          // If the next page never arrives, do not leave the screen covered
          failsafe.current = window.setTimeout(reveal, 3000);
        },
      });
    },
    [drawCurtain, push, reveal],
  );

  const startLiquid = useCallback(
    (href: string, targetPath: string, options?: GoOptions) => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      const x = options?.origin?.x ?? w / 2;
      const y = options?.origin?.y ?? h / 2;
      const s = liquidState.current;
      s.w = w;
      s.h = h;
      s.cx = x;
      s.cy = y;
      s.max = Math.hypot(Math.max(x, w - x), Math.max(y, h - y)) * 1.14;
      s.r = s.max;
      s.phase = 0;
      s.closing = true;
      liquidSvg.current?.setAttribute("viewBox", `0 0 ${w} ${h}`);
      gsap.set(liquidRoot.current, { visibility: "visible" });
      drawLiquid();

      busy.current = true;
      mode.current = "liquid";
      liquidTarget.current = targetPath;
      liquidCovered.current = false;
      liquidArrived.current = false;
      liquidRevealing.current = false;

      // Navigate in the click itself; the quick close of the ink hides the swap.
      push(href, options);
      failsafe.current = window.setTimeout(reveal, 3000);
      gsap.to(s, {
        r: 0,
        phase: "+=2.4",
        duration: 0.22,
        ease: "power2.inOut",
        onUpdate: drawLiquid,
        onComplete: () => {
          liquidCovered.current = true;
          if (liquidArrived.current) revealLiquid();
        },
      });
    },
    [drawLiquid, push, reveal, revealLiquid],
  );

  const go = useCallback<Transition["go"]>(
    (href, options) => {
      let target: URL;
      try {
        target = new URL(href, window.location.href);
      } catch {
        push(href, options);
        return;
      }
      if (target.origin !== window.location.origin) {
        push(href, options);
        return;
      }
      if (target.pathname === current.current) {
        if (!goSamePage(target)) push(href, options);
        return;
      }
      // Workspace tabs are one screen; switching between them should feel instant.
      if (inWorkspace(current.current) && inWorkspace(target.pathname)) {
        push(href, options);
        return;
      }
      if (reduced || busy.current) {
        push(href, options);
        return;
      }
      if (options?.mark) startCurtain(href, options);
      else startLiquid(href, target.pathname, options);
    },
    [goSamePage, push, reduced, startCurtain, startLiquid],
  );

  const value = useMemo(() => ({ go, wave }), [go, wave]);

  return (
    <TransitionContext.Provider value={value}>
      {children}
      <div ref={curtainRoot} data-transition-layer="mark" aria-hidden="true" className="pointer-events-none fixed inset-0 z-[90] invisible">
        <svg className="size-full" viewBox="0 0 100 100" preserveAspectRatio="none">
          <path ref={curtainShape} fill="var(--ink)" />
        </svg>
        <div ref={curtainMark} className="absolute inset-0 grid place-items-center text-bg invisible">
          <Mark className="size-12" tone="inverse" />
        </div>
      </div>
      <div ref={liquidRoot} data-transition-layer="liquid" aria-hidden="true" className="pointer-events-none fixed inset-0 z-[89] invisible">
        <svg ref={liquidSvg} className="size-full" viewBox="0 0 1 1" preserveAspectRatio="none">
          <path ref={liquidShape} fill="var(--ink)" fillRule="evenodd" />
        </svg>
      </div>
    </TransitionContext.Provider>
  );
}
