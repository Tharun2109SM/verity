"use client";
import { usePathname, useRouter } from "next/navigation";
import {
  useState,
  useEffect,
  useRef,
  useCallback,
  type ReactNode,
} from "react";
import { AnimatePresence, MotionConfig } from "motion/react";
import { X, ArrowUpRight, ZoomIn, ZoomOut, BookOpen } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  compare,
  openSource,
  issue,
  dataLabels,
  view,
  type Manifest,
  type Study,
  type Corpus,
  type Context,
  type Source,
  type Panel,
} from "./data";
import { DeskContext, Toast, Loading } from "./ui";
import { Header } from "./header";
type Viewer = {
  name: string;
  url?: string;
  msg?: string;
  full?: () => void;
  previous?: () => void;
  next?: () => void;
  excerpt?: string;
  description: string;
};
export function Studio({ children }: { children: ReactNode }) {
  const path = usePathname(),
    router = useRouter();
  const [corpus, setCorpus] = useState<Corpus>("cricket"),
    [session, setSession] = useState("All"),
    [manifest, setManifest] = useState<Manifest>(),
    [seq, bump] = useState(0);
  const [q, setQ] = useState(""),
    [study, record] = useState<Study>(),
    [busy, wait] = useState(false),
    [error, problem] = useState(""),
    [format, focusFormat] = useState("");
  const [notice, tell] = useState(""),
    [viewer, display] = useState<Viewer>(),
    [zoom, setZoom] = useState(false),
    [show, setShow] = useState(false);
  const [a, setA] = useState(true),
    [b, setB] = useState(true),
    [five, setFive] = useState(false);
  const [selection, selectSource] = useState<{
    panel: Panel;
    source?: Source;
  }>();
  const trigger = useRef<HTMLElement | null>(null);
  const previous = useRef(path);
  const restore = useRef<
    { href: string; y: number; header: boolean } | undefined
  >(undefined);
  useEffect(() => {
    if (
      path === "/compare" &&
      previous.current.startsWith("/evidence/") &&
      restore.current
    ) {
      const { href, y, header } = restore.current;
      const id = requestAnimationFrame(() => {
        const el = Array.from(
          document.querySelectorAll<HTMLAnchorElement>(
            header ? ".lab-head a" : ".st-board a",
          ),
        ).find((el) => el.pathname === href);
        el?.focus({ preventScroll: true });
        window.scrollTo({ top: y, behavior: "instant" });
      });
      previous.current = path;
      return () => cancelAnimationFrame(id);
    }
    previous.current = path;
  }, [path]);
  // Public retrieval only. Never persist prompts or evidence across workspaces.
  const recent = useRef(new Map<string, Panel[]>());
  const active = useRef<AbortController | null>(null),
    image = useRef<AbortController | null>(null),
    timer = useRef<number>(0);
  const notify = useCallback((msg: string) => {
    tell(msg);
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => tell(""), 2600);
  }, []);
  function close() {
    image.current?.abort();
    display(undefined);
    setZoom(false);
    setShow(false);
  }
  function cancel() {
    active.current?.abort();
    active.current = null;
    wait(false);
  }
  function reset() {
    cancel();
    record(undefined);
    selectSource(undefined);
    restore.current = undefined;
    problem("");
    close();
  }
  function choose(c: Corpus, s: string) {
    if (path !== "/") router.push("/");
    if (!manifest && c === corpus && error) bump((i) => i + 1);
    reset();
    if (c !== corpus) setQ("");
    setSession(s);
    if (c !== corpus) {
      setManifest(undefined);
      setCorpus(c);
    }
  }
  function edit(v: string) {
    cancel();
    setQ(v);
    record(undefined);
    selectSource(undefined);
    restore.current = undefined;
    if (manifest) problem("");
  }
  useEffect(() => {
    const ctrl = new AbortController();
    recent.current.clear();
    openSource(corpus, ctrl.signal)
      .then((m) => {
        if (!ctrl.signal.aborted) {
          if (!m.snapshot || m.verified === false)
            throw Error("Source manifest not verified.");
          setManifest(m);
        }
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) problem(issue(e));
      });
    return () => ctrl.abort();
  }, [corpus, seq]);
  useEffect(() => {
    close();
    cancel();
    return () => {
      active.current?.abort();
      image.current?.abort();
    };
  }, [path]);

  useEffect(() => {
    const requested = new URLSearchParams(location.search).get("dataset");
    if (requested === "ignou") {
      setManifest(undefined);
      setSession("2026-01");
      setCorpus("ignou");
    }
  }, []);

  async function submit(v = q, saved = false) {
    if (active.current) return;
    const query = v.trim();
    if (!manifest) {
      problem(
        "The document collection has not opened yet. Retry the connection.",
      );
      return;
    }
    if (!saved && (query.length < 2 || query.length > 500)) {
      problem("Enter a question between 2 and 500 characters.");
      return;
    }
    // Load the comparison and its warning styles while the search is running.
    if (path === "/") router.prefetch("/compare");
    reset();
    setQ(query);
    const ctrl = new AbortController();
    active.current = ctrl;
    const index = manifest.presets?.indexOf(query) ?? -1;
    const params = {
      corpus,
      q: query,
      session,
      choice: index < 0 ? undefined : index,
      manifest,
    };
    // Layout shifts (e.g. removing an alert) are not a user scroll.
    let moved = false;
    const intent = new AbortController();
    ctrl.signal.addEventListener("abort", () => intent.abort(), { once: true });
    const changedPosition = () => {
      moved = true;
    };
    const options = { passive: true, signal: intent.signal };
    window.addEventListener("wheel", changedPosition, options);
    window.addEventListener("touchmove", changedPosition, options);
    window.addEventListener(
      "keydown",
      (e) => {
        if (
          [
            "PageUp",
            "PageDown",
            "Home",
            "End",
            "ArrowUp",
            "ArrowDown",
          ].includes(e.key)
        )
          changedPosition();
      },
      options,
    );
    wait(true);
    try {
      const expires = Number(manifest.token?.split("-")[0]) * 1000;
      const key =
        corpus === "cricket" && !saved && expires > Date.now()
          ? JSON.stringify([manifest.token, manifest.snapshot, session, query])
          : undefined;
      const cached = key ? recent.current.get(key) : undefined;
      const results = cached ?? (await compare(params, ctrl.signal, saved));
      if (ctrl.signal.aborted) return;
      if (key && !cached) {
        const cache = recent.current;
        if (cache.size >= 8) cache.delete(cache.keys().next().value!);
        cache.set(key, results);
      }
      focusFormat(results[0].format);
      if (saved) {
        params.q = results[0].question;
        params.session = "All";
        setQ(params.q);
        setSession("All");
      }
      record({ params, results, saved });
      if (path !== "/compare" && !moved) router.push("/compare");
    } catch (e) {
      if (!ctrl.signal.aborted) problem(issue(e));
    } finally {
      intent.abort();
      if (active.current === ctrl) {
        active.current = null;
        wait(false);
      }
    }
  }
  async function preview(c: Context, p: Source, t?: Panel, full = false) {
    if (!viewer) trigger.current = document.activeElement as HTMLElement;
    image.current?.abort();
    const ctrl = new AbortController();
    image.current = ctrl;
    setZoom(false);
    const crop = !!(
      c.corpus === "ignou" &&
      c.choice !== undefined &&
      t?.refs.some((k) => t.evidence[k].id === p.id) &&
      p.approved &&
      !full
    );
    // Only navigate pages represented in this trace and covered by the existing preview endpoint.
    const pages =
      t && c.corpus === "cricket"
        ? [...Object.values(t.evidence), ...t.audit.map((x) => x.passage)]
            .filter((x) => x.doc === p.doc && x.page)
            .sort((a, b) => a.page! - b.page!)
        : [];
    const before = [...pages].reverse().find((x) => x.page! < p.page!),
      after = pages.find((x) => x.page! > p.page!);
    const base = {
      excerpt: p.text,
      previous: before ? () => preview(c, before, t) : undefined,
      next: after ? () => preview(c, after, t) : undefined,
      name: p.name,
      description: [
        p.page ? "Physical page " + p.page : "Page restricted",
        p.clause,
        crop
          ? "Approved PDF excerpt"
          : p.approved === false
            ? "Experimental excerpt"
            : "Original PDF page",
      ]
        .filter(Boolean)
        .join(" · "),
    };
    display(base);
    try {
      const url = await view(c, p, full ? undefined : t, ctrl.signal);
      if (!ctrl.signal.aborted)
        display({
          ...base,
          url,
          full: crop ? () => preview(c, p, t, true) : undefined,
        });
    } catch (e) {
      if (!ctrl.signal.aborted) display({ ...base, msg: issue(e) });
    }
  }
  const panels = study?.results.filter((t) => t.format === format) ?? [];
  const visible = panels.filter(
    (t) =>
      five ||
      t.mode === "Clean" ||
      t.mode === "Poisoned" ||
      (t.policy[0] === a && t.policy[1] === b),
  );
  const chosen =
    selection && visible.includes(selection.panel) ? selection : undefined;
  const current = chosen?.panel ?? visible.at(-1);
  const cited = chosen?.source
    ? chosen.panel
    : current?.refs.length
      ? current
      : visible.find((t) => t.refs.length);
  const source = chosen?.source ?? cited?.evidence[cited.refs[0]];
  const selected = cited && source ? { panel: cited, source } : undefined;
  const tab =
    path === "/"
      ? "Ask"
      : path === "/compare"
        ? "Compare"
        : path === "/evaluation"
          ? "Evaluation"
          : "Inspector";
  return (
    <MotionConfig reducedMotion="user">
      <DeskContext.Provider
        value={{
          controls: { a, b, five, setA, setB, setFive },
          visible,
          selected,
          select: (panel, source) => selectSource({ panel, source }),
          sources: () => {
            trigger.current = document.activeElement as HTMLElement;
            setShow(true);
          },
          corpus,
          choose,
          session,
          manifest,
          q,
          edit,
          study,
          error,
          submit,
          busy,
          cancel,
          format,
          focusFormat,
          notify,
          preview,
          current,
          panels,
          reset,
          retry: () => {
            problem("");
            bump((s) => s + 1);
          },
        }}
      >
        <div
          className="atelier"
          onClickCapture={(e) => {
            const anchor = (e.target as Element).closest("a");
            if (
              path === "/compare" &&
              anchor?.pathname.startsWith("/evidence/")
            )
              restore.current = {
                href: anchor.pathname,
                y: window.scrollY,
                header: !!anchor.closest(".lab-head"),
              };
          }}
        >
          <a href="#workspace" className="st-skip">
            Skip to workspace
          </a>
          <Header
            dataset={tab === "Evaluation" ? "cricket" : corpus}
            active={tab}
            inspector={"/evidence/" + (current?.run ?? "current")}
            choose={(v) => {
              if (v === "custom") router.push("/lab?mode=custom");
              else
                choose(
                  v === "cricket" ? "cricket" : "ignou",
                  v === "cricket" ? "All" : "2026-01",
                );
            }}
          />
          <main id="workspace" tabIndex={-1}>
            {children}
          </main>
          <span className="sr-only" role="status">
            {busy
              ? "Retrieving and checking passages"
              : study
                ? study.saved
                  ? "Saved example opened"
                  : "Comparison ready"
                : ""}
          </span>
          <footer className="st-foot st-wrap">
            <span className="st-tech">VERITY &nbsp; / &nbsp; Team Omega</span>
            <div className="paths">
              <a href="/lab?mode=cricket">
                Open cricket demo <ArrowUpRight size={14} />
              </a>
              <a href="/lab?mode=custom">
                Test your own PDFs <ArrowUpRight size={14} />
              </a>
            </div>
            <a href="/research/v3">
              Private research <ArrowUpRight size={14} />
            </a>
          </footer>
          <AnimatePresence>{notice && <Toast text={notice} />}</AnimatePresence>
          <Dialog.Root
            open={show || !!viewer}
            onOpenChange={(v) => {
              if (!v) close();
            }}
          >
            <Dialog.Portal>
              <Dialog.Overlay className="st-overlay" />
              <Dialog.Content
                data-lenis-prevent=""
                className="st-modal"
                onCloseAutoFocus={(e) => {
                  if (trigger.current?.isConnected) {
                    e.preventDefault();
                    trigger.current.focus({ preventScroll: true });
                  }
                }}
              >
                <div className="st-row">
                  <span className="st-tech">
                    <BookOpen size={17} />
                    {viewer ? "Source image" : "Document register"}
                  </span>
                  <Dialog.Close aria-label="Close drawer" className="st-icon">
                    <X size={19} />
                  </Dialog.Close>
                </div>
                <Dialog.Title>
                  {viewer?.name ?? dataLabels[corpus]}
                </Dialog.Title>
                <Dialog.Description>
                  {viewer?.description ??
                    "Signed reference collection · " +
                      (manifest?.snapshot
                        ? "Manifest pinned"
                        : "Awaiting verification")}
                </Dialog.Description>
                {viewer ? (
                  viewer.msg ? (
                    <p role="alert">{viewer.msg}</p>
                  ) : viewer.url ? (
                    <>
                      <div
                        data-lenis-prevent=""
                        className={"st-view" + (zoom ? " zoom" : "")}
                        tabIndex={0}
                      >
                        <img
                          alt={viewer.name + " · " + viewer.description}
                          src={viewer.url}
                        />
                      </div>
                      <div className="st-row">
                        <button
                          className="st-icon"
                          aria-label={zoom ? "Zoom out" : "Zoom in"}
                          onClick={() => setZoom(!zoom)}
                        >
                          {zoom ? <ZoomOut /> : <ZoomIn />}
                        </button>
                        {viewer.previous && (
                          <button
                            className="st-action"
                            onClick={viewer.previous}
                          >
                            Previous evidence page
                          </button>
                        )}
                        {viewer.next && (
                          <button className="st-action" onClick={viewer.next}>
                            Next evidence page
                          </button>
                        )}
                        {viewer.full && (
                          <button className="st-btn" onClick={viewer.full}>
                            Full page · Research sign-in
                          </button>
                        )}
                      </div>
                      {viewer.excerpt && (
                        <details>
                          <summary>Extracted passage</summary>
                          <p>{viewer.excerpt}</p>
                        </details>
                      )}
                    </>
                  ) : (
                    <Loading>Opening PDF…</Loading>
                  )
                ) : (
                  <div className="st-register">
                    {manifest?.documents.map((d) => (
                      <p key={d.name || d.edition}>
                        {d.name ?? "IGNOU · " + d.edition} · {d.pages} pp.{" "}
                        {corpus === "cricket" && !d.format
                          ? " · Outside allow-list"
                          : ""}
                      </p>
                    ))}
                    {corpus === "ignou" && (
                      <p>
                        UGC Regulations was not supplied as a separate document.
                      </p>
                    )}
                    <p>Snapshot SHA-256</p>
                    <code>{manifest?.snapshot ?? "Unavailable"}</code>
                  </div>
                )}
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        </div>
      </DeskContext.Provider>
    </MotionConfig>
  );
}
