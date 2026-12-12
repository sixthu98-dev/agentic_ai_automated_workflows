import { mkdir, writeFile, readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
const pkg = JSON.parse(await readFile(new URL("../package.json", import.meta.url), "utf8"));
const metadata = {
  test_run_id: randomUUID(),
  repository: process.env.GITHUB_REPOSITORY || "local",
  branch: process.env.GITHUB_REF_NAME || "local",
  commit_sha: process.env.GITHUB_SHA || "local-uncommitted",
  test_spec_version: "TST-SSO-001 v1.0.0",
  runtime_version: process.versions.node,
  sdk_version: pkg.dependencies["@workos-inc/node"],
  result: process.env.TEST_RESULT || "NOT_RECORDED",
  generated_at: new Date().toISOString(),
  test_level: "U+I; staging E2E not run by this workflow"
};
await mkdir("artifacts/test-evidence", { recursive: true });
await writeFile("artifacts/test-evidence/run-metadata.json", JSON.stringify(metadata, null, 2) + "\n", { mode: 0o600 });
