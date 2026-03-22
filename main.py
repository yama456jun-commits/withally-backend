import os
import shutil
import tempfile
import imageio_ffmpeg
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from dotenv import load_dotenv
from dotenv import load_dotenv

# 環境変数のロード
load_dotenv(dotenv_path="../.env")
OPENAI_API_KEY = os.getenv("VITE_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    print("WARNING: OPENAI_API_KEY is not set. Whisper API calls require an API key from the frontend.")

app = FastAPI(title="Withally Secure Audio Processor API")

# フロントエンドからのCORS許可
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 実際の運用時はフロントエンドのURLに絞る
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Secure Audio Processor API is running."}

@app.post("/upload-audio")
async def upload_audio(file: UploadFile = File(...), api_key: str = Form(None)):
    key = api_key or OPENAI_API_KEY
    if key != 'sk-test-mock-key':
        client = OpenAI(api_key=key)

    if not file.filename.endswith((".webm", ".mp3", ".m4a", ".wav", ".ogg")):
        raise HTTPException(status_code=400, detail="Unsupported file format.")

    # 拡張子を取得（デフォルトは .webm を想定）
    ext = os.path.splitext(file.filename)[1] or ".webm"
    
    # セキュア処理のため、一時ファイルを生成し、後で必ず破棄する
    temp_input_path = None
    temp_output_path = None

    try:
        # 1. ユーザーから送信されたファイルをサーバーの一時領域に保存
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_input:
            shutil.copyfileobj(file.file, temp_input)
            temp_input_path = temp_input.name
        
        # 2. Pydub の代わりに ffmpeg を直接コールして一括で処理
        # - 無音カット (silenceremove)
        # - MP3 16kbps モノラルへ圧縮
        
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp_output:
            temp_output_path = temp_output.name

        try:
            import subprocess
            subprocess.run([
                ffmpeg_exe,
                "-y",  # 上書き許可
                "-i", temp_input_path,
                # silenceremove: 先頭・中間の無音部分を削除 (-40dB以下の無音が0.7秒以上続く箇所)
                "-af", "silenceremove=stop_periods=-1:stop_duration=0.7:stop_threshold=-40dB",
                "-b:a", "16k",
                "-ac", "1",
                temp_output_path
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to compress audio via ffmpeg: {str(e)}")

        # 3. Whisper API に送信
        transcript_text = ""
        if key == 'sk-test-mock-key':
            transcript_text = "【テスト成功】これはE2Eテスト用のモック文字起こしデータです！音声ファイルはサーバーで無音カット・圧縮され、この直後に完全破棄されます。"
        else:
            with open(temp_output_path, "rb") as out_file:
                transcript = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=out_file,
                    language="ja"
                )
                transcript_text = transcript.text

        # 結果を返却
        return {"status": "success", "text": transcript_text}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
    finally:
        # 6. 【重要】 処理の成否に関わらず、一時ファイルを物理的に完全削除
        if temp_input_path and os.path.exists(temp_input_path):
            try:
                os.remove(temp_input_path)
            except:
                pass
        
        if temp_output_path and os.path.exists(temp_output_path):
            try:
                os.remove(temp_output_path)
            except:
                pass
