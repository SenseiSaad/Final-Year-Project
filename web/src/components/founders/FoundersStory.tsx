"use client";

/* eslint-disable @next/next/no-img-element */
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowDown } from "lucide-react";
import { useRef, useState, type CSSProperties } from "react";

import { cn } from "@/lib/cn";
import { founders, ownership, type Founder } from "@/lib/founders";

gsap.registerPlugin(useGSAP, ScrollTrigger);

const byId = Object.fromEntries(founders.map((f) => [f.id, f])) as Record<string, Founder>;

/* The stage swap only runs where it has room and motion is welcome. Keep in step with the `motion-safe:md:` classes. */
const STAGE_QUERY = "(prefers-reduced-motion: no-preference) and (min-width: 768px)";

/*
  The founders page, told while you scroll:
  1. a large title,
  2. one stage that stays in place while the founders change inside it: the name rises out, the next photo
     uncovers over the last one in the same frame, and the next name and details come in,
  3. a six-sided shape opens over the last founder into "Who owns what",
  4. a list of the product's parts; hovering a row shows its owner's photo next to the pointer.
  On small screens and for reduced motion the founders are three plain blocks, one under the other.
*/
export function FoundersStory() {
  const root = useRef<HTMLDivElement>(null);
  const cursor = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<string | null>(null);
  const steps = founders.length - 1;

  useGSAP(
    () => {
      const mm = gsap.matchMedia();

      mm.add("(prefers-reduced-motion: no-preference)", () => {
        // 1. Title lines rise out of their masks, the rest fades in after them
        gsap.from("[data-intro-line]", { yPercent: 110, duration: 1.1, ease: "power4.out", stagger: 0.09 });
        gsap.from("[data-intro-fade]", { opacity: 0, y: 16, duration: 0.7, delay: 0.45, stagger: 0.08, ease: "power3.out" });

        // 3. The shape opens from a narrow six-sided wedge to the full screen, then the title steps back
        gsap
          .timeline({
            scrollTrigger: { trigger: "[data-wipe]", start: "top top+=64", end: () => `+=${window.innerHeight * 0.9}`, scrub: 0.5 },
          })
          .fromTo(
            "[data-wipe-shape]",
            { clipPath: "polygon(47% 34%, 53% 34%, 58% 50%, 53% 66%, 47% 66%, 42% 50%)" },
            { clipPath: "polygon(0% 0%, 100% 0%, 100% 50%, 100% 100%, 0% 100%, 0% 50%)", ease: "power1.inOut" },
          )
          .from("[data-wipe-title]", { scale: 0.55, ease: "power1.out" }, 0);
        gsap.to("[data-wipe-title]", {
          opacity: 0.14,
          ease: "none",
          scrollTrigger: { trigger: "[data-own-list]", start: "top bottom", end: "top 40%", scrub: true },
        });

        // 4. Rows slide in as they enter
        gsap.from("[data-own-row]", {
          opacity: 0,
          y: 24,
          ease: "power3.out",
          duration: 0.6,
          stagger: 0.05,
          scrollTrigger: { trigger: "[data-own-list]", start: "top 70%" },
        });
      });

      // 2. The stage: founders replace one another in place
      mm.add(STAGE_QUERY, () => {
        const layers = gsap.utils.toArray<HTMLElement>("[data-layer]");
        const parts = (layer: HTMLElement) => ({
          lines: layer.querySelectorAll("[data-name-line]"),
          photo: layer.querySelector("[data-photo]"),
          img: layer.querySelector("[data-photo] img"),
          fades: layer.querySelectorAll("[data-panel-fade]"),
        });

        // Everyone after the first waits out of sight
        layers.slice(1).forEach((layer) => {
          const p = parts(layer);
          gsap.set(p.lines, { yPercent: 130 });
          gsap.set(p.photo, { clipPath: "inset(100% 0% 0% 0%)" });
          gsap.set(p.fades, { opacity: 0, y: 16 });
        });

        // The first founder arrives as the stage scrolls up into view
        const first = parts(layers[0]);
        gsap
          .timeline({ scrollTrigger: { trigger: "[data-stage]", start: "top 90%", end: "top 25%", scrub: 0.6 } })
          .from(first.lines, { yPercent: 130, stagger: 0.12, ease: "none" })
          .fromTo(first.photo, { clipPath: "inset(100% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", ease: "none" }, 0.1)
          .from(first.img, { scale: 1.2, ease: "none" }, 0.1)
          .from(first.fades, { opacity: 0, y: 16, stagger: 0.06, ease: "none" }, 0.2);

        // Then each scroll of one screen swaps to the next founder
        const swap = gsap.timeline({
          scrollTrigger: { trigger: "[data-track]", start: "top top+=64", end: () => `+=${steps * window.innerHeight}`, scrub: 0.6 },
        });
        for (let i = 0; i < steps; i++) {
          const out = parts(layers[i]);
          const next = parts(layers[i + 1]);
          swap
            .to(out.lines, { yPercent: -130, stagger: 0.06, duration: 0.4, ease: "power2.in" }, i + 0.1)
            .to(out.fades, { opacity: 0, y: -16, stagger: 0.03, duration: 0.3, ease: "power2.in" }, i + 0.1)
            .to(next.photo, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.5, ease: "power2.inOut" }, i + 0.25)
            .fromTo(next.img, { scale: 1.2 }, { scale: 1, duration: 0.6, ease: "power2.out" }, i + 0.25)
            .to(next.lines, { yPercent: 0, stagger: 0.06, duration: 0.4, ease: "power2.out" }, i + 0.45)
            .to(next.fades, { opacity: 1, y: 0, stagger: 0.03, duration: 0.3, ease: "power2.out" }, i + 0.55);
        }
      });

      // Small screens: each founder block comes in on its own as it scrolls into view
      mm.add("(prefers-reduced-motion: no-preference) and (max-width: 767px)", () => {
        gsap.utils.toArray<HTMLElement>("[data-layer]").forEach((layer) => {
          gsap
            .timeline({ scrollTrigger: { trigger: layer, start: "top 85%", end: "top 35%", scrub: 0.6 } })
            .from(layer.querySelectorAll("[data-name-line]"), { yPercent: 130, stagger: 0.12, ease: "none" })
            .fromTo(layer.querySelector("[data-photo]"), { clipPath: "inset(100% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", ease: "none" }, 0.1)
            .from(layer.querySelectorAll("[data-panel-fade]"), { opacity: 0, y: 16, stagger: 0.06, ease: "none" }, 0.2);
        });
      });

      // The photo that follows the pointer over the list (mouse and trackpad only)
      mm.add("(prefers-reduced-motion: no-preference) and (pointer: fine)", () => {
        const el = cursor.current;
        const list = root.current?.querySelector<HTMLElement>("[data-own-list]");
        if (!el || !list) return;
        gsap.set(el, { xPercent: -50, yPercent: -50, scale: 0, opacity: 0 });
        const x = gsap.quickTo(el, "x", { duration: 0.45, ease: "power3.out" });
        const y = gsap.quickTo(el, "y", { duration: 0.45, ease: "power3.out" });
        const move = (e: PointerEvent) => {
          x(e.clientX);
          y(e.clientY);
        };
        const enter = (e: PointerEvent) => {
          gsap.set(el, { x: e.clientX, y: e.clientY });
          gsap.to(el, { scale: 1, opacity: 1, duration: 0.35, ease: "power3.out" });
        };
        const leave = () => {
          gsap.to(el, { scale: 0, opacity: 0, duration: 0.3, ease: "power3.in" });
          setActive(null);
        };
        list.addEventListener("pointermove", move);
        list.addEventListener("pointerenter", enter);
        list.addEventListener("pointerleave", leave);
        return () => {
          list.removeEventListener("pointermove", move);
          list.removeEventListener("pointerenter", enter);
          list.removeEventListener("pointerleave", leave);
        };
      });

      return () => mm.revert();
    },
    { scope: root },
  );

  return (
    <div ref={root}>
      {/* 1. Title */}
      <header className="container-page flex min-h-[calc(100svh-4rem)] flex-col justify-between gap-12 pb-12 pt-16 md:pt-20">
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-start">
          <h1 className="display text-[clamp(64px,13vw,208px)] leading-[0.92]">
            <span className="block overflow-hidden pb-[0.06em]">
              <span data-intro-line className="block">
                Meet the
              </span>
            </span>
            <span className="block overflow-hidden pb-[0.06em]">
              <span data-intro-line className="block">
                founders
              </span>
            </span>
          </h1>
          <p data-intro-fade className="max-w-[320px] text-[15px] leading-[24px] text-ink-2 lg:pt-6">
            Three people building one thing: private document answers that a company can check, not just trust. Every
            part of DocuTrust has one of us answering for it.
          </p>
        </div>
        <div className="flex items-end justify-between gap-8">
          <p data-intro-fade className="max-w-[36rem] font-serif text-[24px] leading-[1.3] md:text-[32px]">
            The people behind the answers, the audit log and every rule about who may read what.
          </p>
          <ArrowDown data-intro-fade aria-hidden="true" strokeWidth={1.5} className="size-12 shrink-0 md:size-16" />
        </div>
      </header>

      <div data-track className="relative">
        {/* 2. The stage: stays in place while the founders change inside it */}
        <div
          data-stage
          className="relative z-0 border-t border-line bg-bg motion-safe:md:sticky motion-safe:md:top-16 motion-safe:md:h-[calc(100svh-4rem)] motion-safe:md:min-h-[520px] motion-safe:md:overflow-hidden"
        >
          {founders.map((person, i) => {
            const [first, ...rest] = person.name.split(" ");
            return (
              <section
                key={person.id}
                data-layer
                aria-labelledby={`founder-${person.id}`}
                className="border-t border-line first:border-t-0 motion-safe:md:absolute motion-safe:md:inset-0 motion-safe:md:border-t-0"
              >
                <div className="container-page grid h-full content-center gap-8 py-12 md:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] md:items-center md:gap-12">
                  <div className="min-w-0">
                    <p data-panel-fade className="font-mono text-[13px] tabular-nums text-ink-3">
                      {String(i + 1).padStart(2, "0")} / {String(founders.length).padStart(2, "0")}
                    </p>
                    <h2 id={`founder-${person.id}`} className="display mt-4 text-[clamp(56px,9.5vw,152px)] leading-[0.92]">
                      <span className="block overflow-hidden pb-[0.06em]">
                        <span data-name-line className="block">
                          {first}
                        </span>
                      </span>
                      {rest.length > 0 && (
                        <span className="block overflow-hidden pb-[0.06em]">
                          <span data-name-line className="block">
                            {rest.join(" ")}
                          </span>
                        </span>
                      )}
                    </h2>
                    <p data-panel-fade className="mt-6 max-w-[34rem] text-[16px] leading-[26px] text-ink-2">
                      {person.focus}
                    </p>
                  </div>
                  <div className="min-w-0">
                    {/* Same height for every role, so each photo lands in exactly the same frame */}
                    <p data-panel-fade className="font-serif text-[24px] leading-[1.25] md:flex md:min-h-[70px] md:items-end md:text-[28px]">
                      {person.role}
                    </p>
                    <div
                      data-photo
                      className="mt-4 aspect-[4/5] w-full max-w-[280px] overflow-hidden rounded-[16px] bg-raised md:h-[min(40svh,360px)] md:w-auto md:max-w-none"
                    >
                      {person.photo && (
                        <img
                          src={`/founders/${person.photo}`}
                          alt={`Portrait of ${person.name}`}
                          width={600}
                          height={750}
                          className="size-full object-cover"
                        />
                      )}
                    </div>
                    {person.bio && (
                      <p data-panel-fade className="mt-4 max-w-[26rem] text-[14px] leading-[22px] text-ink-2">
                        {person.bio}
                      </p>
                    )}
                  </div>
                </div>
              </section>
            );
          })}
        </div>

        {/* Scroll room while the founders change (one screen per change) */}
        <div
          aria-hidden="true"
          className="hidden motion-safe:md:block"
          style={{ height: `${steps * 100}svh` } as CSSProperties}
        />

        {/* 3 and 4. The shape opens over the last founder into "Who owns what", then the list scrolls over the title */}
        <section data-wipe aria-labelledby="own-title" className="relative z-10">
          <div className="sticky top-16 h-[calc(100svh-4rem)] overflow-hidden">
            <div data-wipe-shape className="absolute inset-0 grid place-items-center bg-ink text-on-ink">
              <h2 id="own-title" data-wipe-title className="display text-center text-[clamp(64px,14vw,224px)] leading-[0.9]">
                Who owns
                <br />
                what
              </h2>
            </div>
          </div>
          {/* Scroll room while the shape opens */}
          <div aria-hidden="true" className="h-[90svh] motion-reduce:h-0" />
          <div className="relative pb-32 text-on-ink">
            <ol data-own-list className="container-page">
              {ownership.map((row, i) => {
                const owner = byId[row.owner];
                return (
                  <li
                    key={row.area}
                    data-own-row
                    onPointerEnter={() => setActive(row.owner)}
                    className={cn(
                      "grid grid-cols-[40px_minmax(0,1fr)] items-baseline gap-x-4 gap-y-1 border-b border-on-ink/20 py-4 transition-colors duration-150 sm:grid-cols-[56px_minmax(0,1fr)_auto]",
                      active && active !== row.owner ? "text-on-ink/45" : "text-on-ink",
                    )}
                  >
                    <span className="font-mono text-[13px] tabular-nums opacity-70">{String(i + 1).padStart(2, "0")}</span>
                    <span className="font-serif text-[24px] leading-[1.2] md:text-[32px]">{row.area}</span>
                    <span className="col-start-2 text-[14px] opacity-70 sm:col-start-3 sm:text-right">
                      {owner.name}
                      <span className="hidden md:inline">, {owner.role.toLowerCase()}</span>
                    </span>
                  </li>
                );
              })}
            </ol>
          </div>
        </section>
      </div>

      {/* The photo that follows the pointer over the list */}
      <div
        ref={cursor}
        aria-hidden="true"
        className="pointer-events-none fixed left-0 top-0 z-50 hidden aspect-[4/5] w-40 overflow-hidden rounded-[16px] opacity-0 [@media(pointer:fine)]:block"
      >
        {founders.map((person) =>
          person.photo ? (
            <img
              key={person.id}
              src={`/founders/${person.photo}`}
              alt=""
              className={cn(
                "absolute inset-0 size-full object-cover transition-opacity duration-300",
                active === person.id ? "opacity-100" : "opacity-0",
              )}
            />
          ) : null,
        )}
      </div>
    </div>
  );
}
