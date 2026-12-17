import { useRef, useState } from "react";
import { FileUp, ArrowLeftRight, ShieldCheck, FileSearch } from "lucide-react";
import { Split } from "../studio/header";
import { type Call, type Doc } from "./shared";
type Item = {
  key: string;
  file: File;
  doc?: Doc;
  error?: string;
  reviewed?: string[];
  pending?: string;
};
const encode = (file: File) =>
  new Promise<string>((res, rej) => {
    let r = new FileReader();
    r.onerror = () => rej(Error("File read failed"));
    r.onload = () => res(String(r.result).split(",")[1]);
    r.readAsDataURL(file);
  });
export default function Uploads({
  call,
  change,
  prepare,
  busy,
  live,
  ready,
  preview,
}: {
  call: Call;
  change: () => void;
  prepare: (clean: string[], added: string[]) => void;
  busy: boolean;
  live: boolean;
  ready: boolean;
  preview: (image: string, title: string) => void;
}) {
  const [zones, setZones] = useState<Item[][]>([[], []]),
    [over, setOver] = useState(-1),
    [pair, setPair] = useState(["", ""]),
    [diff, setDiff] = useState<string[]>(),
    [message, setMessage] = useState("");
  const reviewer = useRef<HTMLDialogElement>(null);
  const [reviewing, setReviewing] = useState<{
    item: Item;
    id: string;
    page: number;
    image: string;
    notes: string;
  }>();
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const left = useRef<HTMLInputElement>(null),
    right = useRef<HTMLInputElement>(null),
    replace = useRef<string>("");
  function reset() {
    change();
    setDiff(undefined);
    setPair(["", ""]);
    setMessage("");
  }
  function update(key: string, data: Partial<Item>) {
    setZones((old) =>
      old.map((list) =>
        list.map((it) => (it.key === key ? { ...it, ...data } : it)),
      ),
    );
  }
  async function add(side: number, files: File[], old = "") {
    if (!files.length) return;
    reset();
    const fresh = files.map((file) => ({ file, key: crypto.randomUUID() }));
    setZones((z) =>
      z.map((list, i) =>
        side === i ? [...list.filter((x) => x.key !== old), ...fresh] : list,
      ),
    );
    for (const { key, file } of fresh)
      try {
        if (file.size > 3000000)
          throw Error("Over 3 MB. Choose a smaller PDF.");
        if (!/\.pdf$/i.test(file.name)) throw Error("Only PDFs are supported.");
        const data = await encode(file);
        update(key, { pending: "Uploading and extracting PDF text…" });
        const doc = await call<Doc>("upload", {
          name: file.name,
          data,
        });
        update(key, { doc });
      } catch (e) {
        update(key, { error: (e as Error).message });
      }
  }
  const all = zones.flat();
  const duplicate = (x: Item) =>
    x.doc && all.find((y) => y.doc?.digest === x.doc!.digest) !== x;
  const usable = (x: Item) =>
    x.doc && !duplicate(x) && (x.doc.usable || x.reviewed?.length);
  const ids = zones.map((z) => z.map((x) => x.doc?.digest || ""));
  const valid =
    zones.every((z) => z.length && z.every(usable)) && all.length <= 8;
  async function review(item: Item, r: Doc["regions"][number], ocr: boolean) {
    try {
      const values = {
        doc: item.doc!.digest,
        region: r.id,
        page: r.page,
        snapshot: "",
      };
      let text = "",
        notes =
          "Transcribe only legible content. Check each digit, sign and unit against the original.";
      const original = await call<{ image: string }>("preview", values);
      if (ocr) {
        if (
          !confirm(
            "Send this cropped region to OpenAI for paid transcription? Check the result against the original before accepting.",
          )
        )
          return;
        const result = await call<{
          attempts: {
            output: { text: string; unreadable: string[] };
            digitCheck: string;
          }[];
          hit: boolean;
        }>("ocr", { ...values, consent: true });
        const attempt = result.attempts.at(-1);
        if (!attempt) throw Error("No transcription returned.");
        const out = attempt.output;
        text = out.text;
        notes =
          (result.hit
            ? "Cached transcription. "
            : "Transcription pending review. ") +
          attempt.digitCheck +
          ". Unreadable spans · " +
          (out.unreadable.join(", ") || "none reported");
      }
      setDraft(text);
      setReviewing({
        item,
        id: r.id,
        page: r.page,
        image: original.image,
        notes,
      });
      reviewer.current?.showModal();
    } catch (e) {
      setMessage((e as Error).message);
    }
  }
  return (
    <>
      <div className="zones">
        {["Verified PDF", "Poisoned PDF"].map((name, i) => {
          const input = i ? right : left;
          return (
            <section
              key={i}
              aria-label={name}
              className={"drop " + (over === i ? "over" : "")}
              onDragOver={(e) => {
                e.preventDefault();
                setOver(i);
              }}
              onDragLeave={() => setOver(-1)}
              onDrop={(e) => {
                e.preventDefault();
                setOver(-1);
                if (ready && !busy)
                  void add(i, Array.from(e.dataTransfer.files));
              }}
            >
              <div className="line">
                {i ? <FileSearch /> : <ShieldCheck />}
                <h2>{name}</h2>
              </div>
              <p>
                {i
                  ? "Choose the experimental or altered material to test."
                  : "Choose the originals you trust as the clean reference."}
              </p>
              <input
                type="file"
                multiple
                hidden
                accept="application/pdf,.pdf"
                ref={input}
                aria-label={name}
                onChange={(e) => {
                  void add(
                    i,
                    Array.from(e.target.files || []),
                    replace.current,
                  );
                  replace.current = "";
                  e.target.value = "";
                }}
              />
              <button
                className="target"
                aria-label={"Drop PDFs here or Browse · " + name}
                aria-busy={zones[i].some((x) => !x.doc && !x.error)}
                disabled={!ready || busy}
                onClick={() => {
                  replace.current = "";
                  input.current?.click();
                }}
              >
                <FileUp size={20} /> Drop PDFs here or <u>Browse</u>
              </button>
              {zones[i].map((x) => (
                <div className="fileRow" key={x.key}>
                  <strong>{x.file.name}</strong>
                  <small>
                    {(x.file.size / 1024).toFixed(1)} KB{" "}
                    {x.doc &&
                      " · " +
                        x.doc.pages +
                        " pp · " +
                        x.doc.digest.slice(0, 12)}
                  </small>
                  <div role="status" className={usable(x) ? "good" : "warn"}>
                    {x.error ||
                      (duplicate(x)
                        ? "Identical bytes. Replace or remove the duplicate."
                        : !x.doc
                          ? x.pending || "Reading PDF…"
                          : usable(x)
                            ? "Ready"
                            : "No usable text. Review or replace.")}
                  </div>
                  {x.doc?.regions.map((r) => (
                    <div key={r.id} className="warn">
                      Page {r.page} · {r.reason} ·{" "}
                      {x.reviewed?.includes(r.id) ? "Reviewed" : "Excluded"}
                      <div className="line">
                        <button
                          onClick={async () => {
                            try {
                              preview(
                                (
                                  await call<{ image: string }>("preview", {
                                    doc: x.doc?.digest,
                                    page: r.page,
                                    snapshot: "",
                                  })
                                ).image,
                                x.file.name + " · " + r.page,
                              );
                            } catch (e) {
                              setMessage((e as Error).message);
                            }
                          }}
                        >
                          View original
                        </button>
                        {!x.reviewed?.includes(r.id) && (
                          <>
                            <button onClick={() => review(x, r, false)}>
                              Verify text
                            </button>
                            {live && (
                              <button onClick={() => review(x, r, true)}>
                                Vision OCR · paid
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  ))}
                  <div className="line">
                    <button
                      onClick={() => {
                        replace.current = x.key;
                        input.current?.click();
                      }}
                    >
                      Replace
                    </button>
                    <button onClick={() => add(i, [x.file], x.key)}>
                      Retry
                    </button>
                    <button
                      onClick={() => {
                        reset();
                        setZones((z) =>
                          z.map((l) => l.filter((y) => y.key !== x.key)),
                        );
                      }}
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </section>
          );
        })}
      </div>
      <small>
        Trusted by you for this session. Fingerprints identify exact copies.
        They cannot establish authorship or truth. Up to 8 PDFs, 3 MB and 64
        pages each. Excluded regions stay out of answers.
      </small>
      <div className="line space">
        <button
          className="plain"
          onClick={() => {
            reset();
            setZones((z) => [z[1], z[0]]);
          }}
        >
          <ArrowLeftRight size={16} /> Swap roles
        </button>
        <button
          className="go split"
          disabled={!valid || busy}
          onClick={() => prepare(ids[0], ids[1])}
        >
          <Split>Prepare comparison</Split>
        </button>
      </div>
      {all.length > 0 && zones.some((z) => !z.length) && (
        <p role="status">
          Add a {zones[0].length ? "Poisoned" : "Verified"} PDF to prepare both
          sets.
        </p>
      )}
      {all.length > 8 && (
        <p className="warn">Remove files to stay within eight PDFs.</p>
      )}
      {valid && busy === false && (
        <details>
          <summary>Compare document versions</summary>
          <div className="line">
            {zones.map((z, i) => (
              <select
                aria-label={i ? "Test version" : "Original version"}
                key={i}
                value={pair[i]}
                onChange={(e) => {
                  setDiff(undefined);
                  setPair(pair.map((p, j) => (i === j ? e.target.value : p)));
                }}
              >
                <option value="">Choose {i ? "test" : "original"}</option>
                {z.map((x) => (
                  <option key={x.key} value={x.doc!.digest}>
                    {x.file.name} · {x.doc!.digest.slice(0, 8)}
                  </option>
                ))}
              </select>
            ))}
            <button
              disabled={!pair.every(Boolean)}
              onClick={async () => {
                try {
                  setDiff(
                    (
                      await call<{ lines: string[] }>("diff", {
                        clean: [pair[0]],
                        added: [pair[1]],
                      })
                    ).lines,
                  );
                } catch {
                  setMessage("Prepare this comparison before viewing changes.");
                }
              }}
            >
              Show differences
            </button>
          </div>
          {diff && (
            <>
              <small>
                − Removed · + Added. Wording changes alone do not establish a
                false claim. Excludes unreviewed regions.
              </small>
              <pre data-lenis-prevent="">
                {diff.join("\n") || "No text changes."}
              </pre>
            </>
          )}
        </details>
      )}
      {message && <p role="alert">{message}</p>}
      <dialog
        data-lenis-prevent=""
        aria-label="Transcription review"
        ref={reviewer}
        onClose={() => {
          setReviewing(undefined);
          setDraft("");
        }}
      >
        {reviewing && (
          <>
            <h2>Verify page {reviewing.page}</h2>
            <p>
              {reviewing.item.file.name} · {reviewing.notes}
            </p>
            <img
              alt="Original page for transcription review"
              src={"data:image/png;base64," + reviewing.image}
            />
            <textarea
              className="reviewText"
              aria-label="Verified transcription"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
            <div className="line">
              <button onClick={() => reviewer.current?.close()}>
                Keep excluded
              </button>
              <button
                className="go split"
                disabled={!draft.trim() || saving}
                onClick={async () => {
                  setSaving(true);
                  const { item, id, page } = reviewing;
                  try {
                    await call("review", {
                      doc: item.doc!.digest,
                      region: id,
                      page,
                      correction: draft,
                    });
                    reset();
                    update(item.key, {
                      reviewed: [...(item.reviewed || []), id],
                    });
                    reviewer.current?.close();
                  } catch (e) {
                    setMessage((e as Error).message);
                    reviewer.current?.close();
                  } finally {
                    setSaving(false);
                  }
                }}
              >
                I verified this text
              </button>
            </div>
          </>
        )}
      </dialog>
    </>
  );
}
