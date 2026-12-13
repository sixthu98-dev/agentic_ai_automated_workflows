#!/usr/bin/env node
"use strict";

const crypto = require("node:crypto");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

function sha256File(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

function buildReport(input) {
  const { manifest, devcontainer, packageLock, sourceSha, runtimeUser,
    nodeVersion, npmVersion, pythonVersion, npmListExitCode, nodeModulesPresent,
    fileHashes = {}, runId = null, runAttempt = null } = input;
  const expectedNode = manifest.runtimes.node.major;
  const expectedPython = manifest.runtimes.python.major_minor;
  const checks = [
    { id: "source_commit_sha", pass: /^[0-9a-f]{40}$/i.test(sourceSha || ""), detail: "Source commit SHA is a full 40-character hexadecimal value." },
    { id: "node_runtime", pass: Number(String(nodeVersion).split(".")[0]) === expectedNode, detail: "Effective Node.js major version matches runtime-manifest.json." },
    { id: "remote_user", pass: runtimeUser === manifest.devcontainer.remote_user && runtimeUser === devcontainer.remoteUser, detail: "Effective container user matches the manifest and Dev Container configuration." },
    { id: "devcontainer_image", pass: devcontainer.image === manifest.devcontainer.image, detail: "Dev Container image matches the runtime manifest." },
    { id: "lifecycle_install", pass: devcontainer.postCreateCommand === "npm ci" && devcontainer.postCreateCommand === manifest.devcontainer.post_create_command && manifest.runtimes.node.install_command === "npm ci", detail: "Lifecycle dependency installation is lockfile-driven via npm ci." },
    { id: "node_lockfile", pass: packageLock.lockfileVersion === 3 && Boolean(fileHashes["package-lock.json"]), detail: "npm lockfile v3 is present and its SHA-256 is recorded." },
    { id: "python_ci_runtime", pass: typeof pythonVersion === "string" && pythonVersion.startsWith(expectedPython + "."), detail: "GitHub Actions runner Python version matches the runtime manifest." },
    { id: "node_modules_present", pass: nodeModulesPresent === true, detail: "Dependency installation produced node_modules." },
    { id: "npm_dependency_tree", pass: npmListExitCode === 0, detail: "npm ls --depth=0 completed successfully." }
  ];
  return {
    schema_version: "runtime-diagnostic/v1",
    status: checks.every(check => check.pass) ? "PASS" : "FAIL",
    source_commit_sha: sourceSha || null,
    workflow: { run_id: runId, run_attempt: runAttempt },
    runtime: { node: nodeVersion, npm: npmVersion, python_ci_runner: pythonVersion || null, user: runtimeUser },
    configuration: {
      devcontainer_image: devcontainer.image,
      remote_user: devcontainer.remoteUser,
      post_create_command: devcontainer.postCreateCommand,
      manifest_schema_version: manifest.schema_version
    },
    dependency_manifest_sha256: fileHashes,
    checks: checks.map(({id, pass, detail}) => ({id, status: pass ? "PASS" : "FAIL", detail})),
    errors: checks.filter(check => !check.pass).map(check => check.id)
  };
}

function xmlEscape(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&apos;");
}

function renderJUnit(report) {
  const failures = report.checks.filter(check => check.status !== "PASS");
  const cases = report.checks.map(check => {
    const failure = check.status === "PASS" ? "" :
      '<failure message="' + xmlEscape(check.id) + '">' + xmlEscape(check.detail) + '</failure>';
    return '<testcase classname="runtime.boundaries" name="' + xmlEscape(check.id) + '">' + failure + '</testcase>';
  }).join("");
  return '<?xml version="1.0" encoding="UTF-8"?>\n' +
    '<testsuite name="runtime-boundary-diagnostics" tests="' + report.checks.length +
    '" failures="' + failures.length + '" errors="0" skipped="0">' + cases + '</testsuite>\n';
}

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function main() {
  const args = process.argv.slice(2);
  const outputIndex = args.indexOf("--output-dir");
  const outputDir = outputIndex >= 0 ? args[outputIndex + 1] : path.join(os.tmpdir(), "runtime-evidence");
  if (!outputDir || outputDir.startsWith("--")) throw new Error("--output-dir requires a path");

  const root = path.resolve(__dirname, "..");
  const manifest = readJson(path.join(root, "runtime-manifest.json"));
  const devcontainer = readJson(path.join(root, ".devcontainer/devcontainer.json"));
  const packageLock = readJson(path.join(root, "package-lock.json"));
  const trackedFiles = [
    "runtime-manifest.json",
    ".devcontainer/devcontainer.json",
    "package.json",
    "package-lock.json",
    "requirements-ci.txt"
  ];
  const fileHashes = {};
  for (const relative of trackedFiles) fileHashes[relative] = sha256File(path.join(root, relative));

  const npmVersionResult = spawnSync("npm", ["--version"], { cwd: root, encoding: "utf8" });
  const npmListResult = spawnSync("npm", ["ls", "--depth=0"], { cwd: root, encoding: "utf8" });
  const report = buildReport({
    manifest, devcontainer, packageLock,
    sourceSha: process.env.SOURCE_COMMIT_SHA || process.env.GITHUB_SHA || "",
    runtimeUser: os.userInfo().username,
    nodeVersion: process.versions.node,
    npmVersion: (npmVersionResult.stdout || "").trim(),
    pythonVersion: process.env.CI_PYTHON_VERSION || "",
    npmListExitCode: npmListResult.status,
    nodeModulesPresent: fs.existsSync(path.join(root, "node_modules")),
    fileHashes,
    runId: process.env.GITHUB_RUN_ID || null,
    runAttempt: process.env.GITHUB_RUN_ATTEMPT || null
  });

  fs.mkdirSync(outputDir, { recursive: true });
  const sourceDir = path.join(outputDir, "source");
  for (const relative of trackedFiles) {
    const sourcePath = path.join(root, relative);
    const evidencePath = path.join(sourceDir, relative);
    fs.mkdirSync(path.dirname(evidencePath), { recursive: true });
    fs.copyFileSync(sourcePath, evidencePath);
  }
  const reportPath = path.join(outputDir, "runtime-diagnostics.json");
  const junitPath = path.join(outputDir, "runtime-diagnostics.xml");
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2) + "\n", { mode: 0o600 });
  fs.writeFileSync(junitPath, renderJUnit(report), { mode: 0o600 });
  const sumLines = [
    ...Object.entries(fileHashes).map(([file, hash]) => hash + "  source/" + file),
    sha256File(reportPath) + "  runtime-diagnostics.json",
    sha256File(junitPath) + "  runtime-diagnostics.xml"
  ];
  fs.writeFileSync(path.join(outputDir, "SHA256SUMS.txt"), sumLines.join("\n") + "\n", { mode: 0o600 });
  process.stdout.write(JSON.stringify({status: report.status, source_commit_sha: report.source_commit_sha, output_dir: outputDir}) + "\n");
  if (report.status !== "PASS") process.exitCode = 1;
}

if (require.main === module) {
  try { main(); }
  catch (error) {
    process.stderr.write("runtime diagnostic failed: " + error.message + "\n");
    process.exitCode = 1;
  }
}

module.exports = { buildReport, renderJUnit, sha256File };
