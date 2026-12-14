"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { buildReport, renderJUnit } = require("../scripts/runtime_diagnostics.cjs");

const image = "mcr.microsoft.com/devcontainers/javascript-node:22@sha256:" + "d".repeat(64);
const featureRef = "ghcr.io/devcontainers/features/github-cli:1.1.3";
const featureDigest = "sha256:" + "a".repeat(64);
const cliVersion = "0.91.0";

function fixture(overrides = {}) {
  const cliPackageJson = {
    engines: { node: "22.23.5" },
    packageManager: "npm@10.9.9",
    dependencies: { "@devcontainers/cli": cliVersion }
  };
  const cliPackageLock = {
    lockfileVersion: 3,
    packages: {
      "": { engines: { node: "22.23.5" }, dependencies: { "@devcontainers/cli": cliVersion } },
      "node_modules/@devcontainers/cli": {
        version: cliVersion,
        resolved: "https://registry.npmjs.org/@devcontainers/cli/-/cli-0.91.0.tgz",
        integrity: "sha512-YWJj"
      }
    }
  };
  return {
    manifest: {
      schema_version: "1.1",
      tooling: { devcontainer_cli: { version: cliVersion, node_version: "22.23.5", npm_version: "10.9.9" } },
      runtimes: { node: { major: 22, install_command: "npm ci --no-audit --no-fund" }, python: { major_minor: "3.12", version: "3.12.16" } },
      devcontainer: {
        image,
        features: { [featureRef]: {} },
        container_user: "node",
        remote_user: "node",
        post_create_command: "bash .devcontainer/post-create.sh"
      }
    },
    devcontainer: {
      image,
      features: { [featureRef]: {} },
      containerUser: "node",
      remoteUser: "node",
      postCreateCommand: "bash .devcontainer/post-create.sh"
    },
    devcontainerLock: {
      features: {
        [featureRef]: {
          version: "1.1.3",
          resolved: "ghcr.io/devcontainers/features/github-cli@sha256:" + "a".repeat(64),
          integrity: "sha256:" + "a".repeat(64)
        }
      }
    },
    packageLock: { lockfileVersion: 3 },
    cliPackageJson,
    cliPackageLock,
    sourceSha: "b".repeat(40),
    runtimeUser: "node",
    nodeVersion: "22.23.5",
    npmVersion: "10.9.9",
    pythonVersion: "3.12.16",
    npmListExitCode: 0,
    lifecycleStatus: true,
    fileHashes: {
      "package-lock.json": "c".repeat(64),
      ".devcontainer/devcontainer-lock.json": "e".repeat(64),
      ".github/tooling/devcontainer-cli/package-lock.json": "f".repeat(64)
    },
    runId: "123",
    runAttempt: "1",
    ...overrides
  };
}

test("reports PASS when all runtime boundary checks have evidence", () => {
  const report = buildReport(fixture());
  assert.equal(report.status, "PASS");
  assert.equal(report.checks.length, 18);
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

test("fails when the post-create lifecycle marker is missing", () => {
  const report = buildReport(fixture({ lifecycleStatus: false }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("post_create_lifecycle"));
});

test("fails when the Dev Container CLI dependency graph lacks SHA-512 integrity", () => {
  const brokenLock = fixture().cliPackageLock;
  brokenLock.packages["node_modules/@devcontainers/cli"].integrity = undefined;
  const report = buildReport(fixture({ cliPackageLock: brokenLock }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("devcontainer_cli_transitive_lock"));
});

test("fails when the CLI manifest version differs from the runtime manifest", () => {
  const report = buildReport(fixture({
    cliPackageJson: { dependencies: { "@devcontainers/cli": "0.90.0" } }
  }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("devcontainer_cli_version_pin"));
});

test("fails when the CLI package manager toolchain is not exactly pinned", () => {
  const report = buildReport(fixture({
    cliPackageJson: {
      engines: { node: ">=22 <23" },
      packageManager: "npm@latest",
      dependencies: { "@devcontainers/cli": cliVersion }
    }
  }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("devcontainer_cli_node_npm_pin"));
});

test("fails when the effective Node.js patch version differs from the pinned toolchain", () => {
  const report = buildReport(fixture({ nodeVersion: "22.23.4" }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("node_runtime_exact"));
});

test("fails when the effective npm version differs from the pinned toolchain", () => {
  const report = buildReport(fixture({ npmVersion: "10.9.8" }));
  assert.equal(report.status, "FAIL");
  assert.ok(report.errors.includes("npm_runtime_exact"));
});

test("renders one JUnit testcase per boundary check and records failures", () => {
  const report = buildReport(fixture({ sourceSha: "" }));
  const xml = renderJUnit(report);
  assert.match(xml, /tests="18"/);
  assert.match(xml, /failures="1"/);
  assert.match(xml, /name="source_commit_sha"/);
});
