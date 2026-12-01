# -----------------------------------------------
# 🔸 Rosumi Music — Group Games Plugin (v2)
# 🔹 Dice Battle · Number Bomb · Russian Roulette
# 🔹 Coin Flip · Slot Machine · Guess Number · Trivia
# -----------------------------------------------
import asyncio
import random
import time

from pyrogram import filters
from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from SHUKLAMUSIC import app
from config import BANNED_USERS

NL = chr(10)

# ── emoji IDs ──
_E_DICE = 6073371665381724173
_E_BOMB = 5978715546865112655
_E_GUN = 6073117703965511893
_E_JOIN = 6269140848873574815
_E_ROLL = 5978869985299142389
_E_STAR = 6271653280187684816

# ── in-memory game state ──
_dice_games = {}
_bomb_games = {}
_roulette_games = {}
_guess_games = {}
_trivia_games = {}

STALE = 1800  # seconds before an abandoned game is garbage-collected


# ═════════════════════════════════════════════════════════════
#   HELPERS
# ═════════════════════════════════════════════════════════════

def _sc(text: str) -> str:
    table = str.maketrans(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
        "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘqʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘqʀsᴛᴜᴠᴡxʏᴢ0123456789",
    )
    return text.translate(table)


def _bar(title: str, emoji: str = "🎮") -> str:
    return f"""
╭━━━━━━━━━━━━━━━━━━━━━━━━╮
   {emoji} <b>{title}</b>
╰━━━━━━━━━━━━━━━━━━━━━━━━╯""".strip()


def _medal(i: int) -> str:
    return {0: "🥇", 1: "🥈", 2: "🥉"}.get(i, f"<b>{i + 1}.</b>")


def _cleanup(stale_after: int = STALE) -> None:
    """Drop abandoned games so the dicts never leak memory."""
    now = time.time()
    for store in (
        _dice_games,
        _bomb_games,
        _roulette_games,
        _guess_games,
        _trivia_games,
    ):
        dead = [k for k, v in store.items() if now - v.get("start_time", now) > stale_after]
        for k in dead:
            store.pop(k, None)


async def _safe_edit(msg, text: str, kb=None) -> None:
    if msg is None:
        return
    try:
        await msg.edit_text(text, reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        pass


async def _safe_answer(cq, text: str = None, alert: bool = False) -> None:
    try:
        await cq.answer(text, show_alert=alert)
    except Exception:
        pass


def _name_of(user) -> str:
    return (getattr(user, "first_name", None) or "Player")[:32]


# ═════════════════════════════════════════════════════════════
#   HELP PANEL
# ═════════════════════════════════════════════════════════════

GAMES_HELP = f"""
{_bar("ɢᴀᴍᴇs ᴢᴏɴᴇ", "🎮")}

🎲 <b>ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ</b>
   <code>/dicebattle</code> — sᴀʙsᴇ ʜɪɢʜ ʀᴏʟʟ ᴊɪᴛᴇɢᴀ

💣 <b>ɴᴜᴍʙᴇʀ ʙᴏᴍʙ</b>
   <code>/bomb</code> — ʙᴏᴍʙ sᴇ ʙᴀᴄʜᴏ, ᴀᴀᴋʜɪʀ ᴛᴀᴋ ʙᴀᴄʜɴᴇ ᴡᴀʟᴀ ᴊɪᴛᴇɢᴀ

🔫 <b>ʀᴜssɪᴀɴ ʀᴏᴜʟᴇᴛᴛᴇ</b>
   <code>/roulette</code> — 1/6 ᴄʜᴀɴᴄᴇ, ᴋɪsᴍᴀᴛ ᴋᴀ ɪᴍᴛɪʜᴀᴀɴ

🪙 <b>ᴄᴏɪɴ ꜰʟɪᴘ</b>
   <code>/coinflip</code> · <code>/flip</code> · <code>/toss</code>
   <code>/coinflip heads</code> — ᴘᴇʜʟᴇ sᴇ ɢᴜᴇss ᴋᴀʀᴏ

🎰 <b>sʟᴏᴛ ᴍᴀᴄʜɪɴᴇ</b>
   <code>/slot</code> · <code>/spin</code> — 777 = x50 ᴊᴀᴄᴋᴘᴏᴛ

🔢 <b>ɢᴜᴇss ᴛʜᴇ ɴᴜᴍʙᴇʀ</b>
   <code>/guess</code> — 1 sᴇ 100, 7 ᴄʜᴀɴᴄᴇs
   <code>/guess stop</code> — ɢᴀᴍᴇ ʀᴏᴋᴏ

🧠 <b>ᴛʀɪᴠɪᴀ</b>
   <code>/trivia</code> · <code>/quiz</code> — 20 sᴇᴄᴏɴᴅ, 4 ᴏᴘᴛɪᴏɴs

📊 <b>sᴛᴀᴛs</b>
   <code>/gamestats</code> — ᴀᴄᴛɪᴠᴇ ɢᴀᴍᴇs ᴋɪ ʟɪsᴛ

❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>
"""


@app.on_message(filters.command(["games", "gamehelp", "game"]) & ~BANNED_USERS)
async def games_help(client, message: Message):
    await message.reply_text(GAMES_HELP, disable_web_page_preview=True)


@app.on_message(filters.command(["gamestats", "gameinfo"]) & filters.group & ~BANNED_USERS)
async def game_stats(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    rows = []
    if chat_id in _dice_games:
        rows.append(f"🎲 ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ — {len(_dice_games[chat_id]['players'])} ᴘʟᴀʏᴇʀs")
    if chat_id in _bomb_games:
        g = _bomb_games[chat_id]
        rows.append(f"💣 ɴᴜᴍʙᴇʀ ʙᴏᴍʙ — {len(g['alive'])} ᴀʟɪᴠᴇ")
    if chat_id in _roulette_games:
        g = _roulette_games[chat_id]
        rows.append(f"🔫 ʀᴏᴜʟᴇᴛᴛᴇ — {len(g['alive'])} ᴀʟɪᴠᴇ, ᴄʜᴀᴍʙᴇʀ {g['chamber']}/6")
    if chat_id in _guess_games:
        g = _guess_games[chat_id]
        rows.append(f"🔢 ɢᴜᴇss — {g['tries']}/{g['max']} ᴛʀɪᴇs")
    if chat_id in _trivia_games:
        rows.append("🧠 ᴛʀɪᴠɪᴀ — ᴄʜᴀʟ ʀᴀʜᴀ ʜᴀɪ")

    if not rows:
        body = "😴 <i>ɪs ɢʀᴏᴜᴘ ᴍᴇɪɴ ᴀʙʜɪ ᴋᴏɪ ɢᴀᴍᴇ ɴᴀʜɪ ᴄʜᴀʟ ʀᴀʜᴀ.</i>"
    else:
        body = NL.join("┃ " + r for r in rows)

    await message.reply_text(
        f"{_bar('ᴀᴄᴛɪᴠᴇ ɢᴀᴍᴇs', '📊')}{NL}{NL}{body}{NL}{NL}"
        f"👉 <code>/games</code> — sᴀᴀʀᴇ ɢᴀᴍᴇs ᴋɪ ʟɪsᴛ",
        disable_web_page_preview=True,
    )


# ═════════════════════════════════════════════════════════════
#   🎲  DICE BATTLE
# ═════════════════════════════════════════════════════════════

def _dice_kb(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text="🎲 ʀᴏʟʟ ᴛᴏ ᴊᴏɪɴ",
                    callback_data=f"dice_join_{chat_id}",
                    style=ButtonStyle.SUCCESS,
                    icon_custom_emoji_id=_E_DICE,
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏁 ꜰɪɴɪsʜ & sʜᴏᴡ ᴡɪɴɴᴇʀ",
                    callback_data=f"dice_end_{chat_id}",
                    style=ButtonStyle.PRIMARY,
                    icon_custom_emoji_id=_E_STAR,
                )
            ],
        ]
    )


def _dice_board(game: dict) -> str:
    players = game["players"]
    if not players:
        board = "😴 <i>ᴀʙʜɪ ᴛᴀᴋ ᴋᴏɪ ɴᴀʜɪ ᴀᴀʏᴀ — ᴘᴇʜʟᴀ ʀᴏʟʟ ᴛᴜᴍʜᴀʀᴀ!</i>"
    else:
        ranking = sorted(players.items(), key=lambda x: -x[1]["roll"])
        board = NL.join(
            f"{_medal(i)} {p['name']} — <b>{p['roll']}</b>"
            for i, (pid, p) in enumerate(ranking)
        )
    return (
        f"{_bar('ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ ʀᴏʏᴀʟᴇ', '🎲')}{NL}{NL}"
        f"👥 <b>ᴊᴏɪɴᴇᴅ :</b> {len(players)}{NL}{NL}"
        f"{board}{NL}{NL}"
        f"👇 <i>ɴɪᴄʜᴇ ʀᴏʟʟ ᴋᴀʀᴏ ᴀᴜʀ ᴋʜᴇʟ ᴍᴇɪɴ ᴀᴀᴏ!</i>"
    )


@app.on_message(filters.command(["dicebattle", "diceroll"]) & filters.group & ~BANNED_USERS)
async def start_dice_battle(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    if chat_id in _dice_games:
        return await message.reply_text(
            f"🎲 <b>{_sc('A Dice Battle is already running!')}</b>{NL}"
            f"<i>ᴘᴇʜʟᴇ ᴡᴀʟᴀ ᴋʜᴀᴛᴀᴍ ᴋᴀʀᴏ ʏᴀ ʀᴜᴋᴏ.</i>"
        )

    _dice_games[chat_id] = {"players": {}, "phase": "joining", "start_time": time.time()}
    await message.reply_text(
        f"{_bar('ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ ʀᴏʏᴀʟᴇ', '🎲')}{NL}{NL}"
        f"🎯 <b>ᴋᴀɪsᴇ ᴋʜᴇʟɴᴀ ʜᴀɪ?</b>{NL}"
        f"┏━━━━━━━━━━━━━━━━━━━┓{NL}"
        f"┃ 1️⃣  ɴɪᴄʜᴇ ʙᴜᴛᴛᴏɴ ᴅᴀʙᴀᴏ{NL}"
        f"┃ 2️⃣  ᴛᴜᴍʜᴀʀᴀ ᴅɪᴄᴇ ʀᴏʟʟ ʜᴏ ᴊᴀʏᴇɢᴀ{NL}"
        f"┃ 3️⃣  sᴀʙsᴇ ʜɪɢʜ ʀᴏʟʟ = ᴡɪɴɴᴇʀ 🏆{NL}"
        f"┗━━━━━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"👥 <b>ᴊᴏɪɴᴇᴅ :</b> 0{NL}{NL}"
        f"👇 <i>ʀᴏʟʟ ᴋᴀʀᴏ ᴀᴜʀ ᴋʜᴇʟ ᴍᴇɪɴ ᴀᴀᴏ!</i>",
        reply_markup=_dice_kb(chat_id),
        disable_web_page_preview=True,
    )


@app.on_callback_query(filters.regex(r"^dice_join_(-?\d+)$") & ~BANNED_USERS)
async def dice_join_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    game = _dice_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ɢᴀᴍᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏᴀ 😴", True)
    if game["phase"] != "joining":
        return await _safe_answer(cq, "ʀᴏʟʟɪɴɢ sᴛᴀʀᴛ ʜᴏ ɢᴀʏᴀ ʜᴀɪ!", True)

    uid = cq.from_user.id
    if uid in game["players"]:
        return await _safe_answer(
            cq, f"ᴛᴜᴍʜᴀʀᴀ ʀᴏʟʟ ᴘᴇʜʟᴇ sᴇ ʜᴀɪ : {game['players'][uid]['roll']} 🎲", True
        )

    roll = random.randint(1, 6)
    game["players"][uid] = {"name": _name_of(cq.from_user), "roll": roll}
    await _safe_answer(cq, f"🎲 ᴛᴜᴍʜᴀʀᴀ ʀᴏʟʟ : {roll}")
    await _safe_edit(cq.message, _dice_board(game), kb=_dice_kb(chat_id))


@app.on_callback_query(filters.regex(r"^dice_end_(-?\d+)$") & ~BANNED_USERS)
async def dice_end_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    game = _dice_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ɢᴀᴍᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏᴀ 😴", True)
    if len(game["players"]) < 2:
        return await _safe_answer(cq, "ᴋᴀᴍ sᴇ ᴋᴀᴍ 2 ᴘʟᴀʏᴇʀ ᴄʜᴀʜɪʏᴇ!", True)

    game["phase"] = "ended"
    ranking = sorted(game["players"].items(), key=lambda x: -x[1]["roll"])
    lines = [
        f"{_medal(i)} {p['name']} — <b>{p['roll']}</b>"
        for i, (pid, p) in enumerate(ranking)
    ]
    winner = ranking[0][1]["name"]
    _dice_games.pop(chat_id, None)
    await _safe_answer(cq, f"🏆 ᴡɪɴɴᴇʀ : {winner}")
    await _safe_edit(
        cq.message,
        f"{_bar('ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ — ʀᴇsᴜʟᴛ', '🏆')}{NL}{NL}"
        f"{NL.join(lines)}{NL}{NL}"
        f"🎉 <b>ᴡɪɴɴᴇʀ :</b> {winner}{NL}{NL}"
        f"❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>",
    )


# ═════════════════════════════════════════════════════════════
#   💣  NUMBER BOMB
# ═════════════════════════════════════════════════════════════

_BOMB_MAX = 20


def _bomb_kb(chat_id: int, taken: set) -> InlineKeyboardMarkup:
    rows, row = [], []
    for n in range(1, _BOMB_MAX + 1):
        if n in taken:
            continue
        row.append(
            InlineKeyboardButton(
                text=str(n),
                callback_data=f"bomb_pick_{chat_id}_{n}",
                style=ButtonStyle.PRIMARY,
            )
        )
        if len(row) == 5:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows) if rows else None


@app.on_message(filters.command(["bomb", "numberbomb"]) & filters.group & ~BANNED_USERS)
async def start_number_bomb(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    if chat_id in _bomb_games:
        return await message.reply_text(
            f"💣 <b>{_sc('A bomb game is already running!')}</b>{NL}"
            f"<i>ᴘᴇʜʟᴇ ᴡᴀʟᴀ ᴋʜᴀᴛᴀᴍ ʜᴏɴᴇ ᴅᴏ.</i>"
        )

    _bomb_games[chat_id] = {
        "bomb": random.randint(1, _BOMB_MAX),
        "taken": set(),
        "players": {},
        "alive": set(),
        "start_time": time.time(),
    }
    await message.reply_text(
        f"{_bar('ɴᴜᴍʙᴇʀ ʙᴏᴍʙ', '💣')}{NL}{NL}"
        f"🎯 <b>ʀᴜʟᴇs :</b>{NL}"
        f"┏━━━━━━━━━━━━━━━━━━━┓{NL}"
        f"┃ 🔢 1 sᴇ {_BOMB_MAX} ᴋᴇ ʙᴇᴄʜ ᴇᴋ ʙᴏᴍʙ ʜᴀɪ{NL}"
        f"┃ 💥 ᴊᴏ ʙᴏᴍʙ ᴘᴀʀᴀ ᴜsᴋᴀ ɢᴀᴍᴇ ᴋʜᴀᴛᴀᴍ{NL}"
        f"┃ 🏆 ᴀᴀᴋʜɪʀ ᴍᴇɪɴ ʙᴀᴄʜɴᴇ ᴡᴀʟᴀ ᴊɪᴛᴇɢᴀ{NL}"
        f"┗━━━━━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"👇 <i>ᴋᴏɪ ʙʜɪ ɴᴜᴍʙᴇʀ ᴅᴀʙᴀᴏ — ᴛᴜᴍ ᴋʜᴇʟ ᴍᴇɪɴ ᴀᴀ ᴊᴀᴏɢᴇ!</i>",
        reply_markup=_bomb_kb(chat_id, set()),
        disable_web_page_preview=True,
    )


@app.on_callback_query(filters.regex(r"^bomb_pick_(-?\d+)_(\d+)$") & ~BANNED_USERS)
async def bomb_pick_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    n = int(cq.matches[0].group(2))
    game = _bomb_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ɢᴀᴍᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏᴀ 😴", True)
    if n in game["taken"]:
        return await _safe_answer(cq, "ʏᴇ ɴᴜᴍʙᴇʀ ᴘᴇʜʟᴇ sᴇ ʟɪʏᴀ ɢᴀʏᴀ ʜᴀɪ!", True)

    uid = cq.from_user.id
    name = _name_of(cq.from_user)
    game["players"][uid] = name
    game["alive"].add(uid)
    game["taken"].add(n)

    blast = None
    if n == game["bomb"]:
        game["alive"].discard(uid)
        blast = name
        await _safe_answer(cq, "💥 ʙᴏᴏᴍ! ᴛᴜᴍ ʙʟᴀsᴛ ʜᴏ ɢᴀʏᴇ!", True)
    else:
        await _safe_answer(cq, f"✅ {n} sᴀꜰᴇ ʜᴀɪ!")

    remaining = [x for x in range(1, _BOMB_MAX + 1) if x not in game["taken"]]
    if blast and remaining:
        game["bomb"] = random.choice(remaining)

    alive_names = [game["players"][u] for u in game["alive"]]

    if blast and len(game["alive"]) <= 1:
        winner = alive_names[0] if alive_names else None
        _bomb_games.pop(chat_id, None)
        txt = (
            f"{_bar('ɴᴜᴍʙᴇʀ ʙᴏᴍʙ — ʀᴇsᴜʟᴛ', '🏆')}{NL}{NL}"
            f"💥 <b>{blast}</b> ʙʟᴀsᴛ ʜᴏ ɢᴀʏᴀ!{NL}{NL}"
        )
        txt += (
            f"🎉 <b>ᴡɪɴɴᴇʀ :</b> {winner}{NL}{NL}"
            f"❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>"
            if winner
            else "😅 ᴋᴏɪ sᴜʀᴠɪᴠᴏʀ ɴᴀʜɪ ʙᴀᴄʜᴀ!"
        )
        return await _safe_edit(cq.message, txt)

    if not remaining:
        _bomb_games.pop(chat_id, None)
        return await _safe_edit(
            cq.message,
            f"{_bar('ɴᴜᴍʙᴇʀ ʙᴏᴍʙ', '💣')}{NL}{NL}"
            f"😮 sᴀᴀʀᴇ ɴᴜᴍʙᴇʀ ᴋʜᴀᴛᴀᴍ! ɢᴀᴍᴇ ᴏᴠᴇʀ.",
        )

    txt = (
        f"{_bar('ɴᴜᴍʙᴇʀ ʙᴏᴍʙ', '💣')}{NL}{NL}"
        f"👥 <b>ᴀʟɪᴠᴇ :</b> {len(game['alive'])}{NL}"
        f"🔢 <b>ʙᴀᴄʜᴇ ɴᴜᴍʙᴇʀ :</b> {len(remaining)}{NL}{NL}"
    )
    if blast:
        txt += f"💥 <b>{blast}</b> ʙʟᴀsᴛ ʜᴏ ɢᴀʏᴀ!{NL}{NL}"
    txt += "👇 <i>ᴀɢʟᴀ ɴᴜᴍʙᴇʀ ᴄʜᴜɴᴏ...</i>"
    await _safe_edit(cq.message, txt, kb=_bomb_kb(chat_id, game["taken"]))


# ═════════════════════════════════════════════════════════════
#   🔫  RUSSIAN ROULETTE
# ═════════════════════════════════════════════════════════════

def _roulette_kb(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text="🙋 ᴊᴏɪɴ ᴛʜᴇ ɢᴀᴍᴇ",
                    callback_data=f"roul_join_{chat_id}",
                    style=ButtonStyle.SUCCESS,
                    icon_custom_emoji_id=_E_JOIN,
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔫 ᴘᴜʟʟ ᴛʜᴇ ᴛʀɪɢɢᴇʀ",
                    callback_data=f"roul_pull_{chat_id}",
                    style=ButtonStyle.DANGER,
                    icon_custom_emoji_id=_E_GUN,
                )
            ],
        ]
    )


def _roulette_board(game: dict) -> str:
    alive = [game["players"][u] for u in game["alive"]]
    chamber = game["chamber"]
    shots = "●" * chamber + "○" * (6 - chamber)
    survivors = NL.join(f"┃ 🟢 {n}" for n in alive) if alive else "┃ <i>ᴋᴏɪ ɴᴀʜɪ</i>"
    return (
        f"{_bar('ʀᴜssɪᴀɴ ʀᴏᴜʟᴇᴛᴛᴇ', '🔫')}{NL}{NL}"
        f"🎰 <b>ᴄʜᴀᴍʙᴇʀ :</b> {shots}  <b>{chamber}/6</b>{NL}{NL}"
        f"👥 <b>sᴜʀᴠɪᴠᴏʀs ({len(alive)}) :</b>{NL}{survivors}{NL}{NL}"
        f"⚠️ <i>ʜᴀʀ ᴘᴜʟʟ ᴘᴀʀ 1/6 ᴄʜᴀɴᴄᴇ — ᴋɪsᴍᴀᴛ ᴛᴜᴍʜᴀʀᴇ sᴀᴀᴛʜ ʜᴏ!</i>"
    )


@app.on_message(filters.command(["roulette", "russianroulette"]) & filters.group & ~BANNED_USERS)
async def start_roulette(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    if chat_id in _roulette_games:
        return await message.reply_text(
            f"🔫 <b>{_sc('A roulette game is already running!')}</b>{NL}"
            f"<i>ᴘᴇʜʟᴇ ᴡᴀʟᴀ ᴋʜᴀᴛᴀᴍ ʜᴏɴᴇ ᴅᴏ.</i>"
        )

    _roulette_games[chat_id] = {
        "players": {},
        "alive": set(),
        "chamber": 0,
        "start_time": time.time(),
    }
    await message.reply_text(
        f"{_bar('ʀᴜssɪᴀɴ ʀᴏᴜʟᴇᴛᴛᴇ', '🔫')}{NL}{NL}"
        f"🎯 <b>ʀᴜʟᴇs :</b>{NL}"
        f"┏━━━━━━━━━━━━━━━━━━━┓{NL}"
        f"┃ 🙋 ᴘᴇʜʟᴇ ɢᴀᴍᴇ ᴊᴏɪɴ ᴋᴀʀᴏ{NL}"
        f"┃ 🔫 ʜᴀʀ ᴘᴜʟʟ ᴘᴀʀ ᴇᴋ ᴘʟᴀʏᴇʀ ʙᴀʜᴀʀ{NL}"
        f"┃ 💀 1/6 ᴄʜᴀɴᴄᴇ — ʙᴀᴄʜɴᴇ ᴡᴀʟᴀ ᴊɪᴛᴇɢᴀ{NL}"
        f"┗━━━━━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"👥 <b>ᴊᴏɪɴᴇᴅ :</b> 0{NL}{NL}"
        f"👇 <i>ᴊᴏɪɴ ᴋᴀʀᴏ, ᴘʜɪʀ ᴛʀɪɢɢᴇʀ ᴋʜᴇɴᴄʜᴏ!</i>",
        reply_markup=_roulette_kb(chat_id),
        disable_web_page_preview=True,
    )


@app.on_callback_query(filters.regex(r"^roul_join_(-?\d+)$") & ~BANNED_USERS)
async def roulette_join_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    game = _roulette_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ɢᴀᴍᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏᴀ 😴", True)

    uid = cq.from_user.id
    if uid in game["alive"]:
        return await _safe_answer(cq, "ᴛᴜᴍ ᴘᴇʜʟᴇ sᴇ ᴊᴏɪɴ ʜᴏ!", True)

    game["players"][uid] = _name_of(cq.from_user)
    game["alive"].add(uid)
    await _safe_answer(cq, "✅ ᴛᴜᴍ ɢᴀᴍᴇ ᴍᴇɪɴ ʜᴏ!")
    await _safe_edit(cq.message, _roulette_board(game), kb=_roulette_kb(chat_id))


@app.on_callback_query(filters.regex(r"^roul_pull_(-?\d+)$") & ~BANNED_USERS)
async def roulette_pull_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    game = _roulette_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ɢᴀᴍᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏᴀ 😴", True)
    if len(game["alive"]) < 2:
        return await _safe_answer(cq, "ᴋᴀᴍ sᴇ ᴋᴀᴍ 2 ᴘʟᴀʏᴇʀ ᴄʜᴀʜɪʏᴇ!", True)

    game["chamber"] += 1
    victim_id = random.choice(list(game["alive"]))
    victim = game["players"][victim_id]

    if game["chamber"] >= 6 or random.randint(1, 6) == 1:
        game["alive"].discard(victim_id)
        game["chamber"] = 0
        await _safe_answer(cq, f"💥 ʙᴀɴɢ! {victim} ʙᴀʜᴀʀ!", True)
        if len(game["alive"]) <= 1:
            winner = game["players"][next(iter(game["alive"]))] if game["alive"] else None
            _roulette_games.pop(chat_id, None)
            txt = (
                f"{_bar('ʀᴏᴜʟᴇᴛᴛᴇ — ʀᴇsᴜʟᴛ', '🏆')}{NL}{NL}"
                f"💀 <b>{victim}</b> ʙᴀʜᴀʀ ʜᴏ ɢᴀʏᴀ!{NL}{NL}"
            )
            txt += (
                f"🎉 <b>ᴡɪɴɴᴇʀ :</b> {winner}{NL}{NL}"
                f"❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>"
                if winner
                else "😅 sᴀᴍᴇ ᴛɪᴍᴇ ᴏᴜᴛ!"
            )
            return await _safe_edit(cq.message, txt)
    else:
        await _safe_answer(cq, "😮‍💨 ᴄʟɪᴄᴋ! ʙᴀᴄʜ ɢᴀʏᴇ...")

    await _safe_edit(cq.message, _roulette_board(game), kb=_roulette_kb(chat_id))


# ═════════════════════════════════════════════════════════════
#   🪙  COIN FLIP
# ═════════════════════════════════════════════════════════════

@app.on_message(filters.command(["coinflip", "flip", "toss"]) & ~BANNED_USERS)
async def coin_flip(client, message: Message):
    args = (message.text or "").split()[1:]
    choice = None
    if args:
        a = args[0].lower()
        if a in ("heads", "head", "h"):
            choice = "heads"
        elif a in ("tails", "tail", "t"):
            choice = "tails"

    msg = await message.reply_text(
        f"{_bar('ᴄᴏɪɴ ꜰʟɪᴘ', '🪙')}{NL}{NL}🌀 <i>ᴄᴏɪɴ ᴜᴄʜᴀʟ ʀᴀʜᴀ ʜᴀɪ...</i>",
        disable_web_page_preview=True,
    )
    for frame in ("💫", "✨", "🌀"):
        await asyncio.sleep(0.45)
        await _safe_edit(
            msg,
            f"{_bar('ᴄᴏɪɴ ꜰʟɪᴘ', '🪙')}{NL}{NL}{frame} <i>ᴄᴏɪɴ ᴜᴄʜᴀʟ ʀᴀʜᴀ ʜᴀɪ...</i>",
        )

    result = random.choice(["heads", "tails"])
    face = "👑 ʜᴇᴀᴅs" if result == "heads" else "🪙 ᴛᴀɪʟs"
    txt = (
        f"{_bar('ᴄᴏɪɴ ꜰʟɪᴘ — ʀᴇsᴜʟᴛ', '🪙')}{NL}{NL}"
        f"🎯 <b>ʀᴇsᴜʟᴛ :</b> {face}{NL}{NL}"
    )
    if choice:
        if choice == result:
            txt += f"🎉 <b>{_name_of(message.from_user)}</b>, ᴛᴜᴍ ʜᴀᴀʀ ɢᴀʏᴇ! 🏆"
        else:
            txt += f"😅 <b>{_name_of(message.from_user)}</b>, ᴛᴜᴍʜᴀʀᴀ ɢᴜᴇss ɢᴀʟᴀᴛ ʜᴀɪ!"
    else:
        txt += (
            f"👉 <i>ɢᴜᴇss ᴋᴀʀɴᴀ ʜᴀɪ? <code>/coinflip heads</code> "
            f"ʏᴀ <code>/coinflip tails</code></i>"
        )

    await _safe_edit(msg, txt)


# ═════════════════════════════════════════════════════════════
#   🎰  SLOT MACHINE
# ═════════════════════════════════════════════════════════════

_SLOT_SYMBOLS = ["🍒", "🍋", "🔔", "⭐", "💎", "7️⃣"]
_SLOT_WEIGHTS = [30, 25, 18, 13, 8, 6]


def _slot_spin() -> list:
    return random.choices(_SLOT_SYMBOLS, weights=_SLOT_WEIGHTS, k=3)


def _slot_line(reels: list) -> str:
    return f"┃   {reels[0]}   {reels[1]}   {reels[2]}   ┃"


def _slot_payout(reels: list):
    a, b, c = reels
    if a == b == c:
        if a == "7️⃣":
            return 50, "🎉 <b>ᴊᴀᴄᴋᴘᴏᴛ! 777! x50</b>"
        if a == "💎":
            return 20, "💎 <b>ᴛʀɪᴘʟᴇ ᴅɪᴀᴍᴏɴᴅ! x20</b>"
        return 10, f"🔥 <b>ᴛʀɪᴘʟᴇ {a}! x10</b>"
    if a == b or b == c or a == c:
        return 2, "✨ <b>ᴅᴏ sʏᴍʙᴏʟ ᴍɪʟᴇ! x2</b>"
    return 0, "😢 <b>ᴋᴏɪ ʟɪɴᴇ ɴᴀʜɪ ʙᴀɴɪ — ʙᴇᴛᴛᴇʀ ʟᴜᴄᴋ ɴᴇxᴛ ᴛɪᴍᴇ!</b>"


@app.on_message(filters.command(["slot", "slotsmachine", "spin"]) & ~BANNED_USERS)
async def slot_machine(client, message: Message):
    msg = await message.reply_text(
        f"{_bar('sʟᴏᴛ ᴍᴀᴄʜɪɴᴇ', '🎰')}{NL}{NL}"
        f"┏━━━━━━━━━━━━━━━┓{NL}"
        f"┃   🌀   🌀   🌀   ┃{NL}"
        f"┗━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"🎰 <i>ʀᴇᴇʟs ɢʜᴜᴍ ʀᴀʜᴇ ʜᴀɪ...</i>",
        disable_web_page_preview=True,
    )

    for _ in range(4):
        await asyncio.sleep(0.45)
        await _safe_edit(
            msg,
            f"{_bar('sʟᴏᴛ ᴍᴀᴄʜɪɴᴇ', '🎰')}{NL}{NL}"
            f"┏━━━━━━━━━━━━━━━┓{NL}"
            f"{_slot_line(_slot_spin())}{NL}"
            f"┗━━━━━━━━━━━━━━━┛{NL}{NL}"
            f"🎰 <i>ʀᴇᴇʟs ɢʜᴜᴍ ʀᴀʜᴇ ʜᴀɪ...</i>",
        )

    reels = _slot_spin()
    mult, verdict = _slot_payout(reels)
    await _safe_edit(
        msg,
        f"{_bar('sʟᴏᴛ ᴍᴀᴄʜɪɴᴇ — ʀᴇsᴜʟᴛ', '🎰')}{NL}{NL}"
        f"┏━━━━━━━━━━━━━━━┓{NL}"
        f"{_slot_line(reels)}{NL}"
        f"┗━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"{verdict}{NL}{NL}"
        f"💰 <b>ᴘᴀʏᴏᴜᴛ :</b> x{mult}{NL}{NL}"
        f"┏━━━━━━━━━━━━━━━━━━━┓{NL}"
        f"┃ 7️⃣7️⃣7️⃣  = x50  ᴊᴀᴄᴋᴘᴏᴛ{NL}"
        f"┃ 💎💎💎  = x20{NL}"
        f"┃ ᴀɴʏ ᴛʀɪᴘʟᴇ = x10{NL}"
        f"┃ ᴀɴʏ ᴘᴀɪʀ  = x2{NL}"
        f"┗━━━━━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"👉 <code>/spin</code> — ᴅᴏʙᴀʀᴀ ᴋʜᴇʟᴏ!",
    )


# ═════════════════════════════════════════════════════════════
#   🔢  GUESS THE NUMBER
# ═════════════════════════════════════════════════════════════

@app.on_message(filters.command(["guess", "guessnumber"]) & filters.group & ~BANNED_USERS)
async def start_guess(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    args = (message.text or "").split()[1:]

    if args and args[0].lower() in ("stop", "end", "cancel"):
        if chat_id in _guess_games:
            _guess_games.pop(chat_id, None)
            return await message.reply_text(
                f"🛑 <b>{_sc('Guess game stopped.')}</b>{NL}"
                f"<i>ɴᴀʏᴀ ɢᴀᴍᴇ : <code>/guess</code></i>"
            )
        return await message.reply_text("😴 ᴋᴏɪ ɢᴜᴇss ɢᴀᴍᴇ ᴄʜᴀʟ ɴᴀʜɪ ʀᴀʜᴀ.")

    if chat_id in _guess_games:
        g = _guess_games[chat_id]
        return await message.reply_text(
            f"🔢 <b>{_sc('A guess game is already running!')}</b>{NL}"
            f"👤 <b>{g['name']}</b> — {g['tries']}/{g['max']} ᴛʀɪᴇs{NL}"
            f"🛑 <code>/guess stop</code>"
        )

    _guess_games[chat_id] = {
        "secret": random.randint(1, 100),
        "user": message.from_user.id,
        "name": _name_of(message.from_user),
        "tries": 0,
        "max": 7,
        "start_time": time.time(),
    }
    await message.reply_text(
        f"{_bar('ɢᴜᴇss ᴛʜᴇ ɴᴜᴍʙᴇʀ', '🔢')}{NL}{NL}"
        f"🎯 <b>{_name_of(message.from_user)}</b>, ᴍᴇɪɴ 1 sᴇ 100 ᴋᴇ ʙᴇᴄʜ ᴇᴋ ɴᴜᴍʙᴇʀ sᴏᴄʜ ʀᴀʜᴀ ʜᴏᴏɴ!{NL}{NL}"
        f"┏━━━━━━━━━━━━━━━━━━━┓{NL}"
        f"┃ 🎲 ʀᴀɴɢᴇ  : 1 – 100{NL}"
        f"┃ ❤️ ᴄʜᴀɴᴄᴇs : 7{NL}"
        f"┃ 💬 ᴊᴜsᴛ sᴇɴᴅ ᴀ ɴᴜᴍʙᴇʀ{NL}"
        f"┗━━━━━━━━━━━━━━━━━━━┛{NL}{NL}"
        f"🛑 <code>/guess stop</code> — ɢᴀᴍᴇ ʀᴏᴋɴᴇ ᴋᴇ ʟɪʏᴇ",
        disable_web_page_preview=True,
    )


@app.on_message(filters.text & filters.group & ~BANNED_USERS, group=21)
async def guess_listener(client, message: Message):
    chat_id = message.chat.id
    game = _guess_games.get(chat_id)
    if not game:
        return
    if not message.from_user or message.from_user.id != game["user"]:
        return

    txt = (message.text or "").strip()
    if not txt.isdigit():
        return
    n = int(txt)
    if n < 1 or n > 100:
        return

    game["tries"] += 1
    left = game["max"] - game["tries"]

    if n == game["secret"]:
        _guess_games.pop(chat_id, None)
        return await message.reply_text(
            f"{_bar('ɢᴜᴇss — ᴡɪɴɴᴇʀ', '🏆')}{NL}{NL}"
            f"🎉 <b>sᴀʜɪ ɴᴜᴍʙᴇʀ!</b>{NL}{NL}"
            f"🔢 <b>ɴᴜᴍʙᴇʀ :</b> {n}{NL}"
            f"🎯 <b>ᴀᴛᴛᴇᴍᴘᴛs :</b> {game['tries']}/{game['max']}{NL}{NL}"
            f"👑 <b>{game['name']}</b> — ᴛᴜᴍ ᴄʜᴀᴍᴘɪᴏɴ ʜᴏ!{NL}{NL}"
            f"❤️‍🔥 <b>ᴘᴏᴡᴇʀᴇᴅ ʙʏ ᴅᴀʀᴋ ᴘᴀʀᴀᴅɪsᴇ</b>"
        )

    if left <= 0:
        secret = game["secret"]
        _guess_games.pop(chat_id, None)
        return await message.reply_text(
            f"{_bar('ɢᴜᴇss — ɢᴀᴍᴇ ᴏᴠᴇʀ', '💀')}{NL}{NL}"
            f"😢 <b>ᴄʜᴀɴᴄᴇs ᴋʜᴀᴛᴀᴍ!</b>{NL}{NL}"
            f"🔢 <b>sᴀʜɪ ɴᴜᴍʙᴇʀ ᴛʜᴀ :</b> {secret}{NL}{NL}"
            f"👉 <code>/guess</code> — ᴅᴏʙᴀʀᴀ ᴛʀʏ ᴋᴀʀᴏ!"
        )

    hint = "📈 <b>ᴀᴜʀ ʙᴀᴅᴀ ɴᴜᴍʙᴇʀ!</b>" if n < game["secret"] else "📉 <b>ᴀᴜʀ ᴄʜʜᴏᴛᴀ ɴᴜᴍʙᴇʀ!</b>"
    await message.reply_text(
        f"{_bar('ɢᴜᴇss ᴛʜᴇ ɴᴜᴍʙᴇʀ', '🔢')}{NL}{NL}"
        f"🔢 <b>ᴛᴜᴍʜᴀʀᴀ ɢᴜᴇss :</b> {n}{NL}"
        f"{hint}{NL}{NL}"
        f"❤️ <b>ʙᴀᴄʜᴇ ᴄʜᴀɴᴄᴇs :</b> {left}{NL}"
        f"🎯 <b>ᴀᴛᴛᴇᴍᴘᴛ :</b> {game['tries']}/{game['max']}"
    )


# ═════════════════════════════════════════════════════════════
#   🧠  TRIVIA
# ═════════════════════════════════════════════════════════════

_TRIVIA_BANK = [
    {"q": "Bharat ka rashtrapati kaun hai (2024)?", "o": ["Narendra Modi", "Droupadi Murmu", "Rahul Gandhi", "Amit Shah"], "a": 1},
    {"q": "Sabse bada grah kaunsa hai?", "o": ["Saturn", "Earth", "Jupiter", "Neptune"], "a": 2},
    {"q": "HTML ka full form kya hai?", "o": ["Hyper Text Markup Language", "High Text Machine Language", "Hyper Tabular Markup Language", "None"], "a": 0},
    {"q": "Taj Mahal kis sheher mein hai?", "o": ["Delhi", "Jaipur", "Agra", "Lucknow"], "a": 2},
    {"q": "1 KB mein kitne bytes hote hain?", "o": ["1000", "1024", "512", "2048"], "a": 1},
    {"q": "Sabse tez land animal kaunsa hai?", "o": ["Lion", "Cheetah", "Horse", "Leopard"], "a": 1},
    {"q": "Python language kisne banayi?", "o": ["James Gosling", "Guido van Rossum", "Dennis Ritchie", "Bjarne Stroustrup"], "a": 1},
    {"q": "Surya se sabse nazdeek grah?", "o": ["Venus", "Mercury", "Mars", "Earth"], "a": 1},
    {"q": "Bharat ka rashtriya khel?", "o": ["Cricket", "Hockey", "Kabaddi", "Football"], "a": 1},
    {"q": "Pani ka chemical formula?", "o": ["CO2", "H2O", "O2", "NaCl"], "a": 1},
    {"q": "Duniya ka sabse bada mahasagar?", "o": ["Atlantic", "Indian", "Arctic", "Pacific"], "a": 3},
    {"q": "CPU ka full form?", "o": ["Central Process Unit", "Central Processing Unit", "Computer Personal Unit", "Control Processing Unit"], "a": 1},
    {"q": "Ek saal mein kitne mahine 31 din ke hote hain?", "o": ["5", "6", "7", "8"], "a": 2},
    {"q": "Sabse chhota desh kaunsa hai?", "o": ["Monaco", "Vatican City", "Nauru", "Maldives"], "a": 1},
    {"q": "Light ki speed kitni hai (approx)?", "o": ["3x10^6 m/s", "3x10^8 m/s", "3x10^10 m/s", "3x10^5 m/s"], "a": 1},
]

_TRIVIA_FLAGS = ["🇦", "🇧", "🇨", "🇩"]


def _trivia_kb(chat_id: int, q: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text=f"{_TRIVIA_FLAGS[i]} {opt[:24]}",
                    callback_data=f"triv_{chat_id}_{i}",
                    style=ButtonStyle.PRIMARY,
                )
            ]
            for i, opt in enumerate(q["o"])
        ]
    )


@app.on_message(filters.command(["trivia", "quiz"]) & filters.group & ~BANNED_USERS)
async def start_trivia(client, message: Message):
    _cleanup()
    chat_id = message.chat.id
    if chat_id in _trivia_games:
        return await message.reply_text(
            f"🧠 <b>{_sc('A trivia round is already running!')}</b>{NL}"
            f"<i>ʀᴜᴋᴏ ᴛʜᴏᴅᴀ, ᴘᴇʜʟᴀ ᴡᴀʟᴀ ᴋʜᴀᴛᴀᴍ ʜᴏɴᴇ ᴅᴏ.</i>"
        )

    q = random.choice(_TRIVIA_BANK)
    _trivia_games[chat_id] = {"q": q, "answered": False, "start_time": time.time()}

    msg = await message.reply_text(
        f"{_bar('ᴛʀɪᴠɪᴀ ᴛɪᴍᴇ', '🧠')}{NL}{NL}"
        f"❓ <b>{q['q']}</b>{NL}{NL}"
        f"⏳ <i>20 sᴇᴄᴏɴᴅ ʜᴀɪ — ᴊᴀʟᴅɪ ᴀɴsᴡᴇʀ ᴋᴀʀᴏ!</i>",
        reply_markup=_trivia_kb(chat_id, q),
        disable_web_page_preview=True,
    )

    asyncio.create_task(_trivia_timeout(chat_id, msg))


async def _trivia_timeout(chat_id: int, msg):
    await asyncio.sleep(20)
    game = _trivia_games.get(chat_id)
    if not game or game.get("answered"):
        return
    _trivia_games.pop(chat_id, None)
    q = game["q"]
    await _safe_edit(
        msg,
        f"{_bar('ᴛʀɪᴠɪᴀ — ᴛɪᴍᴇ ᴜᴘ', '⏰')}{NL}{NL}"
        f"❓ <b>{q['q']}</b>{NL}{NL}"
        f"✅ <b>sᴀʜɪ ᴊᴀᴡᴀʙ :</b> {_TRIVIA_FLAGS[q['a']]} {q['o'][q['a']]}{NL}{NL}"
        f"😴 <i>ᴋɪsɪ ɴᴇ ᴀɴsᴡᴇʀ ɴᴀʜɪ ᴋɪʏᴀ.</i>",
    )


@app.on_callback_query(filters.regex(r"^triv_(-?\d+)_(\d+)$") & ~BANNED_USERS)
async def trivia_answer_callback(client, cq):
    chat_id = int(cq.matches[0].group(1))
    idx = int(cq.matches[0].group(2))
    game = _trivia_games.get(chat_id)
    if not game:
        return await _safe_answer(cq, "ᴛʀɪᴠɪᴀ ᴋʜᴀᴛᴀᴍ ʜᴏ ɢᴀʏᴀ 😴", True)
    if game.get("answered"):
        return await _safe_answer(cq, "ᴀɴsᴡᴇʀ ᴘᴇʜʟᴇ sᴇ ᴅɪʏᴀ ᴊᴀ ɢᴀʏᴀ!", True)

    game["answered"] = True
    _trivia_games.pop(chat_id, None)
    q = game["q"]
    correct = idx == q["a"]

    if correct:
        await _safe_answer(cq, "🎉 sᴀʜɪ ᴊᴀᴡᴀʙ!", True)
        head = f"✅ <b>{_name_of(cq.from_user)}</b> ɴᴇ sᴀʜɪ ᴊᴀᴡᴀʙ ᴅɪʏᴀ! 🏆"
    else:
        await _safe_answer(cq, "❌ ɢᴀʟᴀᴛ ᴊᴀᴡᴀʙ!", True)
        head = f"❌ <b>{_name_of(cq.from_user)}</b> ɴᴇ ɢᴀʟᴀᴛ ᴊᴀᴡᴀʙ ᴅɪʏᴀ."

    await _safe_edit(
        cq.message,
        f"{_bar('ᴛʀɪᴠɪᴀ — ʀᴇsᴜʟᴛ', '🧠')}{NL}{NL}"
        f"❓ <b>{q['q']}</b>{NL}{NL}"
        f"{head}{NL}{NL}"
        f"✅ <b>sᴀʜɪ ᴊᴀᴡᴀʙ :</b> {_TRIVIA_FLAGS[q['a']]} {q['o'][q['a']]}{NL}{NL}"
        f"👉 <code>/trivia</code> — ᴀɢʟᴀ sᴀᴡᴀᴀʟ!",
    )


__mod_name__ = "🎮 ɢᴀᴍᴇs"

__help__ = """
🎮 <b>ɢᴀᴍᴇs ᴍᴏᴅᴜʟᴇ</b>

<b>ᴀᴠᴀɪʟᴀʙʟᴇ ᴄᴏᴍᴍᴀɴᴅs :</b>
• /games — sᴀᴀʀᴇ ɢᴀᴍᴇs ᴋɪ ʟɪsᴛ
• /dicebattle — ᴅɪᴄᴇ ʙᴀᴛᴛʟᴇ ʀᴏʏᴀʟᴇ
• /bomb — ɴᴜᴍʙᴇʀ ʙᴏᴍʙ
• /roulette — ʀᴜssɪᴀɴ ʀᴏᴜʟᴇᴛᴛᴇ
• /coinflip — ᴄᴏɪɴ ᴛᴏss
• /slot — sʟᴏᴛ ᴍᴀᴄʜɪɴᴇ
• /guess — ɴᴜᴍʙᴇʀ ɢᴜᴇssɪɴɢ
• /trivia — ǫᴜɪᴢ ɢᴀᴍᴇ
• /gamestats — ᴀᴄᴛɪᴠᴇ ɢᴀᴍᴇs
"""
