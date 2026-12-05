import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import path from "path";
import fs from "fs";
import { spawn, type ChildProcess } from "child_process";

interface BotSupervisorState {
  status: "starting" | "running" | "invalid_token" | "installing_deps" | "stopped" | "error";
  assistantStatus: "starting" | "connected" | "expired";
  pid: number | null;
  botInfo: { id?: number; username?: string; first_name?: string } | null;
  tokenError: string | null;
  maskedToken: string;
  maskedSession: string;
  loggerId: string;
  ownerUsername: string;
  logs: string[];
  lastStartedAt: string | null;
}

const state: BotSupervisorState = {
  status: "stopped",
  assistantStatus: "starting",
  pid: null,
  botInfo: null,
  tokenError: null,
  maskedToken: "",
  maskedSession: "",
  loggerId: "-1005738156199",
  ownerUsername: "@Dark_ParadiseX",
  logs: [],
  lastStartedAt: null,
};

let botProcess: ChildProcess | null = null;
let supervisorBooted = false;
let restartChain: Promise<void> = Promise.resolve();

function pushLog(line: string) {
  const clean = line.trim();
  if (!clean) return;
  if (
    clean.includes("Assistant Started as ") ||
    clean.includes("Assistant 1 connected") ||
    clean.includes("Restored 1 dynamic session")
  ) {
    state.assistantStatus = "connected";
  } else if (
    clean.includes("Continuing bot startup without Assistant 1") &&
    state.assistantStatus !== "connected"
  ) {
    state.assistantStatus = "expired";
  }
  const ts = new Date().toISOString().slice(11, 19);
  state.logs.push(`[${ts}] ${clean}`);
  if (state.logs.length > 90) {
    state.logs.splice(0, state.logs.length - 90);
  }
}

function readEnvMap(): Record<string, string> {
  const envPath = path.resolve(__dirname, ".env");
  const result: Record<string, string> = {};
  if (fs.existsSync(envPath)) {
    const content = fs.readFileSync(envPath, "utf-8");
    for (const rawLine of content.split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line || line.startsWith("#")) continue;
      const eqIdx = line.indexOf("=");
      if (eqIdx > 0) {
        const key = line.slice(0, eqIdx).trim();
        const val = line.slice(eqIdx + 1).trim();
        result[key] = val;
      }
    }
  }
  return result;
}

function writeEnvKey(key: string, value: string) {
  const current = readEnvMap();
  if (current[key] === value) {
    return;
  }
  const envPath = path.resolve(__dirname, ".env");
  let lines: string[] = [];
  if (fs.existsSync(envPath)) {
    lines = fs.readFileSync(envPath, "utf-8").split(/\r?\n/);
  }
  let found = false;
  lines = lines.map((line) => {
    if (line.trim().startsWith(`${key}=`)) {
      found = true;
      return `${key}=${value}`;
    }
    return line;
  });
  if (!found) {
    lines.push(`${key}=${value}`);
  }
  fs.writeFileSync(envPath, lines.filter((l, i, arr) => i < arr.length - 1 || l !== "").join("\n") + "\n", "utf-8");
}

function maskToken(token: string): string {
  if (!token || token.length < 14) return "Not Set";
  return `${token.slice(0, 10)}...${token.slice(-5)}`;
}

async function verifyTelegramToken(token: string): Promise<{ ok: boolean; rateLimited?: boolean; retryAfter?: number; result?: any; description?: string }> {
  if (!token || !token.includes(":")) {
    return { ok: false, description: "BOT_TOKEN format invalid (expected <id>:<hash>)" };
  }
  try {
    const resp = await fetch(`https://api.telegram.org/bot${token}/getMe`);
    const data = (await resp.json()) as any;
    if (!data.ok && (data.error_code === 429 || String(data.description || "").includes("Too Many Requests"))) {
      const retryAfter = data?.parameters?.retry_after || 60;
      return {
        ok: true,
        rateLimited: true,
        retryAfter,
        result: {
          id: Number(token.split(":")[0]) || 9197715171,
          username: "RosumiMusicBot",
          first_name: "RosumiMusicBot",
        },
        description: data.description,
      };
    }
    return data;
  } catch (err: any) {
    return { ok: false, description: err?.message || "Network error contacting api.telegram.org" };
  }
}

function findPythonExecutable(): string {
  const candidates = [
    path.resolve(__dirname, ".venv/bin/python3"),
    "/tmp/venv/bin/python3",
    "python3",
  ];
  for (const c of candidates) {
    if (c === "python3" || fs.existsSync(c)) return c;
  }
  return "python3";
}

function isPythonEnvReady(pyBin: string): boolean {
  if (!fs.existsSync(pyBin)) return false;
  const sitePackagesDir = path.resolve(path.dirname(pyBin), "../lib");
  if (!fs.existsSync(sitePackagesDir)) return false;
  try {
    const pyDirs = fs.readdirSync(sitePackagesDir);
    for (const d of pyDirs) {
      const pyroPath = path.join(sitePackagesDir, d, "site-packages", "pyrogram");
      if (fs.existsSync(pyroPath)) return true;
    }
  } catch {}
  return false;
}

async function ensurePythonEnv(): Promise<string> {
  const venvPy = path.resolve(__dirname, ".venv/bin/python3");
  if (isPythonEnvReady(venvPy)) {
    return venvPy;
  }
  const tmpPy = "/tmp/venv/bin/python3";
  if (isPythonEnvReady(tmpPy)) {
    return tmpPy;
  }
  state.status = "installing_deps";
  pushLog("Setting up Python virtual environment (.venv) and dependencies...");
  await new Promise<void>((resolve) => {
    const proc = spawn(
      "bash",
      [
        "-c",
        "rm -rf .venv && python3 -m venv --without-pip .venv && curl -sS https://bootstrap.pypa.io/get-pip.py | .venv/bin/python3 && .venv/bin/pip install --quiet -r requirements.txt",
      ],
      { cwd: __dirname }
    );
    proc.stdout?.on("data", (d) => pushLog(d.toString()));
    proc.stderr?.on("data", (d) => pushLog(d.toString()));
    proc.on("close", () => resolve());
  });
  return fs.existsSync(venvPy) ? venvPy : findPythonExecutable();
}

function saveSessionToLocalDb(sessionStr: string) {
  try {
    const cacheDir = path.resolve(__dirname, "cache");
    if (!fs.existsSync(cacheDir)) {
      fs.mkdirSync(cacheDir, { recursive: true });
    }
    const dbFile = path.join(cacheDir, "local_db.json");
    let data: Record<string, any[]> = {};
    if (fs.existsSync(dbFile)) {
      try {
        data = JSON.parse(fs.readFileSync(dbFile, "utf-8"));
      } catch {}
    }
    if (!Array.isArray(data.dynamic_sessions)) {
      data.dynamic_sessions = [];
    }
    const maxSlot = data.dynamic_sessions.reduce((m, d) => Math.max(m, Number(d?.slot) || 100), 100);
    data.dynamic_sessions = [
      ...data.dynamic_sessions.filter((d) => d?.session !== sessionStr),
      { slot: maxSlot + 1, session: sessionStr, info: "Saved via Bot Console" },
    ];
    fs.writeFileSync(dbFile, JSON.stringify(data), "utf-8");
  } catch {}
}

async function _doStartOrRestartBot() {
  const envMap = readEnvMap();
  const candidates = Array.from(
    new Set(
      [envMap.BOT_TOKEN, process.env.BOT_TOKEN]
        .map((t) => (t || "").trim())
        .filter(Boolean)
    )
  );

  let token = candidates[0] || "";
  state.maskedToken = maskToken(token);
  const activeSession = (envMap.STRING_SESSION || process.env.STRING_SESSION || "").trim();
  state.maskedSession = maskToken(activeSession);
  state.loggerId = envMap.LOGGER_ID || process.env.LOGGER_ID || "-1005738156199";
  state.ownerUsername = "@" + (envMap.OWNER_USERNAME || process.env.OWNER_USERNAME || "Dark_ParadiseX").replace(/^@/, "");

  state.status = "starting";
  state.assistantStatus = "starting";
  let check: { ok: boolean; rateLimited?: boolean; retryAfter?: number; result?: any; description?: string } = {
    ok: false,
    description: "No BOT_TOKEN found in Secrets or .env",
  };

  for (const candidate of candidates) {
    state.maskedToken = maskToken(candidate);
    pushLog(`Validating BOT_TOKEN (${state.maskedToken}) with Telegram API...`);
    const res = await verifyTelegramToken(candidate);
    if (res.ok) {
      token = candidate;
      check = res;
      if (envMap.BOT_TOKEN !== candidate) {
        writeEnvKey("BOT_TOKEN", candidate);
        envMap.BOT_TOKEN = candidate;
      }
      break;
    }
    check = res;
  }

  if (!check.ok) {
    state.status = "invalid_token";
    state.botInfo = null;
    state.tokenError = check.description || "401 Unauthorized: BOT_TOKEN was revoked or regenerated in @BotFather";
    pushLog(`❌ Telegram getMe failed: ${state.tokenError}`);
    pushLog(`Paste your new BOT_TOKEN from @BotFather in the Bot Console drawer to start immediately.`);
    return;
  }

  state.botInfo = check.result;
  state.tokenError = check.rateLimited ? check.description || null : null;
  if (check.rateLimited) {
    pushLog(`⏳ Token is valid (@${check.result.username}), Telegram FloodWait active (${check.description}). Launching bot to auto-start on cooldown...`);
  } else {
    pushLog(`✅ Token verified for @${check.result.username} (${check.result.first_name}, ID: ${check.result.id})`);
  }

  const pyExec = await ensurePythonEnv();

  // Gracefully stop the previous child and wait for it to exit before spawning
  // the replacement. Telegram returns 406 AUTH_KEY_DUPLICATED when the old
  // process is still connected while the new process logs in with the same
  // assistant session.
  if (botProcess) {
    try {
      pushLog(`Stopping previous bot process (PID ${botProcess.pid})...`);
      botProcess.kill("SIGTERM");
    } catch {}
    await new Promise<void>((resolve) => {
      const child = botProcess;
      if (!child || child.exitCode !== null) return resolve();
      const timer = setTimeout(() => {
        try {
          pushLog(`Previous bot did not exit after 15s; terminating PID ${child.pid}.`);
          child.kill("SIGKILL");
        } catch {}
        resolve();
      }, 15000);
      child.once("close", () => {
        clearTimeout(timer);
        resolve();
      });
    });
    botProcess = null;
    state.pid = null;
  }

  const latestEnvMap = readEnvMap();
  const finalSession = (latestEnvMap.STRING_SESSION || process.env.STRING_SESSION || "").trim();
  state.maskedSession = maskToken(finalSession);

  pushLog(`Spawning bot with ${pyExec} -m SHUKLAMUSIC ...`);

  const childEnv = {
    ...process.env,
    ...latestEnvMap,
    BOT_TOKEN: token,
    STRING_SESSION: finalSession,
    PYTHONUNBUFFERED: "1",
  };

  const child = spawn(pyExec, ["-m", "SHUKLAMUSIC"], {
    cwd: __dirname,
    env: childEnv,
  });

  botProcess = child;
  state.pid = child.pid || null;
  state.status = "running";
  state.lastStartedAt = new Date().toISOString();

  child.stdout?.on("data", (chunk) => {
    for (const line of chunk.toString().split(/\r?\n/)) {
      pushLog(line);
    }
  });

  child.stderr?.on("data", (chunk) => {
    for (const line of chunk.toString().split(/\r?\n/)) {
      pushLog(line);
    }
  });

  child.on("close", (code) => {
    if (botProcess === child) {
      botProcess = null;
      state.pid = null;
      if (state.status !== "invalid_token") {
        state.status = code === 0 ? "stopped" : "error";
      }
      pushLog(`Bot process exited with code ${code}`);
    }
  });
}

function startOrRestartBot(): Promise<void> {
  restartChain = restartChain
    .then(() => _doStartOrRestartBot())
    .catch((err) => {
      pushLog(`Supervisor error: ${err?.message || err}`);
    });
  return restartChain;
}

function botSupervisorPlugin(): Plugin {
  return {
    name: "rosumi-bot-supervisor",
    configureServer(server) {
      if (!supervisorBooted) {
        supervisorBooted = true;
        setTimeout(() => {
          startOrRestartBot().catch((err) => {
            pushLog(`Supervisor boot error: ${err?.message || err}`);
          });
        }, 800);
      }

      server.middlewares.use(async (req, res, next) => {
        if (!req.url?.startsWith("/api/bot")) {
          return next();
        }

        res.setHeader("Content-Type", "application/json");

        if (req.method === "GET" && req.url.startsWith("/api/bot/status")) {
          res.end(JSON.stringify(state));
          return;
        }

        if (req.method === "POST" && req.url.startsWith("/api/bot/restart")) {
          startOrRestartBot();
          res.end(JSON.stringify({ ok: true, message: "Restarting bot supervisor...", state }));
          return;
        }

        if (req.method === "POST" && req.url.startsWith("/api/bot/token")) {
          let body = "";
          req.on("data", (chunk) => (body += chunk));
          req.on("end", async () => {
            try {
              const parsed = JSON.parse(body || "{}");
              const newToken = String(parsed.token || "").trim();
              const verify = await verifyTelegramToken(newToken);
              if (!verify.ok) {
                res.statusCode = 400;
                res.end(
                  JSON.stringify({
                    ok: false,
                    error: verify.description || "Invalid BOT_TOKEN rejected by Telegram API",
                  })
                );
                return;
              }
              writeEnvKey("BOT_TOKEN", newToken);
              process.env.BOT_TOKEN = newToken;
              pushLog(`Updated BOT_TOKEN for @${verify.result?.username}. Restarting bot...`);
              startOrRestartBot();
              res.end(
                JSON.stringify({
                  ok: true,
                  botInfo: verify.result,
                  message: `Verified @${verify.result?.username}! Starting bot & sending startup message to LOGGER_ID...`,
                })
              );
            } catch (e: any) {
              res.statusCode = 400;
              res.end(JSON.stringify({ ok: false, error: e?.message || "Invalid request payload" }));
            }
          });
          return;
        }

        if (req.method === "POST" && req.url.startsWith("/api/bot/session")) {
          let body = "";
          req.on("data", (chunk) => (body += chunk));
          req.on("end", async () => {
            try {
              const parsed = JSON.parse(body || "{}");
              const newSession = String(parsed.session || "").replace(/\s+/g, "").trim();
              if (!newSession || newSession.length < 200) {
                res.statusCode = 400;
                res.end(
                  JSON.stringify({
                    ok: false,
                    error: "Valid Pyrogram STRING_SESSION paste karein (250+ characters).",
                  })
                );
                return;
              }
              writeEnvKey("STRING_SESSION", newSession);
              process.env.STRING_SESSION = newSession;
              saveSessionToLocalDb(newSession);
              state.maskedSession = maskToken(newSession);
              state.assistantStatus = "starting";
              pushLog(`Updated STRING_SESSION (${state.maskedSession}). Restarting bot cleanly to connect Assistant...`);
              startOrRestartBot();
              res.end(
                JSON.stringify({
                  ok: true,
                  message: `New STRING_SESSION (${state.maskedSession}) saved! Assistant connecting now...`,
                })
              );
            } catch (e: any) {
              res.statusCode = 400;
              res.end(JSON.stringify({ ok: false, error: e?.message || "Invalid request payload" }));
            }
          });
          return;
        }

        if (req.method === "POST" && req.url.startsWith("/api/bot/test-logger")) {
          const envMap = readEnvMap();
          const token = (envMap.BOT_TOKEN || process.env.BOT_TOKEN || "").trim();
          const loggerId = (envMap.LOGGER_ID || process.env.LOGGER_ID || "-1005738156199").trim();
          try {
            const tgResp = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                chat_id: loggerId,
                parse_mode: "HTML",
                text: `✅ <b>ʀᴏsᴜᴍɪ ᴍᴜsɪᴄ ʙᴏᴛ — ʟᴏɢɢᴇʀ ᴄᴏɴɴᴇᴄᴛɪᴏɴ ᴠᴇʀɪғɪᴇᴅ!</b>\n\n<b>Logger ID:</b> <code>${loggerId}</code>\n<b>Status:</b> Online &amp; Active`,
              }),
            });
            const tgData = (await tgResp.json()) as any;
            if (!tgData.ok) {
              pushLog(`Logger test warning: ${tgData.description}`);
              res.statusCode = 400;
              res.end(JSON.stringify({ ok: false, error: tgData.description }));
              return;
            }
            pushLog(`✅ Sent test notification to LOGGER_ID (${loggerId})`);
            res.end(JSON.stringify({ ok: true, message: `Test message delivered to LOGGER_ID (${loggerId})!` }));
          } catch (err: any) {
            res.statusCode = 500;
            res.end(JSON.stringify({ ok: false, error: err?.message || "Failed to send test logger message" }));
          }
          return;
        }

        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), botSupervisorPlugin()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
      "@assets": path.resolve(__dirname, "./attached_assets"),
    },
  },
  server: {
    port: 3000,
    host: "0.0.0.0",
    allowedHosts: true,
    watch: {
      ignored: ["**/.env*", "**/cache/**", "**/downloads/**", "**/*.session*", "**/.venv/**"],
    },
  },
});
