// Smoke tests only: this repository currently has no Node protocol-client
// implementation to import. These checks cover JSON envelope serialization
// and fixture shape; they are not a Node protocol-conformance test.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const cases = [
  ["valid envelope survives JSON serialization", () => {
    const fixture = {
      message_id: "node-smoke-001",
      message_type: "task.request",
      schema_version: "1.0",
      source_layer: "integration",
      target_layer: "external_system",
      payload: { operation: "read-only-check" },
    };
    const decoded = JSON.parse(JSON.stringify(fixture));
    assert.deepEqual(decoded, fixture);
    for (const field of [
      "message_id",
      "message_type",
      "schema_version",
      "source_layer",
      "target_layer",
      "payload",
    ]) {
      assert.ok(Object.hasOwn(decoded, field), `missing field: ${field}`);
    }
    assert.equal(decoded.payload.operation, "read-only-check");
  }],
  ["malformed fixture retains missing identity after JSON parsing", () => {
    const fixture = { message_type: "task.request", schema_version: "1.0" };
    const decoded = JSON.parse(JSON.stringify(fixture));
    assert.equal(Object.hasOwn(decoded, "message_id"), false);
  }],
];

const failures = [];
for (const [name, run] of cases) {
  try {
    run();
    process.stdout.write("PASS smoke: " + name + "\n");
  } catch (error) {
    failures.push({ name, error });
    process.stderr.write("FAIL smoke: " + name + ": " + error.message + "\n");
  }
}

const escapeXml = (value) => String(value).replace(/[<>&"']/g, (char) => ({
  "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;",
}[char]));

const evidenceDir = path.resolve(
  process.env.TEST_EVIDENCE_DIR || "artifacts/test-evidence"
);
fs.mkdirSync(evidenceDir, { recursive: true });
const testCases = cases.map(([name]) => {
  const failure = failures.find((item) => item.name === name);
  return failure
    ? `<testcase classname="node.envelope.smoke" name="${escapeXml(name)}"><failure message="${escapeXml(failure.error.message)}"/></testcase>`
    : `<testcase classname="node.envelope.smoke" name="${escapeXml(name)}"/>`;
}).join("");
const xml = `<?xml version="1.0" encoding="UTF-8"?>
<testsuites tests="${cases.length}" failures="${failures.length}" errors="0" time="0">
  <testsuite name="node-envelope-smoke" tests="${cases.length}" failures="${failures.length}" errors="0" time="0">${testCases}</testsuite>
</testsuites>
`;
fs.writeFileSync(path.join(evidenceDir, "node-client.xml"), xml, "utf8");
if (failures.length) process.exitCode = 1;
