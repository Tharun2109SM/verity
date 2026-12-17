"use client";
import type Lenis from "lenis";
import { useEffect, useLayoutEffect } from "react";
import { usePathname } from "next/navigation";

let current: Lenis | undefined;
export function jump(target: HTMLElement | null, focus = true) {
  if (!target) return;
  const offset =
    (document.querySelector(".lab-head")?.getBoundingClientRect().height ?? 0) +
    14;
  if (focus) target.focus({ preventScroll: true });
  const rect = target.getBoundingClientRect();
  if (rect.top >= offset && rect.bottom <= window.innerHeight) return;
  // Lenis already subtracts the root scroll-padding when given an element.
  if (current && !current.isStopped)
    current.scrollTo(window.scrollY + rect.top - offset);
  else
    window.scrollTo({
      top: window.scrollY + rect.top - offset,
      behavior: "instant",
    });
}

export function ScrollController() {
  const path = usePathname();
  // Drop inertia from a previous route without overriding the router's history position.
  useLayoutEffect(() => {
    current?.reset();
  }, [path]);

  useEffect(() => {
    const media = matchMedia("(prefers-reduced-motion: reduce)");
    let generation = 0;
    const modal = () => {
      const blocked = !!document.querySelector(
        'dialog[open], [role="dialog"][data-state="open"],[role="alertdialog"][aria-modal="true"]',
      );
      if (!current || blocked === current.isStopped) return;
      if (blocked) current.stop();
      else current.start();
    };
    const observer = new MutationObserver(modal);
    const destroy = () => {
      generation++;
      observer.disconnect();
      current?.destroy();
      current = undefined;
    };
    const configure = async () => {
      destroy();
      if (media.matches) return;
      const id = generation;
      try {
        const { default: Lenis } = await import("lenis");
        if (id !== generation) return;
        current = new Lenis({
          autoRaf: true,
          smoothWheel: true,
          syncTouch: false,
          lerp: 0.11,
          wheelMultiplier: 1,
          anchors: false,
          prevent: (node) =>
            node.matches(
              'textarea,select,dialog,[role="dialog"],pre,.tableframe,.pdfscroll,.matrix-scroll,.vscroll',
            ),
        });
        observer.observe(document.body, {
          childList: true,
          subtree: true,
          attributes: true,
          attributeFilter: ["open", "data-state", "aria-modal"],
        });
        modal();
      } catch {
        if (id === generation) destroy();
      }
    };
    media.addEventListener("change", configure);
    void configure();
    return () => {
      media.removeEventListener("change", configure);
      destroy();
    };
  }, []);
  return null;
}
