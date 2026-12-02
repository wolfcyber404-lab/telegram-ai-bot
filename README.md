# 🤖 Telegram Bot Chat AI — Gratis Tanpa Kartu Kredit

Bot Telegram yang membalas pesan pakai API LLM (OpenAI-compatible).
Di-host gratis di **Render Free Tier** — cukup email, tanpa kartu kredit, tanpa nomor HP.

## Spesifikasi gratis yang dipakai

| Komponen | Layanan | Syarat |
|---|---|---|
| Hosting bot 24/7 | Render Free (512 MB RAM, 750 jam/bulan) | Email saja |
| Situs health check | ikut di service yang sama | — |
| API LLM | OpenAI / DeepSeek / Groq / OpenRouter / Gemini | Butuh API key (ada yang gratis) |

---

## Langkah 1 — Buat bot di Telegram

1. Buka Telegram, chat **@BotFather**
2. Kirim `/newbot`
3. Isi nama & username (harus diakhiri `bot`)
4. **Salin token** format `123456789:ABC...` → ini `TELEGRAM_BOT_TOKEN`

## Langkah 2 — Dapatkan API key LLM

Pilih salah satu (semuanya OpenAI-compatible):

| Provider | Base URL | Model | Biaya |
|---|---|---|---|
| **Groq** (tercepat, ada gratis) | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` | Ada free tier |
| **OpenRouter** | `https://openrouter.ai/api/v1` | `meta-llama/llama-3.3-70b-instruct:free` | Banyak model `:free` |
| **Google Gemini** | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-2.0-flash` | Ada free tier |
| **DeepSeek** | `https://api.deepseek.com/v1` | `deepseek-chat` | Bayar, murah |
| **OpenAI** | `https://api.openai.com/v1` | `gpt-4o-mini` | Bayar |

Daftar → buat API key → simpan. Contoh di bawah memakai **Groq**.

## Langkah 3 — Uji lokal (opsional)

```bash
cd telegram-ai-bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export TELEGRAM_BOT_TOKEN="token-dari-botfather"
export LLM_API_KEY="key-dari-groq"
export LLM_BASE_URL="https://api.groq.com/openai/v1"
export LLM_MODEL="llama-3.3-70b-versatile"

python bot.py
```

Buka bot di Telegram → kirim `/start` → coba chat.

## Langkah 4 — Deploy ke Render (gratis, tanpa kartu)

1. Push repo ini ke GitHub:
   ```bash
   git init && git add . && git commit -m "telegram ai bot"
   gh repo create telegram-ai-bot --private --source=. --push
   # atau buat repo baru di github.com lalu:
   # git remote add origin https://github.com/USERNAME/telegram-ai-bot.git
   # git push -u origin main
   ```
2. Buka **[render.com](https://render.com)** → Sign up with GitHub (email saja, **tidak ada kolom kartu**)
3. **New → Web Service** → pilih repo `telegram-ai-bot`
4. Isi:
   - Runtime: **Python**
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python bot.py`
   - Instance Type: **Free**
5. Tab **Environment** → tambahkan:
   - `TELEGRAM_BOT_TOKEN` = token BotFather
   - `LLM_API_KEY` = key Groq kamu
   - `LLM_BASE_URL` = `https://api.groq.com/openai/v1`
   - `LLM_MODEL` = `llama-3.3-70b-versatile`
6. **Create Web Service** → tunggu build selesai → buka URL `https://telegram-ai-bot.onrender.com/health` harus membalas `{"status":"ok"}`
7. Chat bot di Telegram. Selesai ✅

> **Penting:** bot ini jalan dengan *long polling* (outbound). Render mematikan Free service setelah 15 menit tanpa traffic **masuk**, jadi jaga health check tetap di-ping — misal pasang monitor gratis di **UptimeRobot** / **cron-job.org** setiap 5 menit ke URL `/health`.

## Perintah bot

| Perintah | Fungsi |
|---|---|
| `/start`, `/help` | Bantuan |
| `/reset` | Hapus riwayat percakapan |
| `/model` | Info model & endpoint aktif |
| *(teks bebas)* | Ditanyakan ke AI |

## Konfigurasi via Environment Variable

| Var | Wajib | Default | Keterangan |
|---|---|---|---|
| `TELEGRAM_BOT_TOKEN` | ✅ | — | Token dari @BotFather |
| `LLM_API_KEY` | ✅ | — | API key LLM |
| `LLM_BASE_URL` | | `https://api.openai.com/v1` | Endpoint OpenAI-compatible |
| `LLM_MODEL` | | `gpt-4o-mini` | Nama model |
| `SYSTEM_PROMPT` | | (prompt asisten) | Personalitas bot |
| `MAX_HISTORY_MESSAGES` | | `20` | Panjang riwayat per chat |
| `MAX_TOKENS` | | `1024` | Maks token jawaban |
| `TEMPERATURE` | | `0.7` | Kreativitas (0–1) |
| `HTTP_TIMEOUT` | | `120` | Timeout API detik |

## Batasan (jujur)

- **Free Render**: 512 MB RAM, 750 jam/bulan, **bisa sleep** kalau tidak ada ping health check, tanpa SSH, filesystem hilang tiap redeploy (bot ini tidak butuh disk).
- **Bukan production**: untuk produksi serius, sewa VPS $1–2/bulan.
- **API LLM**: kalau pakai provider berbayar, tagihan tergantung pemakaian. Pakai model `:free` untuk nol biaya.
