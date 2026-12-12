import { useEffect, useState } from "react";

/**
 * Observe `[data-reveal]` descendants inside `containerRef` and toggle
 * `data-revealed="true"` smoothly as they enter the viewport.
 */
export function useScrollReveal(containerRef, deps = []) {
  useEffect(() => {
    const root = containerRef.current;
    if (!root) return undefined;

    const elements = Array.from(root.querySelectorAll("[data-reveal]"));
    if (elements.length === 0) return undefined;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    if (prefersReduced || typeof IntersectionObserver === "undefined") {
      for (const el of elements) {
        el.setAttribute("data-revealed", "true");
      }
      return undefined;
    }

    const revealIfVisible = () => {
      const vh = window.innerHeight || 900;
      for (const el of elements) {
        if (el.getAttribute("data-revealed") === "true") continue;
        const rect = el.getBoundingClientRect();
        if (rect.top <= vh * 0.96) {
          el.setAttribute("data-revealed", "true");
        }
      }
    };

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting || entry.boundingClientRect.top <= (window.innerHeight || 900)) {
            entry.target.setAttribute("data-revealed", "true");
            observer.unobserve(entry.target);
          }
        }
      },
      {
        threshold: 0.08,
        rootMargin: "0px 0px -36px 0px",
      }
    );

    for (const el of elements) {
      observer.observe(el);
    }
    revealIfVisible();

    return () => observer.disconnect();
  }, deps);
}

/**
 * Track scroll progress (`--scroll-progress`), parallax offset (`--parallax-y`),
 * and sticky header activation cleanly using requestAnimationFrame.
 */
export function useScrollMetrics(containerRef, enabled = true) {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    if (!enabled) return undefined;
    const node = containerRef.current;
    if (!node) return undefined;

    const prefersReduced =
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    let rafId = 0;

    const update = () => {
      rafId = 0;
      const y = window.scrollY || 0;
      const maxScroll = Math.max(
        1,
        document.documentElement.scrollHeight - window.innerHeight
      );
      const progress = Math.min(1, Math.max(0, y / maxScroll));
      node.style.setProperty("--scroll-progress", progress.toFixed(4));
      node.style.setProperty(
        "--parallax-y",
        prefersReduced ? "0px" : `${Math.min(48, y * 0.12).toFixed(1)}px`
      );
      setScrolled(y > 20);
    };

    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [enabled]);

  return scrolled;
}

