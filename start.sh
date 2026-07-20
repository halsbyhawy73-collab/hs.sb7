#!/bin/bash
# سكريبت تشغيل الإنتاج — يشغّل البوت وسيرفر API معاً

set -e

echo "=== تثبيت متطلبات Python ==="
pip install -r bot/requirements.txt -q

echo "=== تشغيل سيرفر API في الخلفية ==="
PORT=8080 NODE_ENV=production node --enable-source-maps artifacts/api-server/dist/index.mjs &
API_PID=$!

echo "=== تشغيل بوت Highrise ==="
python3 bot/bot.py
