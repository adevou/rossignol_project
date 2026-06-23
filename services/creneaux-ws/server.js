"use strict";

const crypto = require("crypto");
const http = require("http");
const { WebSocketServer } = require("ws");
const Redis = require("ioredis");

const PORT = parseInt(process.env.WS_PORT || "3001", 10);
const SECRET =
  process.env.WS_SECRET_KEY ||
  process.env.JWT_SECRET_KEY ||
  "change-me-in-production";
const REDIS_CHANNEL = "rossignol:creneaux";
const TOKEN_TTL_SECONDS = 300;

function verifyToken(token, expectedSalleId) {
  if (!token) return false;

  try {
    const padded = token + "=".repeat((4 - (token.length % 4)) % 4);
    const decoded = Buffer.from(padded, "base64url").toString("utf8");
    const lastColon = decoded.lastIndexOf(":");
    const payload = decoded.slice(0, lastColon);
    const signature = decoded.slice(lastColon + 1);
    const [salleIdStr, expiresAtStr] = payload.split(":");
    const salleId = parseInt(salleIdStr, 10);
    const expiresAt = parseInt(expiresAtStr, 10);

    if (salleId !== parseInt(expectedSalleId, 10)) return false;
    if (expiresAt < Math.floor(Date.now() / 1000)) return false;

    const expectedSig = crypto
      .createHmac("sha256", SECRET)
      .update(payload)
      .digest("hex");

    if (signature.length !== expectedSig.length) return false;
    return crypto.timingSafeEqual(
      Buffer.from(signature, "utf8"),
      Buffer.from(expectedSig, "utf8")
    );
  } catch {
    return false;
  }
}

const rooms = new Map();

function addClient(salleId, ws) {
  if (!rooms.has(salleId)) {
    rooms.set(salleId, new Set());
  }
  rooms.get(salleId).add(ws);
  ws.salleId = salleId;
}

function removeClient(ws) {
  if (!ws.salleId) return;
  const clients = rooms.get(ws.salleId);
  if (!clients) return;
  clients.delete(ws);
  if (clients.size === 0) {
    rooms.delete(ws.salleId);
  }
}

function broadcast(salleId, message) {
  const clients = rooms.get(salleId);
  if (!clients) return;
  for (const client of clients) {
    if (client.readyState === client.OPEN) {
      client.send(message);
    }
  }
}

const redisSub = new Redis({
  host: process.env.REDIS_HOST || "redis",
  port: parseInt(process.env.REDIS_PORT || "6379", 10),
  password: process.env.REDIS_PASSWORD || undefined,
  lazyConnect: false,
});

redisSub.subscribe(REDIS_CHANNEL, (err) => {
  if (err) {
    console.error("Redis subscribe failed:", err.message);
    process.exit(1);
  }
  console.log(`Subscribed to ${REDIS_CHANNEL}`);
});

redisSub.on("message", (_channel, message) => {
  try {
    const data = JSON.parse(message);
    if (data.salle_id) {
      broadcast(data.salle_id, message);
    }
  } catch (err) {
    console.error("Invalid Redis message:", err.message);
  }
});

const server = http.createServer((_req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("rossignol-creneaux-ws ok\n");
});

const wss = new WebSocketServer({ server, path: "/ws" });

wss.on("connection", (ws, req) => {
  const url = new URL(req.url, "http://localhost");
  const salleId = url.searchParams.get("salle_id");
  const token = url.searchParams.get("token");

  if (!salleId || !verifyToken(token, salleId)) {
    ws.close(4001, "Unauthorized");
    return;
  }

  addClient(parseInt(salleId, 10), ws);

  ws.send(
    JSON.stringify({
      event: "connected",
      salle_id: parseInt(salleId, 10),
      message: "Abonnement créneaux actif",
    })
  );

  ws.on("close", () => removeClient(ws));
  ws.on("error", () => removeClient(ws));
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`WebSocket créneaux listening on :${PORT}/ws`);
});