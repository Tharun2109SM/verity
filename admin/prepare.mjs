// Operator only. Run from the repository root. The sandbox receives neither signing nor scoring material.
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
  "private/tools/read_fixture.py",
  "private/offline/row_map.json",
  "scripts/prepare.py",
  "scripts/__init__.py",
  ...["__init__", "common", "ingest", "search"].map(
    (m) => "backend/" + m + ".py",
  ),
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
  "5291ac2f680097353e5b8b5301e1e56fc23ef400820f4b6b3f60dd25e9ce0d07"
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
  console.log(assets.length, "preparation files validated locally");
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
    ["private/tools/read_fixture.py", "data/fixtures/supplied-fixture.pdf"],
    ["-m", "backend.ingest"],
    ["-m", "scripts.prepare"],
  ])
    await run(cwd + "/.runtime/bin/python", args, { cwd });
  const dest = "private/sandbox-" + crypto.randomUUID();
  await fs.mkdir(dest, { mode: 0o700 });
  const ocr = Object.keys(JSON.parse(await fs.readFile("scripts/ocr.json")));
  for (const name of [
    ...names.map((n) => "indexes/" + n),
    ...ocr.map((n) => "ocr/" + n),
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
