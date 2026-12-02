#!/usr/bin/env python3
"""Bot Telegram chat AI berbasis API LLM (kompatibel OpenAI).

Gratis di-host di Render Free Tier / Cloudflare Workers, tanpa kartu kredit.
"""

from __future__ import annotations

import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# --------------------------------------------------------------------------- #
# Konfigurasi (semua dari environment variable)
# --------------------------------------------------------------------------- #
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "qwen/qwen3.8-27b").strip()

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "Kamu adalah asisten Telegram yang membantu. Balas dengan bahasa yang "
    "digunakan pengguna (Bahasa Indonesia adalah default), singkat, jelas, "
    "dan ramah. Jangan gunakan format Markdown panjang.",
)
MAX_HISTORY = int(os.getenv("MAX_HISTORY_MESSAGES", "20"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1024"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "120"))

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")

# Riwayat percakapan per chat_id
history: dict[int, list[dict]] = {}


# --------------------------------------------------------------------------- #
# Health check — agar Render tidak mematikan service (butuh traffic masuk)
# --------------------------------------------------------------------------- #
class _HealthHandler(BaseHTTPRequestHandler):
    def _ok(self) -> None:
        body = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?")[0] in ("/", "/health", "/ping"):
            self._ok()
        else:
            self.send_response(404)
            self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        self._ok()

    def log_message(self, *args) -> None:  # senyapkan akses log
        pass


def start_health_server() -> None:
    port = int(os.getenv("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    log.info("Health check aktif di http://0.0.0.0:%s/health", port)
    server.serve_forever()


# --------------------------------------------------------------------------- #
# Pemanggilan API LLM
# --------------------------------------------------------------------------- #
async def ask_llm(messages: list[dict]) -> str:
    headers = {"Authorization": f"Bearer {LLM_API_KEY}"}
    url = f"{LLM_BASE_URL}/chat/completions"

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        # Percobaan pertama: parameter lengkap
        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
        }
        resp = await client.post(url, json=payload, headers=headers)

        # Beberapa model (o-series / GPT-5) menolak temperature & max_tokens.
        # Kalau 400, coba ulang hanya dengan model + messages.
        if resp.status_code == 400:
            payload = {"model": LLM_MODEL, "messages": messages}
            resp = await client.post(url, json=payload, headers=headers)

        resp.raise_for_status()
        data = resp.json()

    try:
        content = (data["choices"][0]["message"].get("content") or "").strip()
    except (KeyError, IndexError, AttributeError) as exc:
        raise RuntimeError(f"Format respons API tidak dikenal: {data}") from exc

    if not content:
        # Model reasoning (mis. gpt-oss) bisa menghabiskan token untuk
        # "reasoning" sehingga content kosong.
        raise RuntimeError(
            "Model mengembalikan jawaban kosong. Naikkan MAX_TOKENS, atau "
            "pilih model non-reasoning (mis. qwen/qwen3.8-27b)."
        )
    return content


def trim_history(msgs: list[dict]) -> None:
    """Simpan system prompt + MAX_HISTORY pesan terakhir."""
    if len(msgs) <= MAX_HISTORY + 1:
        return
    system = msgs[0] if msgs and msgs[0].get("role") == "system" else None
    kept = msgs[-MAX_HISTORY:]
    msgs[:] = ([system] if system else []) + kept


# --------------------------------------------------------------------------- #
# Handler perintah
# --------------------------------------------------------------------------- #
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.info(
        "PESAN MASUK chat=%s user=%s: /start",
        update.effective_chat.id,
        getattr(update.effective_user, "username", None)
        or getattr(update.effective_user, "first_name", None),
    )
    await cmd_help(update, context)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 Bot Chat AI\n\n"
        "Kirim saja pesan apa pun, nanti saya balas pakai AI.\n\n"
        "Perintah:\n"
        "/reset — hapus riwayat percakapan\n"
        "/model — lihat model yang dipakai\n"
        "/help — tampilkan bantuan ini\n\n"
        f"Model aktif: {LLM_MODEL}"
    )


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    history.pop(update.effective_chat.id, None)
    await update.message.reply_text("🧹 Riwayat percakapan dihapus.")


async def cmd_model(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        f"🧠 Model: {LLM_MODEL}\n"
        f"Endpoint: {LLM_BASE_URL}\n"
        f"Riwayat tersimpan: {len(history.get(update.effective_chat.id, []))} pesan"
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user_text = update.message.text
    log.info(
        "PESAN MASUK chat=%s user=%s: %r",
        chat_id,
        getattr(update.effective_user, "username", None)
        or getattr(update.effective_user, "first_name", None),
        user_text[:120],
    )

    msgs = history.setdefault(
        chat_id, [{"role": "system", "content": SYSTEM_PROMPT}]
    )
    msgs.append({"role": "user", "content": user_text})
    trim_history(msgs)

    await context.bot.send_chat_action(
        chat_id=chat_id, action=ChatAction.TYPING
    )

    try:
        answer = await ask_llm(msgs)
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:400]
        log.error("HTTP %s dari API LLM: %s", exc.response.status_code, detail)
        msgs.pop()  # buang pesan user yang gagal
        answer = (
            f"⚠️ API LLM menolak permintaan (HTTP {exc.response.status_code}).\n"
            f"{detail}\n\n"
            "Cek LLM_API_KEY / LLM_BASE_URL / LLM_MODEL di pengaturan service."
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("Gagal memanggil API LLM")
        msgs.pop()
        answer = f"⚠️ Terjadi kesalahan: {exc}"

    if answer:
        msgs.append({"role": "assistant", "content": answer})
        log.info("BALASAN TERKIRIM (%d char): %r", len(answer), answer[:120])
        await update.message.reply_text(answer)
    else:
        await update.message.reply_text("⚠️ Model tidak mengembalikan jawaban.")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Error saat memproses update %s: %s", update, context.error, exc_info=context.error)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    problems = []
    if not TOKEN:
        problems.append("TELEGRAM_BOT_TOKEN kosong (ambil dari @BotFather)")
    if not LLM_API_KEY:
        problems.append("LLM_API_KEY kosong")
    if problems:
        raise SystemExit(
            "Konfigurasi belum lengkap:\n- "
            + "\n- ".join(problems)
            + "\n\nIsi environment variable-nya, lalu jalankan ulang."
        )

    threading.Thread(target=start_health_server, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], cmd_help))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CommandHandler("model", cmd_model))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)

    # Untuk GitHub Actions: job punya batas waktu (6 jam). Berhenti dengan
    # rapi sebelum batas, lalu jadwal workflow menjalankannya lagi ->
    # jadi bot tetap jalan 24/7 tanpa putus.
    run_seconds = int(os.getenv("RUN_SECONDS", "0"))
    if run_seconds > 0:
        def _stop() -> None:
            log.info(
                "RUN_SECONDS tercapai (%ss) — berhenti, akan dilanjutkan "
                "oleh jadwal workflow berikutnya.",
                run_seconds,
            )
            os._exit(0)

        timer = threading.Timer(run_seconds, _stop)
        timer.daemon = True
        timer.start()
        log.info("Auto-stop aktif setelah %s detik.", run_seconds)

    log.info("Bot berjalan. model=%s base=%s", LLM_MODEL, LLM_BASE_URL)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
