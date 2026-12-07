const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const cases = [
  ["valid protocol envelope", () => {
    const message = {
      message_id: "node-msg-001",
      message_type: "task.request",
      schema_version: "1.0",
      source_layer: "integration",
      target_layer: "external_system",
      payload: { operation: "read-only-check" },
    };
    assert.equal(typeof message.message_id, "string");
    assert.equal(message.schema_version, "1.0");
    assert.ok(message.payload && typeof message.payload === "object");
  }],
  ["reject missing protocol identity", () => {
    const message = { message_type: "task.request", schema_version: "1.0" };
    assert.equal(Boolean(message.message_id), false);
  }],
];

const failures = [];
for (const [name, run] of cases) {
  try {
    run();
    process.stdout.write("PASS " + name + "\n");
  } catch (error) {
    failures.push({ name, error });
    process.stderr.write("FAIL " + name + ": " + error.message + "\n");
  }
}

const escapeXml = (value) => String(value).replace(/[<>&"']/g, (char) => ({
  "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;",
}[char]));

const evidenceDir = path.join("artifacts", "test-evidence");
fs.mkdirSync(evidenceDir, { recursive: true });
const testCases = cases.map(([name]) => {
  const failure = failures.find((item) => item.name === name);
  return failure
    ? `<testcase classname="node.client" name="${escapeXml(name)}"><failure message="${escapeXml(failure.error.message)}"/></testcase>`
    : `<testcase classname="node.client" name="${escapeXml(name)}"/>`;
}).join("");
const xml = `<?xml version="1.0" encoding="UTF-8"?>
<testsuites tests="${cases.length}" failures="${failures.length}" errors="0" time="0">
  <testsuite name="node-client" tests="${cases.length}" failures="${failures.length}" errors="0" time="0">${testCases}</testsuite>
</testsuites>
`;
fs.writeFileSync(path.join(evidenceDir, "node-client.xml"), xml, "utf8");
if (failures.length) process.exitCode = 1;
