"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { buildReport, renderJUnit } = require("../scripts/runtime_diagnostics.cjs");

const image = "mcr.microsoft.com/devcontainers/javascript-node:22@sha256:" + "d".repeat(64);
const featureRef = "ghcr.io/devcontainers/features/github-cli:1.1.3";
const featureDigest = "sha256:" + "a".repeat(64);

function fixture(overrides = {}) {
  return {
    manifest: {
      schema_version: "1.1",
      tooling: { devcontainer_cli: { version: "0.91.0" } },
      runtimes: { node: { major: 22, install_command: "npm ci" }, python: { major_minor: "3.12" } },
      devcontainer: {
        image,
        features: { [featureRef]: {} },
        container_user: "node",
        remote_user: "node",
        post_create_command: "npm ci"
      }
    },
    devcontainer: {
      image,
      features: { [featureRef]: {} },
      containerUser: "node",
      remoteUser: "node",
      postCreateCommand: "npm ci"
    },
    devcontainerLock: {
      features: {
        [featureRef]: {
          version: "1.1.3",
          resolved: "ghcr.io/devcontainers/features/github-cli@" + featureDigest,
          integrity: featureDigest
        }
      }
    },
    packageLock: { lockfileVersion: 3 },
    sourceSha: "b".repeat(40),
    runtimeUser: "node",
    nodeVersion: "22.12.0",
    npmVersion: "10.9.0",
    pythonVersion: "3.12.8",
    npmListExitCode: 0,
    nodeModulesPresent: true,
    fileHashes: {
      "package-lock.json": "c".repeat(64),
      ".devcontainer/devcontainer-lock.json": "e".repeat(64)
    },
    runId: "123",
    runAttempt: "1",
    ...overrides
  };
}

test("reports PASS when all runtime boundary checks have evidence", () => {
  const report = buildReport(fixture());
  assert.equal(report.status, "PASS");
  assert.equal(report.checks.length, 13);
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
  assert.ok(report.errors.includes("container_user"));
});

test("fails when npm dependency tree validation fails", () => {
  const report = buildReport(fixture({ npmListExitCode: 1 }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("npm_dependency_tree"));
});

test("fails when the base image is not pinned by a digest", () => {
  const report = buildReport(fixture({
    devcontainer: {
      ...fixture().devcontainer,
      image: "mcr.microsoft.com/devcontainers/javascript-node:22"
    }
  }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("devcontainer_image"));
  assert.ok(report.errors.includes("devcontainer_image_digest"));
});

test("fails when a configured Feature has no integrity-matched lock entry", () => {
  const report = buildReport(fixture({ devcontainerLock: { features: {} } }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("devcontainer_feature_lock"));
});

test("renders one JUnit testcase per boundary check and records failures", () => {
  const report = buildReport(fixture({ sourceSha: "" }));
  const xml = renderJUnit(report);
  assert.match(xml, /tests="13"/);
  assert.match(xml, /failures="1"/);
  assert.match(xml, /name="source_commit_sha"/);
});
