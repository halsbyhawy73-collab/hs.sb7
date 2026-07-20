#!/bin/bash
# سكريبت تشغيل الإنتاج — يشغّل البوت وسيرفر API معاً

echo "=== تثبيت متطلبات Python ==="
pip install -r bot/requirements.txt -q 2>&1 || echo "تحذير: فشل تثبيت بعض المتطلبات، المحاولة بالمتاح..."

echo "=== تشغيل سيرفر API في الخلفية ==="
PORT=8080 NODE_ENV=production node --enable-source-maps artifacts/api-server/dist/index.mjs &
API_PID=$!

echo "=== تشغيل بوت Highrise ==="
python3 bot/bot.py
EXIT_CODE=$?

echo "البوت توقف برمز: $EXIT_CODE — إيقاف سيرفر API"
kill $API_PID 2>/dev/null
exit $EXIT_CODE
