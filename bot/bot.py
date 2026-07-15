import asyncio
import json
import os
import time
import logging
from pathlib import Path
from highrise import BaseBot
from highrise.__main__ import main, BotDefinition
from highrise.models import User, Position

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

WELCOMES_FILE = Path(__file__).parent / "custom_welcomes.json"
POSITION_FILE = Path(__file__).parent / "bot_position.json"
DEFAULT_WELCOME = "أهلاً وسهلاً بك في الغرفة! 🎉✨"
NUDGE_STEP = 0.5

HELP_MESSAGE = (
    "📋 الأوامر المتاحة:\n"
    "━━━━━━━━━━━━━━\n"
    "🎯 التحكم بموقع البوت:\n"
    "• موقع — عرض الإحداثيات الحالية\n"
    "• يمين / يسار / أمام / خلف — تحريك البوت خطوة\n"
    "• انتقل: x z — نقل البوت لإحداثيات محددة\n"
    "━━━━━━━━━━━━━━\n"
    "👋 رسائل الترحيب:\n"
    "• اسم_المستخدم: نص الترحيب — تعيين ترحيب خاص\n"
    "• حذف: اسم_المستخدم — حذف ترحيب خاص\n"
    "• قائمة — عرض كل الترحيبات الخاصة"
)


def load_welcomes() -> dict:
    if WELCOMES_FILE.exists():
        try:
            with open(WELCOMES_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_welcomes(welcomes: dict) -> None:
    with open(WELCOMES_FILE, "w", encoding="utf-8") as f:
        json.dump(welcomes, f, ensure_ascii=False, indent=2)


def load_saved_position() -> Position | None:
    if POSITION_FILE.exists():
        try:
            with open(POSITION_FILE, encoding="utf-8") as f:
                data = json.load(f)
            return Position(
                x=data["x"],
                y=data["y"],
                z=data["z"],
                facing=data.get("facing", "FrontRight"),
            )
        except Exception:
            return None
    return None


def save_position_to_file(pos: Position) -> None:
    with open(POSITION_FILE, "w", encoding="utf-8") as f:
        json.dump({"x": pos.x, "y": pos.y, "z": pos.z, "facing": pos.facing}, f)


class WelcomeBot(BaseBot):
    def __init__(self):
        super().__init__()
        self.custom_welcomes: dict = load_welcomes()
        self.bot_user_id: str | None = None
        self.fixed_position: Position | None = load_saved_position()
        self._teleporting: bool = False
        self._last_teleport: float = 0.0

    async def on_start(self, session_metadata) -> None:
        self.bot_user_id = session_metadata.user_id
        self._teleporting = False
        logger.info(f"البوت اتصل بنجاح! معرف البوت: {self.bot_user_id}")

        await asyncio.sleep(2)

        if self.fixed_position:
            logger.info(
                f"جاري النقل للموقع المحفوظ: x={self.fixed_position.x} z={self.fixed_position.z}"
            )
            await self._go_to_fixed()
        else:
            await self._detect_and_save_position()

    async def _detect_and_save_position(self) -> None:
        try:
            response = await self.highrise.get_room_users()
            if not hasattr(response, "content"):
                return
            for user, position in response.content:
                if user.id == self.bot_user_id and isinstance(position, Position):
                    self.fixed_position = position
                    save_position_to_file(position)
                    logger.info(
                        f"تم حفظ الموقع تلقائياً: x={position.x} y={position.y} z={position.z}"
                    )
                    break
        except Exception as e:
            logger.error(f"خطأ في تحديد الموقع: {e}")

    async def _go_to_fixed(self) -> None:
        if not self.fixed_position or not self.bot_user_id:
            return
        self._teleporting = True
        self._last_teleport = time.monotonic()
        try:
            await self.highrise.teleport(self.bot_user_id, self.fixed_position)
        except Exception as e:
            logger.error(f"خطأ في النقل للموقع الثابت: {e}")
        finally:
            await asyncio.sleep(1.5)
            self._teleporting = False

    async def on_user_join(self, user: User, position) -> None:
        if user.id == self.bot_user_id:
            return
        username_lower = user.username.lower()
        welcome_msg = self.custom_welcomes.get(username_lower, DEFAULT_WELCOME)
        try:
            await self.highrise.chat(f"@{user.username} {welcome_msg}")
            logger.info(f"تم الترحيب بـ {user.username}")
        except Exception as e:
            logger.error(f"خطأ في إرسال الترحيب: {e}")

    async def on_user_move(self, user: User, destination) -> None:
        if user.id != self.bot_user_id:
            return
        if self.fixed_position is None or self._teleporting:
            return

        now = time.monotonic()
        if now - self._last_teleport < 4.0:
            return

        if isinstance(destination, Position):
            dx = abs(destination.x - self.fixed_position.x)
            dz = abs(destination.z - self.fixed_position.z)
            if dx < 0.5 and dz < 0.5:
                return

        logger.info("البوت تحرك — جاري العودة للموقع الثابت...")
        await self._go_to_fixed()

    async def on_message(
        self,
        user_id: str,
        conversation_id: str,
        is_new_conversation: bool,
    ) -> None:
        try:
            logger.info(f"رسالة واردة من user_id={user_id}")
            await asyncio.sleep(0.5)

            response = await self.highrise.get_messages(conversation_id)
            if isinstance(response, Exception):
                logger.error(f"get_messages أرجع خطأ: {response}")
                return
            if not hasattr(response, "messages") or not response.messages:
                logger.warning("get_messages: لا توجد رسائل")
                return

            logger.info(f"عدد الرسائل المسترجعة: {len(response.messages)}")

            content = None
            for msg in response.messages:
                logger.info(f"  رسالة: sender={msg.sender_id} | content={msg.content!r}")
                if msg.sender_id == user_id:
                    content = msg.content.strip()
                    break

            if content is None:
                logger.warning(f"لم يتم العثور على رسالة من {user_id}")
                return

            logger.info(f"تنفيذ الأمر: {content!r}")
            await self._handle_command(conversation_id, content)

        except Exception as e:
            logger.error(f"خطأ في معالجة الرسالة: {e}", exc_info=True)

    async def _handle_command(self, conversation_id: str, message: str) -> None:

        # ── موقع ──────────────────────────────────────────────
        if message == "موقع":
            if self.fixed_position:
                p = self.fixed_position
                await self._reply(
                    conversation_id,
                    f"📍 الموقع الثابت الحالي:\nx={round(p.x,2)} | y={round(p.y,2)} | z={round(p.z,2)}\n\n"
                    "يمكنك تغييره بـ: انتقل: x z\nأو تحريكه بـ: يمين / يسار / أمام / خلف"
                )
            else:
                await self._reply(conversation_id, "❌ لم يتم تحديد موقع ثابت بعد.")
            return

        # ── أوامر التحريك (نودج) ──────────────────────────────
        if message in ("يمين", "يسار", "أمام", "خلف"):
            await self._nudge(conversation_id, message)
            return

        # ── انتقل: x z ───────────────────────────────────────
        if message.startswith("انتقل:"):
            parts = message[6:].strip().split()
            if len(parts) == 2:
                try:
                    nx, nz = float(parts[0]), float(parts[1])
                    y = self.fixed_position.y if self.fixed_position else 0.1
                    await self._set_position(conversation_id, nx, y, nz)
                    return
                except ValueError:
                    pass
            await self._reply(conversation_id, "❌ الصيغة الصحيحة: انتقل: x z\nمثال: انتقل: 15.5 6.0")
            return

        # ── قائمة الترحيب ─────────────────────────────────────
        if message == "قائمة":
            if not self.custom_welcomes:
                reply = "📭 لا توجد رسائل ترحيب خاصة حتى الآن."
            else:
                lines = ["📋 قائمة الترحيبات الخاصة:"]
                for uname, msg in self.custom_welcomes.items():
                    lines.append(f"• {uname}: {msg}")
                reply = "\n".join(lines)
            await self._reply(conversation_id, reply)
            return

        # ── حذف: اسم ─────────────────────────────────────────
        if message.startswith("حذف:"):
            target = message[4:].strip().lower()
            if target in self.custom_welcomes:
                del self.custom_welcomes[target]
                save_welcomes(self.custom_welcomes)
                await self._reply(conversation_id, "تم ✅")
            else:
                await self._reply(conversation_id, f"❌ لا يوجد ترحيب خاص لـ @{target}")
            return

        # ── اسم: رسالة ───────────────────────────────────────
        if ":" in message:
            parts = message.split(":", 1)
            target_username = parts[0].strip().lower()
            welcome_text = parts[1].strip()
            if target_username and welcome_text:
                self.custom_welcomes[target_username] = welcome_text
                save_welcomes(self.custom_welcomes)
                await self._reply(conversation_id, "تم ✅")
                return

        await self._reply(conversation_id, HELP_MESSAGE)

    async def _nudge(self, conversation_id: str, direction: str) -> None:
        if not self.fixed_position:
            await self._reply(conversation_id, "❌ لم يتم تحديد موقع بعد.")
            return
        p = self.fixed_position
        nx, nz = p.x, p.z
        if direction == "يمين":
            nx += NUDGE_STEP
        elif direction == "يسار":
            nx -= NUDGE_STEP
        elif direction == "أمام":
            nz -= NUDGE_STEP
        elif direction == "خلف":
            nz += NUDGE_STEP
        await self._set_position(conversation_id, nx, p.y, nz)

    async def _set_position(self, conversation_id: str, x: float, y: float, z: float) -> None:
        new_pos = Position(x=x, y=y, z=z, facing="FrontRight")
        self.fixed_position = new_pos
        save_position_to_file(new_pos)
        logger.info(f"تم تعيين موقع جديد: x={x} y={y} z={z}")
        await self._go_to_fixed()
        await self._reply(
            conversation_id,
            f"تم ✅\n📍 الموقع الجديد: x={round(x,2)} | z={round(z,2)}"
        )

    async def _reply(self, conversation_id: str, text: str) -> None:
        try:
            await self.highrise.send_message(conversation_id, text)
        except Exception as e:
            logger.error(f"خطأ في إرسال الرسالة: {e}")


async def run_bot_forever():
    token = os.environ.get("HIGHRISE_BOT_TOKEN")
    room_id = os.environ.get("HIGHRISE_ROOM_ID")

    if not token or not room_id:
        logger.error("يرجى تعيين HIGHRISE_BOT_TOKEN و HIGHRISE_ROOM_ID")
        return

    retry_delay = 5
    while True:
        try:
            logger.info(f"جاري الاتصال بالغرفة {room_id} ...")
            definition = BotDefinition(bot=WelcomeBot(), room_id=room_id, api_token=token)
            await main([definition])
        except Exception as e:
            logger.error(f"انقطع الاتصال: {e}")
            logger.info(f"إعادة المحاولة بعد {retry_delay} ثانية...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 60)
        else:
            retry_delay = 5


if __name__ == "__main__":
    asyncio.run(run_bot_forever())
