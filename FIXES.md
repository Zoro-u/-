# FIXES — Saare Bugs Ka Record

Ye file har us bug ka record rakhti hai jo fix hua hai, uski asli wajah (root cause),
aur kya badla. Naya bug aaye to yahin add karo.

Repo: `dhruvkumarray3-eng/DHRUV_X_RADHA` · Branch: `main`

---

## 1. Railway Deployment: Bot start hi nahi ho raha tha (SABSE BADA BUG)

### Symptom (jo logs me dikha)

```
[WARNING] - SHUKLAMUSIC - Secondary/duplicate deployment detected (PRIMARY_RUNNER!=1).
Standing by in keep-alive mode so the primary server's STRING_SESSION is never duplicated.
[INFO] - SHUKLAMUSIC - Keep-alive server started on port 8080
```

Bot Telegram pe online nahi aata tha. Koi command kaam nahi karti thi.
Deployment "healthy" dikhta tha (kyunki port 8080 khula tha) par andar se bot
kabhi start hi nahi hota tha.

### Root cause

`SHUKLAMUSIC/__main__.py` ke `init()` me ye guard tha:

```python
if os.environ.get("PRIMARY_RUNNER", "0") != "1":
    LOGGER("SHUKLAMUSIC").warning("Secondary/duplicate deployment detected ...")
    await start_keepalive()
    while True:
        await asyncio.sleep(3600)
```

Default value `"0"` thi. Railway pe `PRIMARY_RUNNER` env var set hi nahi tha,
to condition **hamesha True** ho jaati thi → bot permanently standby me idle.
Ye guard duplicate `STRING_SESSION` se bachne ke liye lagaya gaya tha, par
ulta ye poore bot ko hi band kar deta tha.

### Fix

- **Default ab PRIMARY hai.** Koi env var set karne ki zaroorat nahi.
- Standby mode **explicit opt-in** ban gaya:
  - `SECONDARY_RUNNER=1` → standby
  - ya `PRIMARY_RUNNER=0` → standby
- `start_keepalive()` ab `init()` ke **sabse pehle** chalta hai, taaki Telegram
  login ke dauraan bhi platform ka health check pass hota rahe.
- Login ab **infinite retry** loop me hai (pehle crash ho jaata tha).
- `AUTH_KEY_DUPLICATED` aaye to 60s backoff ke saath retry + clear message.

```python
def _is_secondary_runner() -> bool:
    if os.environ.get("SECONDARY_RUNNER", "0").strip().lower() in {"1", "true", "yes"}:
        return True
    return os.environ.get("PRIMARY_RUNNER", "").strip() == "0"
```

### Deployment rules (yaad rakho)

1. `PRIMARY_RUNNER` ko **unset** rakho (ya `1`). Ab zaroori nahi.
2. **Sirf EK** deployment bot chalaye. Do jagah same `STRING_SESSION` = Telegram
   `AUTH_KEY_DUPLICATED` dega aur dono mar jaayenge.
3. Baaki copies pe `SECONDARY_RUNNER=1` lagao.
4. Change ke baad **redeploy** zaroori hai.

Commit: `60e74b9` · PR: #3 · Merge: `3fb8481`

---

## 2. Autoplay me wahi ek hi gaana repeat ho raha tha

### Root cause

- Played history sirf **memory** me thi → restart pe gayab.
- Sirf **video ID** track hota tha, isliye usi gaane ka doosra upload
  (different ID, same song) filter se nikal jaata tha.

### Fix

- History ab **MongoDB** me persist hoti hai (`autoplaydb`, `history` + `titles`
  dono lists, 60 entries tak bounded).
- Naya title-normalization + similarity system:
  - `normalize_title_key()` — brackets, "official video", "lyrical", "4k",
    "remix" jaise noise words hata deta hai.
  - `_same_song()` — Jaccard token overlap (>= 0.62), subset check,
    first-3-words match, aur single-word titles ke liye
    `difflib.SequenceMatcher` ratio >= 0.82 (spelling variants jaise
    "Raataan" vs "Rataan" bhi pakad leta hai).
- Candidates ab **shuffle** hote hain, fixed order nahi.
- 4-tier source fallback: YouTube Data API → `VideosSearch` → yt-dlp Radio Mix
  → curated 40-song evergreen Hindi/Punjabi pool.

Files: `SHUKLAMUSIC/platforms/Youtube.py`, `SHUKLAMUSIC/utils/database.py`

---

## 3. Autoplay chalta hi nahi tha (queue khaali hote hi bot VC chhod deta tha)

### Root cause

`related_track()` fail hua to code seedha `leave_call()` pe gir jaata tha.

### Fix

- `_autoplay_play()` ab `bool` return karta hai (success/fail).
- Fail hone pe `_autoplay_retry()` background task chalta hai:
  **40 attempts x 15s (~10 min)**, VC me hi rehta hai.
- Autoplay ON hone tak VC **kabhi** nahi chhoda jaata.
- User ne kuch queue kar diya to retry khud band ho jaata hai.
- `change_stream()` ka exception handler bhi autoplay-aware hai — error aaye
  par bhi VC nahi chhodta.

File: `SHUKLAMUSIC/core/call.py`

---

## 4. Assistant gaana khatam hone se pehle VC chhod deta tha

### Root cause

Telegram kabhi-kabhi **premature `StreamEnded`** event bhej deta hai. Purana
guard bahut kamzor tha (`played_sec < 15` + ek single `_recovered` flag), to
15 second ke baad premature event aane par assistant VC chhod deta tha.

### Fix

- `_recover_count` — **3 tak** resume attempts.
- Conditions: `total_sec > 60` **aur** `played_sec < total_sec - 20`
  (yaani gaana genuinely adhura hai).
- Resume `-ss played_sec-1` se hota hai — jahan chhoda tha wahin se.
- `change_stream()` me `if not check: return` — stray event pe kabhi leave nahi.
- `StreamEnded` handler ab missing `stream_type` ko bhi tolerate karta hai.

File: `SHUKLAMUSIC/core/call.py`

---

## 5. VPlay me HD nahi aa raha tha — "fata fata seen" (flashing scenes)

### Root cause

YouTube ka yt-dlp download ka timeout sirf **15 second** tha → wo hamesha fail
hota tha. Fir code Bilibili/Dailymotion pe gir jaata tha jahan title matching
bahut loose thi (unrelated video aa jaata), aur last fallback 1fps thumbnail
slideshow tha — isi se "fata fata seen" dikhta tha.

### Fix

- yt-dlp timeout **15s → 180s**.
- Format string HD-first:
  `bestvideo[height<=1080][vcodec^=avc1]+bestaudio[ext=m4a]/.../best[ext=mp4]/best`
- Cookies support + multiple player clients
  (`tv_embedded,mweb,android,ios,web_safari`), `--js-runtimes node`,
  `--concurrent-fragments 16`, `--retries 5`.
- **ffprobe verification** — `_probe_video()` / `_is_real_video(min_height)`:
  file ka asli resolution check hota hai, thumbnail-slideshow reject ho jaata hai.
- Cache rejection: pehle se pada non-HD file bhi reject hoti hai.
- Bilibili/Dailymotion matching strict: `score >= 6` **ya** `_same_song()` pass.
- Ken-Burns fallback ab **1920x1080, 30fps, smooth zoom** (pehle 1fps tha).
- `_build_stream()` me `FHD_1080p` request, safe fallback `HD_720p`.

File: `SHUKLAMUSIC/platforms/Youtube.py`, `SHUKLAMUSIC/core/call.py`

---

## 6. Logs me darr wala `InvalidGitRepositoryError` spam

### Symptom

```
[INFO] - SHUKLAMUSIC.core.git - Git repo check skipped (InvalidGitRepositoryError)
```

### Fix

- `Repo(search_parent_directories=True)` — parent dirs me bhi repo dhoondhta hai.
- Commit hash properly log hota hai.
- `InvalidGitRepositoryError` ab `debug` level pe (INFO spam khatam).

File: `SHUKLAMUSIC/core/git.py`

---

## 7. "Playback Error — 3 tries ke baad bhi song chalu nahi hua"

### Symptom

Har `/play` pe ye error aata tha:

```
❌ Playback Error
3 tries ke baad bhi song chalu nahi hua.
try: /reboot, VC restart, thodi der baad dobara
```

### Root cause (3 bugs ek saath)

1. **Retry loop bekaar tha.** `join_call()` 3 baar retry karta tha par har baar
   **bilkul wahi stream** banata tha. Deterministic failure (jaise 1080p video
   reject) 3 baar bhi wahi fail hoga — retry ka koi matlab nahi.
2. **`ntgcalls` unpinned tha.** `requirements.txt` me sirf `ntgcalls` tha,
   jabki `py-tgcalls==2.2.0` ko `ntgcalls<3.0.0` chahiye. PyPI pe latest
   `ntgcalls` **3.0.7** hai — API/ABI mismatch se `play()` har baar fail.
3. **`/reboot` asli reboot nahi karta tha.** Sirf queue clear + stream stop.
   PyTgCalls session restart hi nahi hota tha, to toota connection toota hi
   rehta tha aur agli `/play` phir wahi error.

### Fix

- **Fallback ladder** in `join_call()`:
  `FHD 1080p video` → `HD 720p video` → **audio only**, har level pe 2 attempts.
  Video reject ho jaye to bhi gaana **audio me chal jaayega**.
- **`_build_stream(quality=...)`** — `fhd` / `hd` / `audio`, enums safely
  `getattr` se.
- **`_validate_source()`** — play se pehle file exist + size >= 1KB check.
- **Real traceback logging** — `LOGGER.exception()` se asli wajah logs me.
- **`requirements.txt`**: `ntgcalls>=2.1.0,<3.0.0`.
- **`restart_assistant(chat_id)`** — `leave_call` → `stop()` → `start()`.
- **`/reboot` ab sach me restart karta hai** (normal + CMODE chat).
- `add_active_video_chat()` sirf tab jab asli me video chala ho.

Files: `SHUKLAMUSIC/core/call.py`, `SHUKLAMUSIC/plugins/tools/reload.py`,
`requirements.txt`

### Agar phir bhi aaye

Logs me ab asli reason dikhega: `[join_call] ... (quality=fhd, attempt 1/2)`.
Sabse common wajah: **assistant account group me member nahi** ya uske paas
video-chat permission nahi. Assistant ko group me add karke admin banao.

---

## Commit History

| Commit | Kya |
|---|---|
| `ec22316` | Supervisor restart pe single bot process (`pkill`) |
| `db79bb2` | Autoplay repetition + HD VPlay + assistant VC auto-leave |
| `a0bc8d4` | PR #2 merge |
| `60e74b9` | Railway startup fix (PRIMARY_RUNNER gate) + git.py logging |
| `3fb8481` | PR #3 merge |
| `c878146` | FIXES.md add (PR #4) |
| `076152c` | Playback Error fix: quality fallback ladder + ntgcalls pin + real /reboot |

## Deploy Checklist

- [ ] `PRIMARY_RUNNER` unset (ya `1`)
- [ ] Sirf ek deployment bot chala raha hai
- [ ] Baaki copies pe `SECONDARY_RUNNER=1`
- [ ] Redeploy kiya
- [ ] Logs me `Starting Bot...` → `Bot fully started!` dikha
- [ ] `/play` test kiya — assistant VC join karta hai
- [ ] Gaana khatam hone tak assistant VC me rehta hai
- [ ] Autoplay me naye gaane aate hain (repeat nahi)
- [ ] VPlay HD 1080p me chalta hai (flashing nahi)
- [ ] `/play` pe "Playback Error" nahi aata (audio fallback bhi kaam karta hai)
- [ ] `/reboot` ke baad playback recover ho jaata hai
