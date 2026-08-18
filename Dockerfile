FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV SIGNALBOT_DATA_DIR=/data \
    TZ=Asia/Jakarta \
    PYTHONUNBUFFERED=1

CMD ["python", "-m", "telegram_bot.main"]
