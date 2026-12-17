"use client";
import {
  Component,
  useState,
  useRef,
  useCallback,
  useEffect,
  type ReactNode,
} from "react";
import dynamic from "next/dynamic";
import { useReducedMotion } from "motion/react";
import { RotateCcw, RotateCw, Pause, Play } from "lucide-react";
import photo from "./reference-desktop.webp";
import mobile from "./reference-small.webp";
const Scene = dynamic(() => import("./Scene"), { ssr: false });
class Boundary extends Component<
  { children: ReactNode; fail: () => void },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  componentDidCatch() {
    this.props.fail();
  }
  render() {
    return this.state.error ? null : this.props.children;
  }
}
export function Rig({ active }: { active: boolean }) {
  const host = useRef<HTMLDivElement>(null),
    p = useRef(0);
  const [state, set] = useState<"photo" | "starting" | "ready" | "failed">(
      "photo",
    ),
    [low, setLow] = useState(false),
    [off, setOff] = useState(false),
    [stop, setStop] = useState(false),
    [angle, turn] = useState(0);
  const reduced = useReducedMotion() ?? true;
  const ready = useCallback(
      () => set((s) => (s === "failed" ? s : "ready")),
      [],
    ),
    fail = useCallback(() => set("failed"), []);
  useEffect(() => {
    const node = host.current;
    if (!node) return;
    try {
      const test = document.createElement("canvas").getContext("webgl2");
      if (!test) {
        fail();
        return;
      }
      test.getExtension("WEBGL_lose_context")?.loseContext();
    } catch {
      fail();
      return;
    }
    setLow(innerWidth < 960);
    let alive = true;
    let idle: number | undefined;
    function start() {
      if (!alive) return;
      if (window.requestIdleCallback)
        idle = window.requestIdleCallback(
          () => {
            if (alive) set("starting");
          },
          { timeout: 700 },
        );
      else set("starting");
    }
    const img = node.querySelector("img");
    if (img) img.decode().then(start, start);
    else start();
    const watch = () =>
      setOff(
        document.hidden ||
          node.getBoundingClientRect().bottom < 0 ||
          node.getBoundingClientRect().top > innerHeight,
      );
    const io = new IntersectionObserver(watch);
    io.observe(node);
    document.addEventListener("visibilitychange", watch);
    return () => {
      alive = false;
      if (idle !== undefined) window.cancelIdleCallback(idle);
      io.disconnect();
      document.removeEventListener("visibilitychange", watch);
    };
  }, [fail]);
  useEffect(() => {
    if (reduced || state !== "ready") return;
    let alive = true,
      kill: (() => void) | undefined;
    Promise.all([import("gsap"), import("gsap/ScrollTrigger")])
      .then(([{ gsap }, { ScrollTrigger }]) => {
        if (!alive || !host.current) return;
        gsap.registerPlugin(ScrollTrigger);
        const t = gsap.to(p, {
          current: 1,
          ease: "none",
          scrollTrigger: {
            trigger: host.current.closest("section"),
            start: "top top",
            end: "bottom 24%",
            scrub: 0.6,
          },
        });
        kill = () => {
          t.scrollTrigger?.kill();
          t.kill();
        };
      })
      .catch(() => {
        p.current = 0;
      });
    return () => {
      alive = false;
      kill?.();
      p.current = 0;
    };
  }, [reduced, state]);
  return (
    <div className="st-rig" ref={host} data-scene={state}>
      <div
        className="st-visual"
        role="img"
        aria-label="A brass optical scanner examines a document on a blue conveyor beside a glass archive and a separate red inspection tray."
      >
        <picture className="st-photo">
          <source media="(max-width: 700px)" srcSet={mobile.src} />
          <img
            alt=""
            fetchPriority="high"
            src={photo.src}
            width={photo.width}
            height={photo.height}
          />
        </picture>
        {(state === "starting" || state === "ready") && (
          <div className="st-canvas">
            <Boundary fail={fail}>
              <Scene
                active={active}
                onReady={ready}
                onFail={fail}
                paused={off}
                angle={angle}
                reduced={reduced || stop}
                low={low}
                progress={p}
              />
            </Boundary>
          </div>
        )}
      </div>
      <div className="st-figure">
        <span className="st-tech">
          <span>Fig. 01</span> Optical verification rig
        </span>
        {state === "ready" && (
          <div>
            <button
              aria-label="Rotate left"
              onClick={() => turn((n) => n - 0.35)}
            >
              <RotateCcw size={15} />
            </button>
            <button
              aria-label="Rotate right"
              onClick={() => turn((n) => n + 0.35)}
            >
              <RotateCw size={15} />
            </button>
            {!reduced && (
              <button
                aria-label={stop ? "Resume scanner" : "Pause scanner"}
                onClick={() => setStop(!stop)}
              >
                {stop ? <Play size={14} /> : <Pause size={14} />}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
