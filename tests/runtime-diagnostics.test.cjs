"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { buildReport, renderJUnit } = require("../scripts/runtime_diagnostics.cjs");

function fixture(overrides = {}) {
  return {
    manifest: {
      schema_version: "1.0",
      runtimes: { node: { major: 22, install_command: "npm ci" }, python: { major_minor: "3.12" } },
      devcontainer: { image: "mcr.microsoft.com/devcontainers/javascript-node:22", remote_user: "node", post_create_command: "npm ci" }
    },
    devcontainer: {
      image: "mcr.microsoft.com/devcontainers/javascript-node:22",
      remoteUser: "node",
      postCreateCommand: "npm ci"
    },
    packageLock: { lockfileVersion: 3 },
    sourceSha: "a".repeat(40),
    runtimeUser: "node",
    nodeVersion: "22.12.0",
    npmVersion: "10.9.0",
    pythonVersion: "3.12.8",
    npmListExitCode: 0,
    nodeModulesPresent: true,
    fileHashes: { "package-lock.json": "b".repeat(64) },
    runId: "123",
    runAttempt: "1",
    ...overrides
  };
}

test("reports PASS when all runtime boundary checks have evidence", () => {
  const report = buildReport(fixture());
  assert.equal(report.status, "PASS");
  assert.equal(report.checks.length, 9);
  assert.deepEqual(report.errors, []);
});

test("fails closed when source SHA is missing", () => {
  const report = buildReport(fixture({ sourceSha: "" }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("source_commit_sha"));
});

test("fails when the effective remote user differs from the manifest", () => {
  const report = buildReport(fixture({ runtimeUser: "root" }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("remote_user"));
});

test("fails when npm dependency tree validation fails", () => {
  const report = buildReport(fixture({ npmListExitCode: 1 }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("npm_dependency_tree"));
});

test("renders one JUnit testcase per boundary check and records failures", () => {
  const report = buildReport(fixture({ sourceSha: "" }));
  const xml = renderJUnit(report);
  assert.match(xml, /tests="9"/);
  assert.match(xml, /failures="1"/);
  assert.match(xml, /name="source_commit_sha"/);
});
