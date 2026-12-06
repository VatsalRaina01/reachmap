/**
 * Zero-dependency React + TypeScript frontend test runner using esbuild + Node's built-in test runner.
 * Compiles into os.tmpdir() so tests run cleanly even when the repository mount is read-only.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { build } from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "reachmap-fe-test-"));
const outFile = path.join(tmpDir, "bundle.cjs");

await build({
  entryPoints: [path.join(__dirname, "suite.tsx")],
  bundle: true,
  platform: "node",
  format: "cjs",
  jsx: "automatic",
  outfile: outFile,
  absWorkingDir: frontendRoot,
});

const req = createRequire(import.meta.url);
const { runSuiteTests } = req(outFile);

try {
  await runSuiteTests(test, assert);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
