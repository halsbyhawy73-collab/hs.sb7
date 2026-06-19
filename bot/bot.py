import asyncio
import json
import os
import logging
from pathlib import Path
from highrise import BaseBot
from highrise.__main__ import main, BotDefinition
from highrise.models import User, Position, AnchorPosition

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

WELCOMES_FILE = Path(__file__).parent / "custom_welcomes.json"
DEFAULT_WELCOME = "أهلاً وسهلاً بك في الغرفة! 🎉✨"

HELP_MESSAGE = (
    "📋 الأوامر المتاحة:\n"
    "• لتعيين ترحيب خاص: اكتب  اسم_المستخدم: نص الترحيب\n"
    "• لحذف ترحيب خاص: اكتب  حذف: اسم_المستخدم\n"
    "• لعرض القائمة: اكتب  قائمة"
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


class WelcomeBot(BaseBot):
    def __init__(self):
        super().__init__()
        self.custom_welcomes: dict = load_welcomes()
        self.bot_user_id: str | None = None
        self.door_position: Position | None = None
        self._teleporting: bool = False
        self._last_teleport: float = 0.0

    async def on_start(self, session_metadata) -> None:
        self.bot_user_id = session_metadata.user_id
        self._teleporting = False
        logger.info(f"البوت اتصل بنجاح! معرف البوت: {self.bot_user_id}")

        await asyncio.sleep(2)
        await self._save_door_position()

    async def _save_door_position(self) -> None:
        try:
            response = await self.highrise.get_room_users()
            if not hasattr(response, "content"):
                return
            for user, position in response.content:
                if user.id == self.bot_user_id:
                    if isinstance(position, Position):
                        self.door_position = position
                        logger.info(
                            f"تم حفظ موقع الباب: x={position.x} y={position.y} z={position.z}"
                        )
                    break
        except Exception as e:
            logger.error(f"خطأ في حفظ موقع الباب: {e}")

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
        if self.door_position is None:
            return
        if self._teleporting:
            return

        import time
        now = time.monotonic()
        if now - self._last_teleport < 3.0:
            return

        if isinstance(destination, Position):
            dx = abs(destination.x - self.door_position.x)
            dz = abs(destination.z - self.door_position.z)
            if dx < 0.5 and dz < 0.5:
                return

        logger.info("تم اكتشاف حركة البوت، جاري العودة للباب...")
        self._teleporting = True
        self._last_teleport = now
        try:
            await asyncio.sleep(0.5)
            await self.highrise.teleport(self.bot_user_id, self.door_position)
        except Exception as e:
            logger.error(f"خطأ في إعادة البوت للباب: {e}")
        finally:
            await asyncio.sleep(1.0)
            self._teleporting = False

    async def on_message(
        self,
        user_id: str,
        conversation_id: str,
        is_new_conversation: bool,
    ) -> None:
        try:
            response = await self.highrise.get_messages(conversation_id)
            if isinstance(response, Exception) or not hasattr(response, "messages") or not response.messages:
                return

            last_msg = response.messages[0]
            if not hasattr(last_msg, "content"):
                return

            message = last_msg.content.strip()
            await self._handle_command(conversation_id, message)

        except Exception as e:
            logger.error(f"خطأ في معالجة الرسالة: {e}")

    async def _handle_command(self, conversation_id: str, message: str) -> None:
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

        if message == "موقع":
            if self.door_position:
                await self._reply(
                    conversation_id,
                    f"📍 موقع الباب الحالي:\nx={self.door_position.x} | y={self.door_position.y} | z={self.door_position.z}"
                )
            else:
                await self._reply(conversation_id, "❌ لم يتم تحديد موقع الباب بعد.")
            return

        if message.startswith("حذف:"):
            target = message[4:].strip().lower()
            if target in self.custom_welcomes:
                del self.custom_welcomes[target]
                save_welcomes(self.custom_welcomes)
                await self._reply(conversation_id, "تم ✅")
            else:
                await self._reply(conversation_id, f"❌ لا يوجد ترحيب خاص لـ @{target}")
            return

        if ":" in message:
            parts = message.split(":", 1)
            target_username = parts[0].strip().lower()
            welcome_text = parts[1].strip()

            if not target_username or not welcome_text:
                await self._reply(conversation_id, HELP_MESSAGE)
                return

            self.custom_welcomes[target_username] = welcome_text
            save_welcomes(self.custom_welcomes)
            await self._reply(conversation_id, "تم ✅")
            return

        await self._reply(conversation_id, HELP_MESSAGE)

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
