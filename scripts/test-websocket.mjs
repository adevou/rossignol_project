#!/usr/bin/env node
/**
 * Test WebSocket créneaux Rossignol
 * Usage: node scripts/test-websocket.mjs
 */
import { WebSocket } from "ws";

const API_URL = process.env.API_URL || "http://localhost:4300";
const WS_BASE = process.env.WS_BASE || "ws://localhost:3001";
const SALLE_ID = parseInt(process.env.SALLE_ID || "1", 10);
const TIMEOUT_MS = 15000;

function fail(msg) {
  console.error("FAIL:", msg);
  process.exit(1);
}

function ok(msg) {
  console.log("OK:", msg);
}

async function getToken() {
  const res = await fetch(`${API_URL}/api/v1/ws/subscribe-token?salle_id=${SALLE_ID}`);
  const data = await res.json();
  if (!data.success || !data.data?.token) {
    fail(`Jeton indisponible: ${JSON.stringify(data)}`);
  }
  return data.data;
}

function connectWs(token) {
  const params = new URLSearchParams({
    salle_id: String(SALLE_ID),
    token,
  });
  return new WebSocket(`${WS_BASE}/ws?${params}`);
}

async function publishRedisTestEvent() {
  const password = process.env.REDIS_PASSWORD || "rossignol-redis-2025";
  const message = JSON.stringify({
    event: "creneaux_updated",
    salle_id: SALLE_ID,
    action: "test",
    revision: new Date().toISOString(),
  });

  const { execSync } = await import("child_process");
  execSync(
    `docker compose -f /Users/adevouferaekpeh/dev/rossignol-booking/docker-compose.yml exec -T redis redis-cli -a "${password}" PUBLISH rossignol:creneaux '${message.replace(/'/g, "'\\''")}'`,
    { stdio: "pipe" }
  );
}

async function main() {
  console.log("=== Test WebSocket créneaux ===");
  console.log(`API: ${API_URL} | WS: ${WS_BASE} | Salle: ${SALLE_ID}`);

  const { token, expires_at, ws_url } = await getToken();
  ok(`Jeton obtenu (expire: ${new Date(expires_at * 1000).toISOString()})`);
  ok(`ws_url API: ${ws_url}`);

  const ws = connectWs(token);

  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Timeout connexion WS")), TIMEOUT_MS);

    ws.on("open", () => ok("Connexion WebSocket établie"));

    ws.on("message", (raw) => {
      const payload = JSON.parse(raw.toString());
      console.log("MSG:", JSON.stringify(payload));

      if (payload.event === "connected") {
        ok("Message de bienvenue reçu");
        publishRedisTestEvent()
          .then(() => ok("Événement test publié sur Redis"))
          .catch((err) => reject(err));
        return;
      }

      if (payload.event === "creneaux_updated") {
        ok(`Notification temps réel reçue (action: ${payload.action})`);
        clearTimeout(timer);
        ws.close();
        resolve();
      }
    });

    ws.on("error", (err) => {
      clearTimeout(timer);
      reject(err);
    });

    ws.on("close", (code, reason) => {
      if (code === 4001) {
        clearTimeout(timer);
        reject(new Error(`Connexion refusée: ${reason}`));
      }
    });
  });

  // Test jeton invalide
  const badWs = connectWs("invalid-token");
  await new Promise((resolve) => {
    badWs.on("close", (code) => {
      if (code === 4001) ok("Jeton invalide correctement rejeté (4001)");
      else fail(`Jeton invalide: code inattendu ${code}`);
      resolve();
    });
    badWs.on("error", () => {});
  });

  console.log("\n=== Tous les tests WebSocket passent ===");
}

main().catch((err) => fail(err.message));