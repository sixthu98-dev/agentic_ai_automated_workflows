import { createServer } from "node:http";
import { createClient } from "redis";
import { Pool } from "pg";
import { loadConfig } from "./config.js";
import { RedisLoginTransactionStore, RedisSessionStore } from "./infrastructure/redis-stores.js";
import { PostgresIdentityRepository, PostgresAuditSink } from "./infrastructure/postgres-repositories.js";
import { WorkOSSsoAdapter } from "./adapters/workos-sso-adapter.js";
import { createApp } from "./app.js";
async function main() {
  const config = loadConfig();
  const redisClient = createClient({ url: config.redisUrl });
  redisClient.on("error", () => { /* Do not log connection objects or configuration values. */ });
  await redisClient.connect();
  await redisClient.ping();
  const pool = new Pool({ connectionString: config.databaseUrl, max: 10 });
  await pool.query("SELECT 1");
  const sessionStore = new RedisSessionStore(redisClient, {
    prefix: "workos:sessions:", defaultTtlSeconds: config.sessionIdleSeconds
  });
  const transactionStore = new RedisLoginTransactionStore(redisClient, { prefix: "workos:login-transactions:" });
  const identityRepository = new PostgresIdentityRepository(pool);
  const auditSink = new PostgresAuditSink(pool);
  const workosAdapter = new WorkOSSsoAdapter(config);
  const app = createApp({
    config, workosAdapter, transactionStore, sessionStore, identityRepository, auditSink,
    readinessCheck: async () => {
      await redisClient.ping();
      await pool.query("SELECT 1");
    }
  });
  const server = createServer(app);
  server.listen(config.port, () => process.stdout.write("WorkOS SSO runtime listening on port " + config.port + "\n"));
  const shutdown = async () => {
    server.close(async () => {
      await Promise.allSettled([redisClient.quit(), pool.end()]);
      process.exit(0);
    });
  };
  process.on("SIGTERM", shutdown);
  process.on("SIGINT", shutdown);
}
main().catch(() => {
  process.stderr.write("Runtime startup failed; service remains unavailable.\n");
  process.exit(1);
});
