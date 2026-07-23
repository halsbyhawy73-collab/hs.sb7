import asyncio
import json
import os
import time
import random
import logging
from pathlib import Path
from highrise import BaseBot
from highrise.__main__ import main, BotDefinition
from highrise.models import User, Position, RoomPermissions

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# ── ملفات البيانات ────────────────────────────────────────────────────────────
BOT_DIR         = Path(__file__).parent
WELCOMES_FILE   = BOT_DIR / "custom_welcomes.json"
POSITION_FILE   = BOT_DIR / "bot_position.json"
CONFIG_FILE     = BOT_DIR / "bot_config.json"
COMMANDS_FILE   = BOT_DIR / "chat_commands.json"
PHRASES_FILE    = BOT_DIR / "welcome_phrases.json"

NUDGE_STEP = 0.5
DEFAULT_WELCOME = "أهلاً وسهلاً بك في الغرفة! 🎉✨"
RETURN_WELCOME  = "أهلاً بعودتك! 🌟"   # يُستخدم إذا لم توجد عبارات عشوائية

# ── مساعدات الحفظ والتحميل ────────────────────────────────────────────────────

def _load_json(path: Path, default):
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def _save_json(path: Path, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_position(path: Path) -> Position | None:
    data = _load_json(path, None)
    if data:
        try:
            return Position(x=data["x"], y=data["y"], z=data["z"],
                            facing=data.get("facing", "FrontRight"))
        except Exception:
            pass
    return None

def save_position(path: Path, pos: Position) -> None:
    _save_json(path, {"x": pos.x, "y": pos.y, "z": pos.z, "facing": pos.facing})


# ── رسائل المساعدة ────────────────────────────────────────────────────────────

HELP_DM = """📋 أوامر الخاص (للمالك فقط):
━━━━━━━━━━━━━━━━━━━━
🎯 موقع البوت:
• موقع — الموقع الثابت الحالي
• يمين / يسار / أمام / خلف — تحريك خطوة
• انتقل: x z — نقل لإحداثيات محددة
• طابق3: x y z — تعيين موقع الطابق الثالث
━━━━━━━━━━━━━━━━━━━━
👋 الترحيب:
• اسم: نص — تعيين ترحيب خاص لشخص
• حذف: اسم — حذف ترحيب خاص
• قائمة — عرض الترحيبات الخاصة
━━━━━━━━━━━━━━━━━━━━
🎲 عبارات الترحيب العشوائي:
• /اضافة نص العبارة — إضافة عبارة ترحيب عشوائية
• /حذف عبارة رقم:N — حذف عبارة برقمها
• /عبارات — عرض كل العبارات
━━━━━━━━━━━━━━━━━━━━
⚙️ أوامر الشات:
• اضافة [امر] [رد] — إضافة أمر جديد للشات
• حذف امر: [امر] — حذف أمر من الشات
• قائمة الاوامر — عرض الأوامر المخصصة"""


# ══════════════════════════════════════════════════════════════════════════════
class RoomBot(BaseBot):

    def __init__(self):
        super().__init__()
        # حالة البوت
        self.bot_user_id: str | None = None
        self.fixed_position: Position | None = load_position(POSITION_FILE)
        self._teleporting = False
        self._last_teleport: float = 0.0

        # تتبع اللاعبين
        self.user_positions: dict[str, Position] = {}
        self.username_to_id: dict[str, str] = {}
        self.id_to_username: dict[str, str] = {}

        # بيانات محفوظة
        self.welcomes: dict      = _load_json(WELCOMES_FILE, {})
        self.chat_cmds: dict     = _load_json(COMMANDS_FILE, {})
        self.phrases: list       = _load_json(PHRASES_FILE, [])
        cfg                      = _load_json(CONFIG_FILE, {})
        self.owner_id: str | None = cfg.get("owner_id")
        f3 = cfg.get("floor3")
        self.floor3: Position | None = (
            Position(x=f3["x"], y=f3["y"], z=f3["z"]) if f3 else None
        )

    # ── on_start ──────────────────────────────────────────────────────────────
    async def on_start(self, session_metadata) -> None:
        self.bot_user_id = session_metadata.user_id
        self._teleporting = False
        logger.info(f"✅ البوت متصل — id={self.bot_user_id}")

        await asyncio.sleep(2)
        await self._refresh_room_users()

        if self.fixed_position:
            await self._go_to_fixed()
        else:
            await self._detect_and_save_position()

    async def _refresh_room_users(self) -> None:
        try:
            resp = await self.highrise.get_room_users()
            if not hasattr(resp, "content"):
                return
            for user, pos in resp.content:
                if isinstance(pos, Position):
                    self.user_positions[user.id] = pos
                self.username_to_id[user.username.lower()] = user.id
                self.id_to_username[user.id] = user.username
        except Exception as e:
            logger.error(f"خطأ في جلب المستخدمين: {e}")

    async def _detect_and_save_position(self) -> None:
        pos = self.user_positions.get(self.bot_user_id)
        if pos:
            self.fixed_position = pos
            save_position(POSITION_FILE, pos)
            logger.info(f"حُفظ الموقع تلقائياً: x={pos.x} z={pos.z}")

    # ── go_to_fixed ───────────────────────────────────────────────────────────
    async def _go_to_fixed(self) -> None:
        if not self.fixed_position or not self.bot_user_id:
            return
        self._teleporting = True
        self._last_teleport = time.monotonic()
        try:
            await self.highrise.teleport(self.bot_user_id, self.fixed_position)
        except Exception as e:
            logger.error(f"خطأ في teleport: {e}")
        finally:
            await asyncio.sleep(1.5)
            self._teleporting = False

    # ── أحداث اللاعبين ────────────────────────────────────────────────────────
    async def on_user_join(self, user: User, position) -> None:
        if isinstance(position, Position):
            self.user_positions[user.id] = position
        self.username_to_id[user.username.lower()] = user.id
        self.id_to_username[user.id] = user.username

        if user.id == self.bot_user_id:
            return

        # اختيار رسالة الترحيب — يُرحَّب بالجميع في كل دخول
        custom = self.welcomes.get(user.username.lower())
        if custom:
            welcome_text = custom
        else:
            welcome_text = random.choice(self.phrases) if self.phrases else DEFAULT_WELCOME

        try:
            # انتظار حتى يكمل اللاعب التحميل داخل الغرفة
            await asyncio.sleep(3)
            await self.highrise.chat(f"@{user.username} {welcome_text}")
            logger.info(f"ترحيب بـ {user.username}")
        except Exception as e:
            logger.error(f"خطأ في الترحيب: {e}")

    async def on_user_leave(self, user: User) -> None:
        self.user_positions.pop(user.id, None)
        self.username_to_id.pop(user.username.lower(), None)
        self.id_to_username.pop(user.id, None)
        # لا نحذف من seen_users كي نعرف أنه عاد لاحقاً

    async def on_user_move(self, user: User, destination) -> None:
        if isinstance(destination, Position):
            self.user_positions[user.id] = destination

        if user.id != self.bot_user_id:
            return
        if self.fixed_position is None or self._teleporting:
            return
        now = time.monotonic()
        if now - self._last_teleport < 4.0:
            return
        if isinstance(destination, Position):
            if (abs(destination.x - self.fixed_position.x) < 0.5 and
                    abs(destination.z - self.fixed_position.z) < 0.5):
                return
        logger.info("البوت تحرك — عودة للموقع الثابت")
        await self._go_to_fixed()

    # ── أوامر الشات ───────────────────────────────────────────────────────────
    async def on_chat(self, user: User, message: str) -> None:
        if user.id == self.bot_user_id:
            return

        msg = message.strip()
        logger.info(f"شات من {user.username}: {msg!r}")

        # ── فوك (أي شخص) ──────────────────────────────────────
        if msg == "فوك":
            if not self.floor3:
                await self.highrise.chat(
                    f"@{user.username} لم يتم تعيين موقع الطابق الثالث بعد."
                )
                return
            try:
                await self.highrise.teleport(user.id, self.floor3)
                logger.info(f"رُفع {user.username} للطابق الثالث")
            except Exception as e:
                logger.error(f"خطأ في فوك: {e}")
            return

        # ── نزلني (أي شخص) ────────────────────────────────────
        if msg == "نزلني":
            if not self.fixed_position:
                await self.highrise.chat(
                    f"@{user.username} لم يتم تعيين موقع الباب بعد."
                )
                return
            try:
                await self.highrise.teleport(user.id, self.fixed_position)
                logger.info(f"نزّل {user.username} للمدخل")
            except Exception as e:
                logger.error(f"خطأ في نزلني: {e}")
            return

        # ── جيب [اسم] (أدمن فقط) — ينقل اللاعب إلى جانب الكاتب ──
        if msg.startswith("جيب "):
            if not await self._is_admin(user.id):
                return
            target_name = msg[4:].strip().lower()
            target_id = self.username_to_id.get(target_name)
            if not target_id:
                await self.highrise.chat(f"@{user.username} اللاعب '{target_name}' غير موجود في الغرفة.")
                return
            # جلب موقع المرسل — من الكاش أولاً، ثم من API إن لزم
            sender_pos = self.user_positions.get(user.id)
            if not sender_pos:
                try:
                    resp = await self.highrise.get_room_users()
                    if hasattr(resp, "content"):
                        for u, p in resp.content:
                            if u.id == user.id and isinstance(p, Position):
                                sender_pos = p
                                self.user_positions[user.id] = p
                                break
                except Exception:
                    pass
            if not sender_pos:
                await self.highrise.chat(f"@{user.username} لم أتمكن من تحديد موقعك.")
                return
            try:
                # وضع اللاعب بجانب المرسل بفارق 1 وحدة على المحور x
                beside_pos = Position(
                    x=sender_pos.x + 1.0,
                    y=sender_pos.y,
                    z=sender_pos.z,
                    facing=sender_pos.facing,
                )
                await self.highrise.teleport(target_id, beside_pos)
                logger.info(f"{user.username} جلب {target_name} إليه")
            except Exception as e:
                logger.error(f"خطأ في جيب: {e}")
            return

        # ── وديني [اسم] (أدمن فقط) ────────────────────────────
        if msg.startswith("وديني "):
            if not await self._is_admin(user.id):
                return
            target_name = msg[6:].strip().lower()
            target_id = self.username_to_id.get(target_name)
            if not target_id:
                await self.highrise.chat(f"@{user.username} اللاعب '{target_name}' غير موجود في الغرفة.")
                return
            target_pos = self.user_positions.get(target_id)
            if not target_pos:
                await self.highrise.chat(f"@{user.username} لم أتمكن من تحديد موقع '{target_name}'.")
                return
            try:
                await self.highrise.teleport(user.id, target_pos)
                logger.info(f"{user.username} أُرسل لـ {target_name}")
            except Exception as e:
                logger.error(f"خطأ في وديني: {e}")
            return

        # ── طرد [اسم] (أدمن فقط) ──────────────────────────────
        if msg.startswith("طرد "):
            if not await self._is_admin(user.id):
                return
            target_name = msg[4:].strip().lower()
            target_id = self.username_to_id.get(target_name)
            if not target_id:
                await self.highrise.chat(f"@{user.username} اللاعب '{target_name}' غير موجود في الغرفة.")
                return
            try:
                await self.highrise.moderate_room(target_id, "kick")
                await self.highrise.chat(f"تم طرد @{target_name} من الغرفة. 🚪")
                logger.info(f"{user.username} طرد {target_name}")
            except Exception as e:
                logger.error(f"خطأ في طرد: {e}")
            return

        # ── كتم [اسم] (أدمن فقط) — كتم 5 دقائق ─────────────────
        if msg.startswith("كتم "):
            if not await self._is_admin(user.id):
                return
            target_name = msg[4:].strip().lower()
            target_id = self.username_to_id.get(target_name)
            if not target_id:
                await self.highrise.chat(f"@{user.username} اللاعب '{target_name}' غير موجود في الغرفة.")
                return
            try:
                await self.highrise.moderate_room(target_id, "mute", 300)  # 5 دقائق
                await self.highrise.chat(f"تم كتم @{target_name} لمدة 5 دقائق. 🔇")
                logger.info(f"{user.username} كتم {target_name} 5 دقائق")
            except Exception as e:
                logger.error(f"خطأ في كتم: {e}")
            return

        # ── موقعي (أي شخص) — يُرسل إحداثيات المستخدم همساً ────
        if msg == "موقعي":
            pos = self.user_positions.get(user.id)
            if pos:
                try:
                    await self.highrise.send_whisper(
                        user.id,
                        f"📍 موقعك: x={round(pos.x,2)} y={round(pos.y,2)} z={round(pos.z,2)}"
                    )
                    logger.info(f"أرسل موقع {user.username}: x={pos.x} y={pos.y} z={pos.z}")
                except Exception as e:
                    logger.error(f"خطأ في موقعي: {e}")
            return

        # ── أوامر مخصصة ───────────────────────────────────────
        if msg.lower() in self.chat_cmds:
            reply = self.chat_cmds[msg.lower()]
            try:
                await self.highrise.chat(reply)
            except Exception as e:
                logger.error(f"خطأ في الأمر المخصص: {e}")
            return

    # ── مساعدة: التحقق من الأدمن ─────────────────────────────────────────────
    async def _is_admin(self, user_id: str) -> bool:
        if user_id == self.owner_id:
            return True
        try:
            perm = await self.highrise.get_room_privilege(user_id)
            if isinstance(perm, RoomPermissions):
                return perm.moderator is True or perm.designer is True
        except Exception:
            pass
        return False

    # ── رسائل الخاص ───────────────────────────────────────────────────────────
    async def on_message(self, user_id: str, conversation_id: str,
                         is_new_conversation: bool) -> None:
        try:
            logger.info(f"DM وارد من {user_id}")
            await asyncio.sleep(0.5)

            resp = await self.highrise.get_messages(conversation_id)
            if isinstance(resp, Exception) or not hasattr(resp, "messages") or not resp.messages:
                return

            content = None
            for m in resp.messages:
                if m.sender_id == user_id:
                    content = m.content.strip()
                    break

            if content is None:
                return

            logger.info(f"محتوى DM: {content!r}")
            await self._handle_dm(user_id, conversation_id, content)

        except Exception as e:
            logger.error(f"خطأ في DM: {e}", exc_info=True)

    async def _handle_dm(self, user_id: str, cid: str, msg: str) -> None:

        # ── تسجيل المالك ──────────────────────────────────────
        if msg == "أنا المالك":
            cfg = _load_json(CONFIG_FILE, {})
            cfg["owner_id"] = user_id
            _save_json(CONFIG_FILE, cfg)
            self.owner_id = user_id
            uname = self.id_to_username.get(user_id, user_id)
            logger.info(f"تم تعيين المالك: {uname}")
            await self._reply(cid, "تم ✅ أنت الآن مالك البوت.")
            return

        # بقية الأوامر للمالك فقط
        if user_id != self.owner_id:
            await self._reply(cid, "⛔ هذه الأوامر للمالك فقط.\nأرسل «أنا المالك» إذا كنت صاحب البوت.")
            return

        # ── إضافة عبارة ترحيب عشوائية (/اضافة) ───────────────
        if msg.startswith("/اضافة "):
            phrase = msg[7:].strip()
            if phrase:
                self.phrases.append(phrase)
                _save_json(PHRASES_FILE, self.phrases)
                await self._reply(cid, f"تم ✅\nتمت إضافة العبارة رقم {len(self.phrases)}:\n«{phrase}»")
            else:
                await self._reply(cid, "❌ مثال: /اضافة أهلاً يا أجمل الناس! 🌹")
            return

        # ── عرض عبارات الترحيب العشوائية (/عبارات) ───────────
        if msg == "/عبارات":
            if not self.phrases:
                await self._reply(cid, "📭 لا توجد عبارات ترحيب عشوائية بعد.\nأضف عبارة بـ /اضافة")
            else:
                lines = ["📋 عبارات الترحيب العشوائية:"]
                for i, p in enumerate(self.phrases, 1):
                    lines.append(f"{i}. {p}")
                await self._reply(cid, "\n".join(lines))
            return

        # ── حذف عبارة (/حذف عبارة رقم:N) ─────────────────────
        if msg.startswith("/حذف عبارة رقم:"):
            num_str = msg.split(":", 1)[1].strip()
            try:
                idx = int(num_str) - 1
                if 0 <= idx < len(self.phrases):
                    removed = self.phrases.pop(idx)
                    _save_json(PHRASES_FILE, self.phrases)
                    await self._reply(cid, f"تم ✅\nتم حذف العبارة:\n«{removed}»")
                else:
                    await self._reply(cid, f"❌ الرقم خارج النطاق. لديك {len(self.phrases)} عبارة.")
            except ValueError:
                await self._reply(cid, "❌ مثال: /حذف عبارة رقم:1")
            return

        # ── موقع ──────────────────────────────────────────────
        if msg == "موقع":
            if self.fixed_position:
                p = self.fixed_position
                await self._reply(cid, f"📍 الموقع الثابت:\nx={round(p.x,2)} | y={round(p.y,2)} | z={round(p.z,2)}")
            else:
                await self._reply(cid, "❌ لم يُحدد موقع بعد.")
            return

        # ── تحريك البوت ───────────────────────────────────────
        if msg in ("يمين", "يسار", "أمام", "خلف"):
            await self._nudge(cid, msg)
            return

        if msg.startswith("انتقل:"):
            parts = msg[6:].strip().split()
            if len(parts) == 2:
                try:
                    nx, nz = float(parts[0]), float(parts[1])
                    y = self.fixed_position.y if self.fixed_position else 0.1
                    await self._set_bot_position(cid, nx, y, nz)
                    return
                except ValueError:
                    pass
            await self._reply(cid, "❌ مثال: انتقل: 15.5 6.0")
            return

        # ── تعيين موقع الطابق الثالث ──────────────────────────
        if msg.startswith("طابق3:"):
            parts = msg[7:].strip().split()
            if len(parts) == 3:
                try:
                    x, y, z = float(parts[0]), float(parts[1]), float(parts[2])
                    self.floor3 = Position(x=x, y=y, z=z)
                    cfg = _load_json(CONFIG_FILE, {})
                    cfg["floor3"] = {"x": x, "y": y, "z": z}
                    _save_json(CONFIG_FILE, cfg)
                    await self._reply(cid, f"تم ✅\n📍 الطابق الثالث: x={x} y={y} z={z}")
                    return
                except ValueError:
                    pass
            await self._reply(cid, "❌ مثال: طابق3: 18.25 6.0 4.25")
            return

        # ── الترحيب الخاص ──────────────────────────────────────
        if msg == "قائمة":
            if not self.welcomes:
                await self._reply(cid, "📭 لا توجد ترحيبات خاصة.")
            else:
                lines = ["📋 الترحيبات الخاصة:"] + [f"• {k}: {v}" for k, v in self.welcomes.items()]
                await self._reply(cid, "\n".join(lines))
            return

        if msg.startswith("حذف:") and not msg.startswith("حذف امر:"):
            target = msg[4:].strip().lower()
            if target in self.welcomes:
                del self.welcomes[target]
                _save_json(WELCOMES_FILE, self.welcomes)
                await self._reply(cid, "تم ✅")
            else:
                await self._reply(cid, f"❌ لا يوجد ترحيب لـ @{target}")
            return

        # ── أوامر الشات المخصصة ────────────────────────────────
        if msg.startswith("اضافة "):
            rest = msg[6:].strip()
            parts = rest.split(" ", 1)
            if len(parts) == 2:
                cmd_word = parts[0].strip().lower()
                cmd_reply = parts[1].strip()
                self.chat_cmds[cmd_word] = cmd_reply
                _save_json(COMMANDS_FILE, self.chat_cmds)
                await self._reply(cid, f"تم ✅\nعند كتابة «{cmd_word}» في الشات سيرد البوت بـ:\n«{cmd_reply}»")
            else:
                await self._reply(cid, "❌ مثال: اضافة مرحبا أهلاً وسهلاً بالجميع!")
            return

        if msg.startswith("حذف امر:"):
            cmd_word = msg[8:].strip().lower()
            if cmd_word in self.chat_cmds:
                del self.chat_cmds[cmd_word]
                _save_json(COMMANDS_FILE, self.chat_cmds)
                await self._reply(cid, "تم ✅")
            else:
                await self._reply(cid, f"❌ لا يوجد أمر باسم «{cmd_word}»")
            return

        if msg == "قائمة الاوامر":
            if not self.chat_cmds:
                await self._reply(cid, "📭 لا توجد أوامر شات مخصصة.")
            else:
                lines = ["📋 أوامر الشات المخصصة:"] + [f"• {k} ← {v}" for k, v in self.chat_cmds.items()]
                await self._reply(cid, "\n".join(lines))
            return

        # ── ترحيب خاص: @اسم: نص  أو  اسم: نص ───────────────────
        if ":" in msg:
            parts = msg.split(":", 1)
            uname = parts[0].strip().lstrip("@").lower()
            text  = parts[1].strip()
            # تأكد أن الاسم حروف/أرقام فقط (ليس رسالة نظام أو أمر مكسور)
            if uname and text and not any(c in uname for c in "✅❌📍\n"):
                self.welcomes[uname] = text
                _save_json(WELCOMES_FILE, self.welcomes)
                await self._reply(cid, f"تم ✅\nسيُرحَّب بـ @{uname} بـ:\n«{text}»")
                return

        await self._reply(cid, HELP_DM)

    # ── مساعدات الموقع ────────────────────────────────────────────────────────
    async def _nudge(self, cid: str, direction: str) -> None:
        if not self.fixed_position:
            await self._reply(cid, "❌ لم يُحدد موقع بعد.")
            return
        p = self.fixed_position
        nx, nz = p.x, p.z
        if direction == "يمين":   nx += NUDGE_STEP
        elif direction == "يسار": nx -= NUDGE_STEP
        elif direction == "أمام": nz -= NUDGE_STEP
        elif direction == "خلف":  nz += NUDGE_STEP
        await self._set_bot_position(cid, nx, p.y, nz)

    async def _set_bot_position(self, cid: str, x: float, y: float, z: float) -> None:
        pos = Position(x=x, y=y, z=z, facing="FrontRight")
        self.fixed_position = pos
        save_position(POSITION_FILE, pos)
        await self._go_to_fixed()
        await self._reply(cid, f"تم ✅\n📍 x={round(x,2)} | z={round(z,2)}")

    async def _reply(self, cid: str, text: str) -> None:
        try:
            await self.highrise.send_message(cid, text)
        except Exception as e:
            logger.error(f"خطأ في send_message: {e}")


# ══════════════════════════════════════════════════════════════════════════════
async def run_bot_forever():
    token   = os.environ.get("HIGHRISE_BOT_TOKEN")
    room_id = os.environ.get("HIGHRISE_ROOM_ID")
    if not token or not room_id:
        logger.error("يرجى تعيين HIGHRISE_BOT_TOKEN و HIGHRISE_ROOM_ID")
        return

    retry_delay = 5
    while True:
        try:
            logger.info(f"جاري الاتصال بالغرفة {room_id} ...")
            await main([BotDefinition(bot=RoomBot(), room_id=room_id, api_token=token)])
        except Exception as e:
            logger.error(f"انقطع الاتصال: {e}")
            logger.info(f"إعادة المحاولة بعد {retry_delay} ثانية...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 60)
        else:
            retry_delay = 5


if __name__ == "__main__":
    asyncio.run(run_bot_forever())
