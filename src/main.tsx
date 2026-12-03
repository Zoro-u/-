import React, { useEffect, useState } from "react";
import { useVideoPlayer } from "@/lib/video/hooks";
import { createRoot } from "react-dom/client";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  BrainCircuit,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CircleStop,
  Flame,
  Heart,
  KeyRound,
  Pause,
  Play,
  RefreshCw,
  Repeat2,
  Send,
  SkipBack,
  SkipForward,
  Sparkles,
  Terminal,
  Users,
  Volume2,
  X,
  Zap,
} from "lucide-react";
import "./styles.css";

const scenes = [
  { kicker:"THE BOT THAT RUNS THE ROOM", title:"ROSUMI MUSIC BOT", sub:"Music. AI. Absolute control. Powered by Dark Paradise.", tone:"hero" },
  { kicker:"YOUR ENTIRE SOUNDTRACK", title:"PLAY ANYTHING.", sub:"YouTube · Spotify · Apple Music · SoundCloud — directly in Telegram voice chat.", tone:"music" },
  { kicker:"CONTROL THE ENERGY", title:"NO DEAD AIR.", sub:"Back. Pause. Resume. Skip. Stop. Seek.", tone:"controls" },
  { kicker:"THE QUEUE THAT THINKS AHEAD", title:"AUTOPLAY + LOOP", sub:"Related tracks keep the room moving. Loop the one that hits.", tone:"queue" },
  { kicker:"MEET YOUR GROUP'S SECOND BRAIN", title:"ROSUMI MUSIC ASSISTANT", sub:"Groq AI auto-replies in any language. Learns the people behind the usernames.", tone:"ai" },
  { kicker:"BUILT FOR ADMINS", title:"POWER, WITHOUT THE NOISE.", sub:"Moderate. TagAll. Welcome. Nightmode. Notes. Filters.", tone:"admin" },
  { kicker:"EVERYTHING ELSE, TOO", title:"PLAY · CONNECT · PROTECT", sub:"Couples of the Day. Fun games. VC Logger. 24/7 keep-alive.", tone:"final" },
];

const featureGroups = [
  { label:"VOICE CHAT", items:["YouTube / Spotify / Apple Music / SoundCloud","Back · Pause · Resume · Skip · Stop","Seek to any timestamp","Autoplay related tracks","Loop current track"] },
  { label:"INTELLIGENCE", items:["Rosumi Music Assistant · Groq AI","Smart User Profiles for AI memory","Keyword Learning: custom replies"] },
  { label:"GROUP CONTROL", items:["Ban · Mute · Kick · Warn · Promote","TagAll every member","Welcome messages","Nightmode auto-lock"] },
  { label:"UTILITY", items:["Couple of the Day + fun games","Notes & Filters system","VC Logger","24/7 keep-alive · /ping"] },
];

interface SupervisorStatus {
  status: "starting" | "running" | "invalid_token" | "installing_deps" | "stopped" | "error";
  assistantStatus?: "starting" | "connected" | "expired";
  pid: number | null;
  botInfo: { id?: number; username?: string; first_name?: string } | null;
  tokenError: string | null;
  maskedToken: string;
  maskedSession?: string;
  loggerId: string;
  ownerUsername: string;
  logs: string[];
  lastStartedAt: string | null;
}

function Wordmark({ small=false }: {small?:boolean}) {
  return <div className={small ? "wordmark small" : "wordmark"}><span>ROSUMI</span><b>MUSIC BOT</b><i>❤️‍🔥</i></div>;
}

const SCENE_DURATIONS = { s0:7200, s1:7200, s2:7200, s3:7200, s4:7200, s5:7200, s6:7200 };

function App() {
  const { currentScene: scene, setScene } = useVideoPlayer({ durations: SCENE_DURATIONS });
  const current = scenes[scene];
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [botState, setBotState] = useState<SupervisorStatus | null>(null);
  const [newToken, setNewToken] = useState("");
  const [newSession, setNewSession] = useState("");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [autoOpenedInvalid, setAutoOpenedInvalid] = useState(false);

  const fetchStatus = async () => {
    try {
      const resp = await fetch("/api/bot/status");
      if (resp.ok) {
        const data = (await resp.json()) as SupervisorStatus;
        setBotState(data);
        if ((data.status === "invalid_token" || data.assistantStatus === "expired") && !autoOpenedInvalid) {
          setDrawerOpen(true);
          setAutoOpenedInvalid(true);
        }
      }
    } catch {}
  };

  useEffect(() => {
    fetchStatus();
    const timer = setInterval(fetchStatus, 3500);
    return () => clearInterval(timer);
  }, [autoOpenedInvalid]);

  const handleSaveToken = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newToken.trim()) return;
    setBusyAction("token");
    setFeedback(null);
    try {
      const resp = await fetch("/api/bot/token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: newToken.trim() }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        setFeedback({ type: "err", text: data.error || "Token verification failed" });
      } else {
        setFeedback({ type: "ok", text: data.message || "BOT_TOKEN updated and bot starting!" });
        setNewToken("");
        await fetchStatus();
      }
    } catch (err: any) {
      setFeedback({ type: "err", text: err?.message || "Failed to update token" });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSaveSession = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSession.trim()) return;
    setBusyAction("session");
    setFeedback(null);
    try {
      const resp = await fetch("/api/bot/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session: newSession.trim() }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        setFeedback({ type: "err", text: data.error || "Session update failed" });
      } else {
        setFeedback({ type: "ok", text: data.message || "New STRING_SESSION saved and Assistant starting!" });
        setNewSession("");
        await fetchStatus();
      }
    } catch (err: any) {
      setFeedback({ type: "err", text: err?.message || "Failed to update STRING_SESSION" });
    } finally {
      setBusyAction(null);
    }
  };

  const handleRestart = async () => {
    setBusyAction("restart");
    setFeedback(null);
    try {
      const resp = await fetch("/api/bot/restart", { method: "POST" });
      const data = await resp.json();
      setFeedback({ type: "ok", text: data.message || "Bot restart triggered!" });
      setTimeout(fetchStatus, 1200);
    } catch (err: any) {
      setFeedback({ type: "err", text: err?.message || "Restart failed" });
    } finally {
      setBusyAction(null);
    }
  };

  const handleTestLogger = async () => {
    setBusyAction("logger");
    setFeedback(null);
    try {
      const resp = await fetch("/api/bot/test-logger", { method: "POST" });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        setFeedback({ type: "err", text: data.error || "Could not send test message to LOGGER_ID" });
      } else {
        setFeedback({ type: "ok", text: data.message });
      }
    } catch (err: any) {
      setFeedback({ type: "err", text: err?.message || "Logger test failed" });
    } finally {
      setBusyAction(null);
    }
  };

  const statusLabel =
    botState?.status === "running"
      ? `ONLINE · @${botState.botInfo?.username || "RosumiMusicBot"}`
      : botState?.status === "invalid_token"
      ? "TOKEN REQUIRED (401)"
      : botState?.status === "installing_deps"
      ? "INSTALLING PYTHON ENV..."
      : botState?.status === "starting"
      ? "STARTING BOT..."
      : "BOT CONSOLE";

  return <main className="video">
    <div className="noise" />
    <motion.div className="aurora aurora-a" animate={{ x: scene % 2 ? "10vw" : "-5vw", y: scene * -1.5 + "vh", scale: 1 + scene * .04 }} />
    <motion.div className="aurora aurora-b" animate={{ x: scene % 2 ? "-8vw" : "12vw", y: scene * 1.5 + "vh", rotate: scene * 14 }} />
    <div className="grid" />
    <motion.div className="persistent-ring" animate={{ rotate: scene * 42, scale: scene === 0 ? 1.35 : .82, x: scene === 0 ? "29vw" : "68vw", y: scene === 0 ? "25vh" : "56vh" }} />
    <header>
      <Wordmark small />
      <div className="live"><span /> MADE BY DARK PARADISE</div>
      <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
        <button
          onClick={() => setDrawerOpen(true)}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 14px",
            borderRadius: "8px",
            border: botState?.status === "invalid_token" ? "1px solid #ef4444" : "1px solid rgba(255,255,255,0.16)",
            background: botState?.status === "invalid_token" ? "rgba(220, 38, 38, 0.22)" : "rgba(17, 16, 24, 0.85)",
            color: "#fff",
            fontSize: "12px",
            fontWeight: 700,
            letterSpacing: "0.06em",
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          <Terminal size={14} />
          {statusLabel}
        </button>
        <div className="counter">0{scene+1} <em>/ 07</em></div>
      </div>
    </header>
    <AnimatePresence mode="sync">
      <motion.section key={scene} className={`scene ${current.tone}`} initial={{ clipPath:"polygon(0 0, 100% 0, 100% 0, 0 0)", opacity:0 }} animate={{ clipPath:"polygon(0 0, 100% 0, 100% 100%, 0 100%)", opacity:1 }} exit={{ clipPath:"polygon(0 100%, 100% 100%, 100% 100%, 0 100%)", opacity:0 }} transition={{ duration:.85, ease:[.7,0,.2,1] }}>
        <div className="scene-copy">
          <motion.div className="kicker" initial={{ x:-35, opacity:0 }} animate={{ x:0, opacity:1 }} transition={{ delay:.25, duration:.55 }}>{current.kicker}</motion.div>
          <motion.h1 initial={{ y:70, opacity:0, rotateX:35 }} animate={{ y:0, opacity:1, rotateX:0 }} transition={{ delay:.4, duration:.85, ease:[.16,1,.3,1] }}>{current.title}</motion.h1>
          <motion.p initial={{ y:25, opacity:0 }} animate={{ y:0, opacity:1 }} transition={{ delay:.85, duration:.6 }}>{current.sub}</motion.p>
        </div>
        <SceneArt scene={scene} />
      </motion.section>
    </AnimatePresence>
    <footer><div className="progress"><motion.div animate={{ width:`${((scene+1)/scenes.length)*100}%` }} transition={{ duration:.6 }} /></div><div className="footer-label">ROSUMI MUSIC BOT <span>•</span> @Dark_ParadiseX</div><div className="controls"><button onClick={()=>setScene((scene+scenes.length-1)%scenes.length)}><ChevronLeft /></button><button onClick={()=>setScene((scene+1)%scenes.length)}><ChevronRight /></button></div></footer>

    {drawerOpen && (
      <div
        style={{
          position: "fixed",
          inset: 0,
          zIndex: 9999,
          background: "rgba(4, 4, 8, 0.72)",
          backdropFilter: "blur(6px)",
          display: "flex",
          justifyContent: "flex-end",
        }}
        onClick={() => setDrawerOpen(false)}
      >
        <div
          onClick={(e) => e.stopPropagation()}
          style={{
            width: "min(520px, 94vw)",
            height: "100%",
            background: "#0D0C14",
            borderLeft: "1px solid rgba(255,255,255,0.12)",
            padding: "22px",
            display: "flex",
            flexDirection: "column",
            gap: "16px",
            color: "#F8FAFC",
            overflowY: "auto",
            fontFamily: "system-ui, -apple-system, sans-serif",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: "1px solid rgba(255,255,255,0.08)", paddingBottom: "14px" }}>
            <div>
              <div style={{ fontSize: "16px", fontWeight: 700, letterSpacing: "0.03em" }}>ROSUMI BOT LIVE SUPERVISOR</div>
              <div style={{ fontSize: "12px", color: "#94A3B8", marginTop: "2px" }}>
                Logger Group: <code style={{ color: "#E2E8F0" }}>{botState?.loggerId || "-1005738156199"}</code> · Owner: <code style={{ color: "#E2E8F0" }}>{botState?.ownerUsername || "@Dark_ParadiseX"}</code>
              </div>
            </div>
            <button
              onClick={() => setDrawerOpen(false)}
              style={{
                background: "rgba(255,255,255,0.07)",
                border: "1px solid rgba(255,255,255,0.12)",
                color: "#fff",
                borderRadius: "8px",
                padding: "6px",
                cursor: "pointer",
              }}
            >
              <X size={16} />
            </button>
          </div>

          {botState?.status === "invalid_token" && (
            <div
              style={{
                background: "rgba(220, 38, 38, 0.14)",
                border: "1px solid rgba(239, 68, 68, 0.45)",
                borderRadius: "10px",
                padding: "14px",
                display: "flex",
                gap: "12px",
                alignItems: "flex-start",
              }}
            >
              <AlertTriangle size={20} color="#F87171" style={{ flexShrink: 0, marginTop: "2px" }} />
              <div style={{ fontSize: "13px", lineHeight: 1.5 }}>
                <div style={{ fontWeight: 700, color: "#FCA5A5" }}>Telegram Rejected Current BOT_TOKEN (401 Unauthorized)</div>
                <div style={{ color: "#E2E8F0", marginTop: "4px" }}>
                  Purana token (<code>{botState.maskedToken}</code>) @BotFather me revoke/reset ho chuka hai. Niche apna naya <b>BOT_TOKEN</b> paste karke <b>Save &amp; Start Bot</b> dabayein — bot turant online ho jayega aur Logger group me message bhej dega!
                </div>
              </div>
            </div>
          )}

          {botState?.status === "running" && (
            <div
              style={{
                background: "rgba(22, 163, 74, 0.14)",
                border: "1px solid rgba(34, 197, 94, 0.4)",
                borderRadius: "10px",
                padding: "12px 14px",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <CheckCircle2 size={18} color="#4ADE80" />
                <div style={{ fontSize: "13px" }}>
                  <div style={{ fontWeight: 700, color: "#86EFAC" }}>
                    Bot Active: @{botState.botInfo?.username} ({botState.botInfo?.first_name})
                  </div>
                  <div style={{ fontSize: "11px", color: "#CBD5E1" }}>
                    PID: {botState.pid || "Active"} · Token: {botState.maskedToken}
                  </div>
                </div>
              </div>
            </div>
          )}

          {botState?.assistantStatus === "expired" && (
            <div
              style={{
                background: "rgba(245, 158, 11, 0.14)",
                border: "1px solid rgba(245, 158, 11, 0.45)",
                borderRadius: "10px",
                padding: "14px",
                display: "flex",
                gap: "12px",
                alignItems: "flex-start",
              }}
            >
              <AlertTriangle size={20} color="#FBBF24" style={{ flexShrink: 0, marginTop: "2px" }} />
              <div style={{ fontSize: "13px", lineHeight: 1.5 }}>
                <div style={{ fontWeight: 700, color: "#FDE68A" }}>Assistant Session Expired / Duplicated (406)</div>
                <div style={{ color: "#E2E8F0", marginTop: "4px" }}>
                  Purana <code>STRING_SESSION</code> (<code>{botState.maskedSession || "Not Set"}</code>) Telegram server ne invalidate kar diya hai. Niche naya <b>Pyrogram STRING_SESSION</b> paste karke <b>Save Session</b> dabayein, YA Telegram me bot ko DM me <code>/gensession</code> bhejein!
                </div>
              </div>
            </div>
          )}

          <form onSubmit={handleSaveSession} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            <label style={{ fontSize: "12px", fontWeight: 600, color: "#CBD5E1", display: "flex", alignItems: "center", gap: "6px" }}>
              <KeyRound size={14} /> Update Assistant STRING_SESSION (Pyrogram v2)
            </label>
            <div style={{ display: "flex", gap: "8px" }}>
              <input
                type="text"
                value={newSession}
                onChange={(e) => setNewSession(e.target.value)}
                placeholder="Paste new Pyrogram STRING_SESSION here..."
                style={{
                  flex: 1,
                  background: "#161521",
                  border: "1px solid rgba(255,255,255,0.16)",
                  borderRadius: "8px",
                  padding: "10px 12px",
                  color: "#fff",
                  fontSize: "13px",
                  fontFamily: "monospace",
                }}
              />
              <button
                type="submit"
                disabled={busyAction === "session" || !newSession.trim()}
                style={{
                  background: "#10B981",
                  color: "#fff",
                  border: "none",
                  borderRadius: "8px",
                  padding: "10px 16px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                  whiteSpace: "nowrap",
                  opacity: busyAction === "session" || !newSession.trim() ? 0.6 : 1,
                }}
              >
                {busyAction === "session" ? "Connecting..." : "Save Session"}
              </button>
            </div>
          </form>

          <form onSubmit={handleSaveToken} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            <label style={{ fontSize: "12px", fontWeight: 600, color: "#CBD5E1", display: "flex", alignItems: "center", gap: "6px" }}>
              <KeyRound size={14} /> Update Telegram BOT_TOKEN (from @BotFather)
            </label>
            <div style={{ display: "flex", gap: "8px" }}>
              <input
                type="text"
                value={newToken}
                onChange={(e) => setNewToken(e.target.value)}
                placeholder="Paste new BOT_TOKEN (e.g. 9197715171:AAH...)"
                style={{
                  flex: 1,
                  background: "#161521",
                  border: "1px solid rgba(255,255,255,0.16)",
                  borderRadius: "8px",
                  padding: "10px 12px",
                  color: "#fff",
                  fontSize: "13px",
                  fontFamily: "monospace",
                }}
              />
              <button
                type="submit"
                disabled={busyAction === "token" || !newToken.trim()}
                style={{
                  background: "#FF2A6D",
                  color: "#fff",
                  border: "none",
                  borderRadius: "8px",
                  padding: "10px 16px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                  whiteSpace: "nowrap",
                  opacity: busyAction === "token" || !newToken.trim() ? 0.6 : 1,
                }}
              >
                {busyAction === "token" ? "Verifying..." : "Save & Start Bot"}
              </button>
            </div>
          </form>

          <div style={{ display: "flex", gap: "10px" }}>
            <button
              type="button"
              onClick={handleRestart}
              disabled={busyAction !== null}
              style={{
                flex: 1,
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "8px",
                background: "#1E1C2E",
                border: "1px solid rgba(255,255,255,0.14)",
                color: "#fff",
                borderRadius: "8px",
                padding: "10px 12px",
                fontSize: "12px",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              <RefreshCw size={14} />
              {busyAction === "restart" ? "Restarting..." : "Restart Bot Process"}
            </button>
            <button
              type="button"
              onClick={handleTestLogger}
              disabled={busyAction !== null}
              style={{
                flex: 1,
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "8px",
                background: "#1E1C2E",
                border: "1px solid rgba(255,255,255,0.14)",
                color: "#fff",
                borderRadius: "8px",
                padding: "10px 12px",
                fontSize: "12px",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              <Send size={14} />
              {busyAction === "logger" ? "Sending..." : "Test LOGGER_ID Message"}
            </button>
          </div>

          {feedback && (
            <div
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                fontSize: "12px",
                background: feedback.type === "ok" ? "rgba(22, 163, 74, 0.18)" : "rgba(220, 38, 38, 0.18)",
                border: feedback.type === "ok" ? "1px solid rgba(34, 197, 94, 0.4)" : "1px solid rgba(239, 68, 68, 0.4)",
                color: feedback.type === "ok" ? "#86EFAC" : "#FCA5A5",
              }}
            >
              {feedback.text}
            </div>
          )}

          <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: "240px" }}>
            <div style={{ fontSize: "12px", fontWeight: 600, color: "#94A3B8", marginBottom: "6px" }}>
              Live Process &amp; Logger Console Output
            </div>
            <div
              style={{
                flex: 1,
                background: "#07060B",
                border: "1px solid rgba(255,255,255,0.1)",
                borderRadius: "10px",
                padding: "12px",
                fontFamily: "monospace",
                fontSize: "11.5px",
                lineHeight: 1.55,
                color: "#E2E8F0",
                overflowY: "auto",
                maxHeight: "340px",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
              }}
            >
              {botState?.logs && botState.logs.length > 0
                ? botState.logs.join("\n")
                : "Waiting for supervisor logs..."}
            </div>
          </div>
        </div>
      </div>
    )}
  </main>;
}

function SceneArt({scene}:{scene:number}) {
  if (scene===0) return <div className="art hero-art"><motion.div className="heart-core" animate={{ scale:[1,1.08,1], rotate:[-3,3,-3] }} transition={{ duration:2.8, repeat:Infinity }}><Heart fill="currentColor" /></motion.div><div className="eq"><i/><i/><i/><i/><i/><i/><i/><i/><i/></div><div className="orbit orbit-1" /><div className="orbit orbit-2" /></div>;
  if (scene===1) return <div className="art player-art"><div className="album"><img src="https://files.catbox.moe/xsghmf.jpg" alt="Rosumi Music" referrerPolicy="no-referrer" /><span>NOW PLAYING</span><strong>THE ROOM<br/>IS YOURS</strong></div><div className="source-stack"><span>YT</span><span>SP</span><span>AM</span><span>SC</span></div><div className="vinyl" /></div>;
  if (scene===2) return <div className="art controls-art"><div className="control-dial"><div className="dial-track" /><Volume2 /><b>02:41</b></div><div className="control-pills"><span><SkipBack /></span><span><Pause /></span><span className="active"><Play /></span><span><SkipForward /></span><span><CircleStop /></span></div><div className="seek-line"><i /></div></div>;
  if (scene===3) return <div className="art queue-art"><div className="queue-card"><div className="queue-top"><span>UP NEXT</span><Repeat2 /><Zap /></div>{["Midnight City","After Hours","Goosebumps"].map((x,i)=><div className="queue-row" key={x}><b>0{i+1}</b><span>{x}</span><em>{i===0?"PLAYING":"QUEUED"}</em></div>)}</div><div className="autoplay"><Sparkles /> AUTOPLAY ON</div></div>;
  if (scene===4) return <div className="art ai-art"><img src="https://files.catbox.moe/ggza0a.jpg" alt="Dark Paradise AI" referrerPolicy="no-referrer" /><div className="chat-bubbles"><span>what's the vibe tonight?</span><b>Make it loud. 🔥</b><span>अब सही गाना चलाओ</span></div><div className="ai-tag"><BrainCircuit /> GROQ AI <small>70B</small></div></div>;
  if (scene===5) return <div className="art admin-art">{featureGroups.slice(1,3).map((g,i)=><div className="admin-card" key={g.label}><span>{i===0?<Users />:<Sparkles />}</span><b>{g.label}</b>{g.items.slice(0,3).map(x=><small key={x}>✓ {x}</small>)}</div>)}</div>;
  return <div className="art final-art"><div className="feature-cloud">{["/ping","TAGALL","NIGHTMODE","VC LOGGER","NOTES","GAMES"].map((x,i)=><span key={x} style={{"--i":i} as React.CSSProperties}>{x}</span>)}</div><Flame className="final-flame" fill="currentColor" /></div>;
}

createRoot(document.getElementById("root")!).render(<App />);