import session from "express-session";
import { sha256 } from "../security/crypto.js";
import { StateBindingError } from "../errors.js";
const CONSUME_TRANSACTION_LUA = [
  "local raw = redis.call('GET', KEYS[1])",
  "if not raw then return {0, ''} end",
  "local tx = cjson.decode(raw)",
  "if tx.sessionBinding ~= ARGV[1] then return {-1, ''} end",
  "if tonumber(tx.expiresAt) <= tonumber(ARGV[2]) then redis.call('DEL', KEYS[1]); return {-2, ''} end",
  "redis.call('DEL', KEYS[1])",
  "return {1, raw}"
].join("\n");
export class RedisSessionStore extends session.Store {
  constructor(client, options = {}) {
    super();
    this.client = client;
    this.prefix = options.prefix || "sso:session:";
    this.defaultTtlSeconds = options.defaultTtlSeconds || 1800;
  }
  key(sessionId) { return this.prefix + sessionId; }
  ttl(sessionData) {
    const maxAge = Number(sessionData && sessionData.cookie && sessionData.cookie.originalMaxAge);
    return Number.isFinite(maxAge) && maxAge > 0 ? Math.max(1, Math.ceil(maxAge / 1000)) : this.defaultTtlSeconds;
  }
  get(sessionId, callback) {
    this.client.get(this.key(sessionId))
      .then((raw) => callback(null, raw ? JSON.parse(raw) : null))
      .catch((error) => callback(error));
  }
  set(sessionId, sessionData, callback = () => {}) {
    this.client.set(this.key(sessionId), JSON.stringify(sessionData), { EX: this.ttl(sessionData) })
      .then(() => callback(null)).catch((error) => callback(error));
  }
  destroy(sessionId, callback = () => {}) {
    this.client.del(this.key(sessionId)).then(() => callback(null)).catch((error) => callback(error));
  }
  touch(sessionId, sessionData, callback = () => {}) {
    this.client.expire(this.key(sessionId), this.ttl(sessionData)).then(() => callback(null)).catch((error) => callback(error));
  }
}
export class RedisLoginTransactionStore {
  constructor(client, options = {}) {
    this.client = client;
    this.prefix = options.prefix || "sso:login-transaction:";
    this.now = options.now || (() => Date.now());
  }
  key(state) { return this.prefix + sha256(state); }
  async create(state, transaction, ttlSeconds) {
    const result = await this.client.set(this.key(state), JSON.stringify(transaction), { EX: ttlSeconds, NX: true });
    if (result !== "OK") throw new Error("Could not create a unique login transaction");
  }
  async consume(state, sessionId) {
    const result = await this.client.eval(CONSUME_TRANSACTION_LUA, {
      keys: [this.key(state)],
      arguments: [sha256(sessionId), String(this.now())]
    });
    const status = Number(result[0]);
    if (status === -1) throw new StateBindingError();
    if (status !== 1) return null;
    return { ...JSON.parse(result[1]), consumed: true };
  }
}
