import express from "express";
import fs from "fs/promises";
import pino from "pino";
import QRCode from "qrcode";
import makeWASocket, {
  DisconnectReason,
  useMultiFileAuthState,
  fetchLatestBaileysVersion,
} from "@whiskeysockets/baileys";

const PORT = parseInt(process.env.BAILEYS_PORT || "3002", 10);
const API_KEY = process.env.BAILEYS_API_KEY || "change-me-baileys-key";
const AUTH_DIR = process.env.BAILEYS_AUTH_DIR || "./data/auth";
const ODOO_WEBHOOK_URL =
  process.env.ODOO_WEBHOOK_URL || "http://web:8069/api/v1/baileys/incoming";

const logger = pino({ level: process.env.LOG_LEVEL || "info" });

let sock = null;
let linkMode = "qr";
let pendingPairingPhone = null;
let reconnectTimer = null;
let startPromise = null;
let lastQrRaw = null;
let credsSaveEnabled = true;
let activeSaveCreds = null;
let sessionGeneration = 0;
let loggedOutRetries = 0;
const lidPhoneMap = new Map();
const lastReplyJidByContact = new Map();
const lastIncomingByContact = new Map();
const messageStore = new Map();

let connectionState = {
  connected: false,
  phone: null,
  qr_pending: false,
  last_qr: null,
  pairing_pending: false,
  pairing_code: null,
  pairing_phone: null,
  link_mode: "qr",
  last_error: null,
};

function requireApiKey(req, res, next) {
  const key = req.headers["x-api-key"];
  if (key !== API_KEY) {
    return res.status(401).json({ success: false, error: "Unauthorized" });
  }
  next();
}

function normalizeE164Digits(phone) {
  let digits = String(phone || "").replace(/\D/g, "");
  if (digits.startsWith("00")) {
    digits = digits.slice(2);
  }
  return digits;
}

function jidFromPhone(phone) {
  const digits = normalizeE164Digits(phone);
  return `${digits}@s.whatsapp.net`;
}

function digitsLookLikePhone(digits) {
  return Boolean(digits && digits.length >= 8 && digits.length <= 13);
}

function pnToJid(pn) {
  if (!pn) return null;
  if (String(pn).includes("@")) return String(pn);
  const digits = normalizeE164Digits(pn);
  if (!digitsLookLikePhone(digits)) return null;
  return `${digits}@s.whatsapp.net`;
}

function pnToPhone(pn) {
  const jid = pnToJid(pn);
  if (!jid) return null;
  return `+${jid.split("@")[0]}`;
}

function rememberLidMapping(lid, jid, phone = null) {
  if (!lid || !jid) return;
  const entry = { jid, phone };
  lidPhoneMap.set(lid, entry);
  const lidUser = String(lid).split("@")[0];
  if (lidUser) {
    lidPhoneMap.set(lidUser, entry);
  }
  if (phone) {
    logger.info({ lid, jid, phone }, "LID associé à un numéro");
  }
}

function rememberReplyRoute(phone, replyJid, pnJid = null) {
  if (!replyJid) return;
  lastReplyJidByContact.set(replyJid, replyJid);
  const bare = String(replyJid).split("@")[0];
  if (bare) {
    lastReplyJidByContact.set(bare, replyJid);
  }
  if (pnJid) {
    lastReplyJidByContact.set(pnJid, replyJid);
    const pnBare = String(pnJid).split("@")[0];
    if (pnBare) {
      lastReplyJidByContact.set(pnBare, replyJid);
    }
  }
  if (phone) {
    lastReplyJidByContact.set(phone, replyJid);
    const digits = normalizeE164Digits(phone);
    if (digits) {
      lastReplyJidByContact.set(digits, replyJid);
      lastReplyJidByContact.set(`+${digits}`, replyJid);
    }
  }
}

function rememberIncomingContext(phone, replyJid, pnJid, msg) {
  if (!msg) return;
  const remember = (contactKey) => {
    if (!contactKey) return;
    lastIncomingByContact.set(contactKey, msg);
  };
  remember(replyJid);
  remember(pnJid);
  if (phone) {
    remember(phone);
    remember(normalizeE164Digits(phone));
    remember(`+${normalizeE164Digits(phone)}`);
  }
  if (msg.key?.id && msg.key?.remoteJid) {
    messageStore.set(`${msg.key.id}:${msg.key.remoteJid}`, msg);
  }
}

function resolvePnJid(senderPn) {
  if (!senderPn) return null;
  if (String(senderPn).includes("@")) return String(senderPn);
  return pnToJid(senderPn);
}

function resolveIncomingContact(msg) {
  const key = msg.key || {};
  const replyJid = key.remoteJid || key.remoteJidAlt;
  if (!replyJid) {
    return { phone: null, replyJid: null, pnJid: null };
  }

  const senderPn = key.senderPn || key.participantPn;
  const pnJid = resolvePnJid(senderPn);
  let phone = senderPn ? pnToPhone(senderPn) : null;

  if (!phone && key.remoteJidAlt?.endsWith("@s.whatsapp.net")) {
    phone = pnToPhone(key.remoteJidAlt);
  }

  if (!phone && replyJid.endsWith("@s.whatsapp.net")) {
    const digits = replyJid.split("@")[0];
    if (digitsLookLikePhone(digits)) {
      phone = `+${digits}`;
    }
  }

  if (!phone) {
    const mapped =
      lidPhoneMap.get(replyJid) || lidPhoneMap.get(String(replyJid).split("@")[0]);
    if (mapped?.phone) {
      phone = mapped.phone;
    }
  }

  if (pnJid && replyJid.endsWith("@lid")) {
    rememberLidMapping(replyJid, pnJid, phone);
  }

  rememberReplyRoute(phone, replyJid, pnJid);
  rememberIncomingContext(phone, replyJid, pnJid, msg);
  return { phone, replyJid, pnJid };
}

function quotedContextFor(jid, phone) {
  return (
    lastIncomingByContact.get(jid) ||
    (phone ? lastIncomingByContact.get(phone) : null) ||
    (phone ? lastIncomingByContact.get(normalizeE164Digits(phone)) : null) ||
    null
  );
}

function uniqueTargets({ jid, phone, pnJid, quotedMsg }) {
  const targets = [];
  const add = (value) => {
    if (value && !targets.includes(value)) targets.push(value);
  };
  add(jid);
  if (quotedMsg?.key?.remoteJid) add(quotedMsg.key.remoteJid);
  add(pnJid);
  add(resolveOutgoingJid({ phone, jid }));
  return targets;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function deliverReplies({ phone, jid, pnJid, messages, quotedMsg }) {
  if (!sock || !connectionState.connected || !messages?.length) {
    return false;
  }

  const targets = uniqueTargets({ jid, phone, pnJid, quotedMsg });
  const options = quotedMsg ? { quoted: quotedMsg } : {};
  let sentAny = false;

  for (const item of messages) {
    let delivered = false;
    for (const target of targets) {
      try {
        if (item.type === "image") {
          const buffer = await loadImageBuffer(item.image_url, item.image_base64);
          if (!buffer) {
            throw new Error("Image invalide");
          }
          await sock.sendMessage(
            target,
            { image: buffer, caption: item.caption || "" },
            options
          );
        } else {
          await sock.sendMessage(target, { text: item.text || "" }, options);
        }
        delivered = true;
        sentAny = true;
        logger.info({ target, quoted: Boolean(quotedMsg), phone, jid }, "Réponse WhatsApp envoyée");
        break;
      } catch (err) {
        logger.warn({ err, target, phone, jid }, "Tentative réponse WhatsApp échouée");
      }
    }
    if (!delivered) {
      connectionState.last_error =
        "Impossible d'envoyer la réponse WhatsApp (destinataire ou compte restreint)";
      return false;
    }
    if (messages.length > 1) {
      await sleep(400);
    }
  }

  return sentAny;
}

function resolveOutgoingJid({ phone, jid }) {
  if (jid) return jid;
  if (phone) {
    const cached =
      lastReplyJidByContact.get(phone) ||
      lastReplyJidByContact.get(normalizeE164Digits(phone));
    if (cached) return cached;
    return jidFromPhone(phone);
  }
  return null;
}

function resetConnectionState() {
  connectionState.connected = false;
  connectionState.phone = null;
  connectionState.qr_pending = false;
  connectionState.last_qr = null;
  connectionState.pairing_pending = false;
  connectionState.pairing_code = null;
  connectionState.pairing_phone = null;
  connectionState.link_mode = linkMode;
  lastQrRaw = null;
}

function clearPairingState() {
  connectionState.pairing_pending = false;
  connectionState.pairing_code = null;
  connectionState.pairing_phone = null;
  pendingPairingPhone = null;
}

function scheduleReconnect(delayMs, options = {}) {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
  }
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    startWhatsApp(options).catch((err) =>
      logger.error({ err }, "Reconnexion Baileys échouée")
    );
  }, delayMs);
}

function hasRegisteredIdentity(creds) {
  return Boolean(creds?.me?.id);
}

const MAX_LOGGED_OUT_RETRIES = 6;

async function wipeAuthDir() {
  const backupDir = `${AUTH_DIR}.bak.${Date.now()}`;
  try {
    await fs.rename(AUTH_DIR, backupDir);
    await fs.rm(backupDir, { recursive: true, force: true });
  } catch (err) {
    if (err.code !== "ENOENT") {
      await fs.rm(AUTH_DIR, { recursive: true, force: true }).catch(() => {});
    }
  }
  await fs.mkdir(AUTH_DIR, { recursive: true });
}

async function clearAuthDir() {
  credsSaveEnabled = false;
  await closeSocket();
  await new Promise((resolve) => setTimeout(resolve, 800));
  await wipeAuthDir();
  await new Promise((resolve) => setTimeout(resolve, 300));
  try {
    await fs.access(`${AUTH_DIR}/creds.json`);
    logger.warn("creds.json encore présent après effacement - second passage");
    await wipeAuthDir();
    await new Promise((resolve) => setTimeout(resolve, 300));
  } catch {
    // OK: aucun fichier credentials résiduel
  }
  logger.info("Session WhatsApp effacée");
}

async function closeSocket() {
  credsSaveEnabled = false;
  activeSaveCreds = null;
  if (!sock) return;
  const current = sock;
  sock = null;
  sessionGeneration += 1;
  try {
    current.ev.removeAllListeners("connection.update");
    current.ev.removeAllListeners("creds.update");
    current.ev.removeAllListeners("messages.upsert");
    current.end(undefined);
  } catch (err) {
    logger.warn({ err }, "Fermeture socket Baileys");
  }
  await new Promise((resolve) => setTimeout(resolve, 600));
}

async function loadAuthState({ requireFresh = false } = {}) {
  if (!requireFresh) {
    return useMultiFileAuthState(AUTH_DIR);
  }

  for (let attempt = 0; attempt < 5; attempt += 1) {
    const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
    if (!hasRegisteredIdentity(state.creds)) {
      return { state, saveCreds };
    }
    logger.warn(
      { me: state.creds.me?.id, attempt },
      "Credentials résiduelles après effacement - nouvel essai"
    );
    credsSaveEnabled = false;
    await wipeAuthDir();
    await new Promise((resolve) => setTimeout(resolve, 700));
  }

  return useMultiFileAuthState(AUTH_DIR);
}

async function requestPairingCodeForPhone(phoneDigits) {
  if (!sock) {
    throw new Error("Socket WhatsApp non prêt");
  }
  const code = await sock.requestPairingCode(phoneDigits);
  connectionState.pairing_pending = true;
  connectionState.pairing_code = code;
  connectionState.pairing_phone = phoneDigits;
  connectionState.link_mode = "pairing";
  connectionState.qr_pending = false;
  connectionState.last_qr = null;
  lastQrRaw = null;
  connectionState.last_error = null;
  logger.info({ phone: phoneDigits }, "Code de liaison généré");
  return code;
}

function publicStatus() {
  return {
    success: true,
    connected: connectionState.connected,
    phone: connectionState.phone,
    qr_pending: connectionState.qr_pending,
    has_qr: Boolean(connectionState.last_qr),
    pairing_pending: connectionState.pairing_pending,
    pairing_code: connectionState.pairing_code,
    pairing_phone: connectionState.pairing_phone,
    link_mode: connectionState.link_mode,
    last_error: connectionState.last_error,
  };
}

async function notifyOdoo(phone, text, jid = null, quotedMsg = null, pnJid = null) {
  try {
    const response = await fetch(ODOO_WEBHOOK_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Baileys-Defer-Send": "1",
      },
      body: JSON.stringify({ phone, text, jid, pn_jid: pnJid }),
    });
    if (!response.ok) {
      const body = await response.text();
      logger.error({ status: response.status, body, phone, jid }, "Webhook Odoo rejeté");
      return false;
    }

    const payload = await response.json();
    const data = payload.data || payload;
    if (data.messages?.length) {
      const sent = await deliverReplies({
        phone: data.phone || phone,
        jid: data.reply_jid || jid,
        pnJid,
        messages: data.messages,
        quotedMsg,
      });
      if (!sent) {
        logger.error({ phone, jid, pnJid }, "Réponse WhatsApp non délivrée");
      }
      return sent;
    }
    return true;
  } catch (err) {
    logger.error({ err, phone, jid }, "Webhook Odoo échoué");
    return false;
  }
}

async function startWhatsApp(options = {}) {
  if (startPromise) {
    return startPromise;
  }

  const {
    clearAuth = false,
    requireFresh = false,
    pairingPhone = null,
    mode = pairingPhone ? "pairing" : "qr",
  } = options;

  startPromise = (async () => {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }

    credsSaveEnabled = false;
    activeSaveCreds = null;
    await closeSocket();

    const generation = sessionGeneration;

    if (clearAuth) {
      await wipeAuthDir();
      await new Promise((resolve) => setTimeout(resolve, 300));
      logger.info("Session WhatsApp effacée");
    }

    linkMode = mode;
    connectionState.link_mode = linkMode;
    pendingPairingPhone = pairingPhone ? normalizeE164Digits(pairingPhone) : null;

    if (linkMode === "pairing") {
      connectionState.qr_pending = false;
      connectionState.last_qr = null;
      lastQrRaw = null;
    } else {
      clearPairingState();
    }

    const authBundle =
      clearAuth || requireFresh
        ? await loadAuthState({ requireFresh: true })
        : await useMultiFileAuthState(AUTH_DIR);
    const { state, saveCreds } = authBundle;
    const { version } = await fetchLatestBaileysVersion();

    activeSaveCreds = saveCreds;
    credsSaveEnabled = !(clearAuth || requireFresh);

    sock = makeWASocket({
      version,
      auth: state,
      logger,
      syncFullHistory: false,
      markOnlineOnConnect: false,
      browser: ["SEDANA Rossignol", "Chrome", "120.0.0"],
      getMessage: async (key) => {
        if (!key?.id || !key?.remoteJid) return undefined;
        return messageStore.get(`${key.id}:${key.remoteJid}`);
      },
    });

    sock.ev.on("creds.update", () => {
      if (credsSaveEnabled && saveCreds === activeSaveCreds) {
        saveCreds();
      }
    });

    sock.ev.on("connection.update", async (update) => {
      if (generation !== sessionGeneration) {
        return;
      }

      const { connection, lastDisconnect, qr } = update;

      if (qr && linkMode === "qr") {
        credsSaveEnabled = true;
        if (qr !== lastQrRaw) {
          lastQrRaw = qr;
          connectionState.qr_pending = true;
          connectionState.last_qr = await QRCode.toDataURL(qr);
          connectionState.last_error = null;
          logger.info("QR code généré - scannez avec WhatsApp");
        }
      }

      if (
        linkMode === "pairing" &&
        pendingPairingPhone &&
        !connectionState.pairing_code &&
        (connection === "connecting" || qr)
      ) {
        try {
          await requestPairingCodeForPhone(pendingPairingPhone);
          pendingPairingPhone = null;
        } catch (err) {
          connectionState.last_error = String(err.message || err);
          logger.error({ err, phone: pendingPairingPhone }, "Code de liaison échoué");
        }
      }

      if (connection === "open") {
        loggedOutRetries = 0;
        credsSaveEnabled = true;
        connectionState.connected = true;
        connectionState.qr_pending = false;
        connectionState.last_qr = null;
        lastQrRaw = null;
        clearPairingState();
        linkMode = "qr";
        connectionState.link_mode = "qr";
        connectionState.last_error = null;
        const user = sock.user?.id?.split(":")[0];
        connectionState.phone = user ? `+${user}` : null;
        logger.info({ phone: connectionState.phone }, "WhatsApp connecté");
      }

      if (connection === "close") {
        const statusCode = lastDisconnect?.error?.output?.statusCode;
        const errorMessage = lastDisconnect?.error?.message || "Déconnexion WhatsApp";
        connectionState.last_error = errorMessage;

        resetConnectionState();
        connectionState.link_mode = linkMode;

        const loggedOut = statusCode === DisconnectReason.loggedOut;
        const restartRequired = statusCode === DisconnectReason.restartRequired;
        const shouldReconnect = !loggedOut;

        logger.warn({ statusCode, loggedOut, restartRequired }, "WhatsApp déconnecté");

        if (loggedOut) {
          loggedOutRetries += 1;
          credsSaveEnabled = false;
          linkMode = "qr";
          pendingPairingPhone = null;
          clearPairingState();
          connectionState.link_mode = "qr";

          if (loggedOutRetries >= MAX_LOGGED_OUT_RETRIES) {
            connectionState.last_error =
              "Session WhatsApp expirée - scannez un nouveau QR dans la configuration";
            logger.error(
              { retries: loggedOutRetries },
              "Arrêt auto-reconnexion - intervention manuelle requise"
            );
            scheduleReconnect(1500, { clearAuth: true, mode: "qr" });
            loggedOutRetries = 0;
            return;
          }

          const delayMs = Math.min(3000 + loggedOutRetries * 2000, 15000);
          scheduleReconnect(delayMs, { clearAuth: true, mode: "qr" });
        } else if (restartRequired) {
          scheduleReconnect(1500, {
            clearAuth: false,
            mode: linkMode,
            pairingPhone: pendingPairingPhone,
          });
        } else if (shouldReconnect) {
          scheduleReconnect(3000, {
            clearAuth: statusCode === 408,
            mode: linkMode,
            pairingPhone: pendingPairingPhone,
          });
        }
      }
    });

    sock.ev.on("chats.phoneNumberShare", ({ lid, jid }) => {
      const phone = pnToPhone(jid);
      rememberLidMapping(lid, pnToJid(jid) || jid, phone);
    });

    sock.ev.on("messages.update", (updates) => {
      for (const { update } of updates) {
        const code = update?.messageStubParameters?.[0];
        if (code === "463") {
          connectionState.last_error =
            "Compte WhatsApp restreint par Meta (erreur 463) - réessayez plus tard ou reconnectez le numéro";
          logger.error({ code }, "Compte WhatsApp restreint");
        }
      }
    });

    sock.ev.on("messages.upsert", async ({ messages, type }) => {
      if (type !== "notify") return;
      for (const msg of messages) {
        if (msg.key.fromMe) continue;
        const remote = msg.key.remoteJid;
        if (!remote || remote.endsWith("@g.us")) continue;

        const text =
          msg.message?.conversation ||
          msg.message?.extendedTextMessage?.text ||
          msg.message?.buttonsResponseMessage?.selectedDisplayText ||
          msg.message?.listResponseMessage?.title ||
          "";
        if (!text.trim()) continue;

        const { phone, replyJid, pnJid } = resolveIncomingContact(msg);
        if (!phone && !replyJid) continue;

        logger.info(
          {
            phone,
            jid: replyJid,
            pnJid,
            key: {
              remoteJid: msg.key.remoteJid,
              remoteJidAlt: msg.key.remoteJidAlt,
              senderPn: msg.key.senderPn,
              participantPn: msg.key.participantPn,
            },
            text: text.trim(),
          },
          "Message WhatsApp entrant"
        );
        const ok = await notifyOdoo(phone, text.trim(), replyJid, msg, pnJid);
        if (!ok) {
          logger.error({ phone, jid: replyJid, text: text.trim() }, "Webhook Odoo non traité");
        }
      }
    });
  })();

  try {
    await startPromise;
  } finally {
    startPromise = null;
  }
}

const app = express();
app.use(express.json());

app.get("/", (_req, res) => {
  res.type("text").send("sedana-baileys ok\n");
});

app.get("/status", requireApiKey, (_req, res) => {
  res.json(publicStatus());
});

app.get("/qr", requireApiKey, (_req, res) => {
  if (!connectionState.last_qr) {
    return res.status(404).json({ success: false, error: "Pas de QR disponible" });
  }
  res.json({ success: true, qr_data_url: connectionState.last_qr });
});

app.get("/pairing-code", requireApiKey, (_req, res) => {
  if (!connectionState.pairing_code) {
    return res.status(404).json({ success: false, error: "Pas de code de liaison disponible" });
  }
  res.json({
    success: true,
    pairing_code: connectionState.pairing_code,
    phone: connectionState.pairing_phone,
  });
});

app.post("/logout", requireApiKey, async (_req, res) => {
  try {
    loggedOutRetries = 0;
    linkMode = "qr";
    pendingPairingPhone = null;
    await clearAuthDir();
    resetConnectionState();
    connectionState.link_mode = "qr";
    scheduleReconnect(800, { requireFresh: true, mode: "qr" });
    res.json({ success: true, message: "Session réinitialisée - nouveau QR en cours" });
  } catch (err) {
    logger.error({ err }, "Logout Baileys échoué");
    res.status(500).json({ success: false, error: String(err.message || err) });
  }
});

app.post("/pairing-code", requireApiKey, async (req, res) => {
  const { phone } = req.body || {};
  const digits = normalizeE164Digits(phone);

  if (!digits) {
    return res.status(400).json({ success: false, error: "Numéro de téléphone requis" });
  }
  if (connectionState.connected) {
    return res.status(400).json({ success: false, error: "WhatsApp déjà connecté" });
  }

  try {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }

    linkMode = "pairing";
    pendingPairingPhone = digits;
    clearPairingState();
    connectionState.pairing_phone = digits;
    connectionState.link_mode = "pairing";
    connectionState.qr_pending = false;
    connectionState.last_qr = null;
    lastQrRaw = null;

    await startWhatsApp({ clearAuth: true, pairingPhone: digits, mode: "pairing" });

    for (let attempt = 0; attempt < 8 && !connectionState.pairing_code; attempt += 1) {
      if (sock && (pendingPairingPhone || digits)) {
        try {
          await requestPairingCodeForPhone(pendingPairingPhone || digits);
          pendingPairingPhone = null;
          break;
        } catch (err) {
          if (attempt === 7) throw err;
          await new Promise((resolve) => setTimeout(resolve, 800));
        }
      } else {
        await new Promise((resolve) => setTimeout(resolve, 800));
      }
    }

    res.json({
      success: true,
      pairing_code: connectionState.pairing_code,
      phone: digits,
    });
  } catch (err) {
    connectionState.last_error = String(err.message || err);
    logger.error({ err, phone: digits }, "Génération code de liaison échouée");
    res.status(500).json({ success: false, error: String(err.message || err) });
  }
});

app.post("/qr/restart", requireApiKey, async (_req, res) => {
  try {
    loggedOutRetries = 0;
    linkMode = "qr";
    pendingPairingPhone = null;
    clearPairingState();
    await startWhatsApp({ clearAuth: false, mode: "qr" });
    res.json({ success: true, message: "Mode QR relancé" });
  } catch (err) {
    res.status(500).json({ success: false, error: String(err.message || err) });
  }
});

app.post("/send", requireApiKey, async (req, res) => {
  const { phone, text, jid: replyJid } = req.body || {};
  if ((!phone && !replyJid) || !text) {
    return res.status(400).json({ success: false, error: "phone ou jid, et text requis" });
  }
  if (!sock || !connectionState.connected) {
    return res.status(503).json({ success: false, error: "WhatsApp non connecté" });
  }

  try {
    const jid = resolveOutgoingJid({ phone, jid: replyJid });
    if (!jid) {
      return res.status(400).json({ success: false, error: "Destinataire invalide" });
    }
    const quoted = quotedContextFor(jid, phone);
    await sock.sendMessage(jid, { text }, quoted ? { quoted } : {});
    res.json({ success: true, message: "Message envoyé" });
  } catch (err) {
    logger.error({ err, phone, jid: replyJid }, "Envoi WhatsApp échoué");
    res.status(500).json({ success: false, error: String(err.message || err) });
  }
});

async function loadImageBuffer(imageUrl, imageBase64) {
  if (imageBase64) {
    return Buffer.from(imageBase64, "base64");
  }
  if (imageUrl) {
    const response = await fetch(imageUrl);
    if (!response.ok) {
      throw new Error(`Image fetch failed: ${response.status}`);
    }
    return Buffer.from(await response.arrayBuffer());
  }
  return null;
}

app.post("/send-media", requireApiKey, async (req, res) => {
  const { phone, jid: replyJid, image_url, image_base64, caption } = req.body || {};
  if ((!phone && !replyJid) || (!image_url && !image_base64)) {
    return res.status(400).json({
      success: false,
      error: "phone ou jid, et image_url ou image_base64 requis",
    });
  }
  if (!sock || !connectionState.connected) {
    return res.status(503).json({ success: false, error: "WhatsApp non connecté" });
  }

  try {
    const buffer = await loadImageBuffer(image_url, image_base64);
    if (!buffer) {
      return res.status(400).json({ success: false, error: "Image invalide" });
    }
    const jid = resolveOutgoingJid({ phone, jid: replyJid });
    if (!jid) {
      return res.status(400).json({ success: false, error: "Destinataire invalide" });
    }
    const quoted = quotedContextFor(jid, phone);
    await sock.sendMessage(
      jid,
      { image: buffer, caption: caption || "" },
      quoted ? { quoted } : {}
    );
    res.json({ success: true, message: "Image envoyée" });
  } catch (err) {
    logger.error({ err }, "Envoi image WhatsApp échoué");
    res.status(500).json({ success: false, error: String(err.message || err) });
  }
});

app.listen(PORT, "0.0.0.0", () => {
  logger.info(`Baileys service listening on :${PORT}`);
  startWhatsApp({ mode: "qr" }).catch((err) =>
    logger.error({ err }, "Démarrage Baileys échoué")
  );
});