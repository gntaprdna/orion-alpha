"""telegram_bot.loading — Helper untuk loading state UX.

Pattern yang didorong:
    async with Loading(update, "Menganalisa swing setup...") as msg:
        result = await do_heavy_work()
        await msg.finalize(result_text, reply_markup=kb, parse_mode=ParseMode.HTML)

Loading message tampil dulu, hasil akhir menggantikannya (edit) supaya chat
tidak cluttered dengan 2 pesan (loading + result).
"""
import logging
from telegram import Update
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)


class Loading:
    """Async context manager untuk loading → result pattern."""

    def __init__(self, update: Update, prompt: str, emoji: str = "⏳"):
        self.update = update
        self.prompt = f"{emoji}  {prompt}"
        self._msg = None

    async def __aenter__(self):
        try:
            self._msg = await self.update.message.reply_text(self.prompt)
        except Exception as e:
            logger.warning(f"[loading] send prompt gagal: {e}")
            self._msg = None
        return self

    async def __aexit__(self, exc_type, exc, tb):
        # Kalau exception terjadi, tampilkan error — edit dulu, fallback kirim
        # pesan baru kalau edit gagal. Tanpa fallback, user ke-stuck liat
        # "⏳ Loading..." yang ga pernah ter-resolve.
        if exc is not None:
            err_text = f"❌ Terjadi error: {str(exc)[:200]}"
            edited = False
            if self._msg is not None:
                try:
                    await self._msg.edit_text(err_text)
                    edited = True
                except Exception as e:
                    logger.warning(f"[loading] edit error-state gagal: {e}")
            if not edited:
                try:
                    await self.update.message.reply_text(err_text)
                except Exception as e:
                    logger.warning(f"[loading] reply error-state gagal: {e}")
        return False  # jangan swallow exception

    async def finalize(self, text: str, reply_markup=None, parse_mode=ParseMode.HTML):
        """Edit loading message menjadi hasil akhir."""
        if self._msg is None:
            # Fallback kalau loading message gagal dikirim
            await self.update.message.reply_text(
                text, reply_markup=reply_markup, parse_mode=parse_mode
            )
            return
        try:
            await self._msg.edit_text(
                text, reply_markup=reply_markup, parse_mode=parse_mode,
            )
        except Exception as e:
            # Fallback: kirim pesan baru kalau edit gagal (mis. konten terlalu panjang)
            logger.warning(f"[loading] edit gagal, kirim baru: {e}")
            await self.update.message.reply_text(
                text, reply_markup=reply_markup, parse_mode=parse_mode
            )
