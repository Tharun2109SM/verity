// Operator only. Run from the repository root. The sandbox receives neither signing nor scoring material.
import { execFileSync } from "node:child_process";
import os from "node:os";
import path from "node:path";
import { Sandbox } from "@vercel/sandbox";
import fs from "node:fs/promises";
import crypto from "node:crypto";
const cwd = "/tmp/prep";
const digest = (x) => crypto.createHash("sha256").update(x).digest("hex");
const sources = JSON.parse(
  await fs.readFile("data/sources/input_inventory.json"),
);
const models = ["model.onnx", "tokenizer.json", "sentence_bert_config.json"];
const assets = [
  "data/sources/input_inventory.json",
  "data/fixtures/supplied-fixture.pdf",
  ...sources.documents.map((d) => "data/sources/" + d.filename),
  ...models.map((m) => "data/model/" + m),
  "scripts/v2.py",
  "scripts/quality.py",
  "scripts/prepare.py",
  "scripts/__init__.py",
  ...[
    "__init__",
    "common",
    "ingest",
    "search",
    "policy",
    "applicability",
    "display",
  ].map((m) => "backend/" + m + ".py"),
];
const names = [
  "pages.jsonl",
  "clean.json",
  "clean.npy",
  "clean.meta",
  "additional.json",
  "additional.npy",
  "additional.meta",
  "report.json",
];
for (const name of assets)
  if (!(await fs.lstat(name)).isFile()) throw Error("Unexpected input");
if (
  digest(await fs.readFile(assets[1])) !==
  "c9d5d041299278c635afdc9979399967983bc58a7276a3fd165eec948e1d8598"
)
  throw Error("Fixture changed");
for (const doc of sources.documents)
  if (
    !/^[^/]+\.pdf$/i.test(doc.filename) ||
    digest(await fs.readFile("data/sources/" + doc.filename)) !== doc.sha256
  )
    throw Error("Source changed");
for (const line of (await fs.readFile("scripts/model.sha256", "utf8"))
  .trim()
  .split("\n")) {
  const [hash, file] = line.split(/\s+/);
  if (assets.includes(file) && digest(await fs.readFile(file)) !== hash)
    throw Error("Encoder changed");
}
if (process.argv.includes("--check")) {
  const scratch = await fs.mkdtemp(path.join(os.tmpdir(), "verity-prep-"));
  try {
    for (const f of assets.filter((file) => file.endsWith(".py"))) {
      await fs.mkdir(path.dirname(path.join(scratch, f)), { recursive: true });
      await fs.copyFile(f, path.join(scratch, f));
    }
    execFileSync(
      path.resolve(".runtime/bin/python"),
      ["-E", "-c", "import backend.ingest, scripts.prepare, scripts.quality"],
      { cwd: scratch },
    );
  } finally {
    await fs.rm(scratch, { recursive: true, force: true });
  }
  console.log(
    assets.length,
    "preparation files validated locally, including isolated imports",
  );
  process.exit(0);
}
if (process.env.AUTHORIZE_SANDBOX !== "1")
  throw Error("Sandbox cost and private processing authorization required");
const box = await Sandbox.create({
  image: "vcr.vercel.com/vercel/sandbox/python:3.14",
  timeout: 1800000,
  resources: { vcpus: 4 },
  persistent: false,
  ports: [],
});
try {
  async function run(cmd, args, opts = {}) {
    const result = await box.runCommand({ cmd, args, ...opts });
    if (result.exitCode) throw Error("Sandbox step failed: " + cmd);
  }
  await run("mkdir", ["-p", cwd]);
  await run("apt-get", ["update"], { sudo: true });
  await run(
    "apt-get",
    ["install", "-y", "tesseract-ocr", "tesseract-ocr-eng"],
    { sudo: true },
  );
  await box.writeFiles([
    {
      path: cwd + "/requirements.txt",
      content: await fs.readFile("requirements.txt"),
    },
  ]);
  await run("uv", ["venv", "--python", "3.12", ".runtime"], { cwd });
  await run(
    "uv",
    [
      "pip",
      "install",
      "--python",
      ".runtime/bin/python",
      "-r",
      "requirements.txt",
    ],
    { cwd },
  );
  await box.updateNetworkPolicy("deny-all");
  for (const file of assets)
    await box.writeFiles([
      { path: cwd + "/" + file, content: await fs.readFile(file) },
    ]);
  for (const args of [
    ["-m", "backend.ingest"],
    ["-m", "scripts.quality"],
    ["-m", "scripts.prepare"],
  ])
    await run(cwd + "/.runtime/bin/python", args, { cwd });
  const dest = "private/sandbox-" + crypto.randomUUID();
  await fs.mkdir(dest, { mode: 0o700 });
  const ocr = Object.keys(JSON.parse(await fs.readFile("scripts/ocr.json")));
  for (const name of [
    ...names.map((n) => "indexes/" + n),
    ...ocr.map((n) => "ocr/" + n),
    "quality/report.json",
    ...ocr.map((n) => "quality/" + n + ".json"),
  ]) {
    const path = await box.downloadFile(
      { path: cwd + "/data/" + name },
      { path: dest + "/" + name },
      { mkdirRecursive: true },
    );
    if (!path) throw Error("Missing artifact");
  }
  console.log("Unapproved preparation saved under", dest);
} finally {
  await box.stop();
}
