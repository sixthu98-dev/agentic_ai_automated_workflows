import { createHash, randomBytes } from "node:crypto";
export function createOAuthState() {
  return randomBytes(32).toString("base64url");
}
export function sha256(value) {
  return createHash("sha256").update(String(value), "utf8").digest("hex");
}
export function constantTimeEqual(left, right) {
  if (typeof left !== "string" || typeof right !== "string") return false;
  const a = Buffer.from(left, "utf8");
  const b = Buffer.from(right, "utf8");
  if (a.length !== b.length) return false;
  let mismatch = 0;
  for (let i = 0; i < a.length; i += 1) mismatch |= a[i] ^ b[i];
  return mismatch === 0;
}
