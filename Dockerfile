FROM python:3.10-slim

# システムの依存パッケージ（ffmpeg等）をインストール
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# requirements.txtをコピーしてPythonパッケージをインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ソースコードをコピー
COPY . .

# Render側の環境変数PORTが割り当てられる想定
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
