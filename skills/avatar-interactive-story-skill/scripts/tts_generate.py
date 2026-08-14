#!/usr/bin/env python3
"""TTS 语音合成 CLI 工具。

通过 SAMI WebSocket API 将文本转换为语音音频文件。

用法：
  python3 tts_generate.py \
    --speaker "ICL_c797a8f5b575" \
    --text "你好，欢迎来到我的世界" \
    --output ./output/tts_root.wav

常用音色代码：
  ICL_xxx          - 克隆音色（ICL开头）
  zh_male_xxx      - 预置男声
  zh_female_xxx    - 预置女声
"""

import argparse
import asyncio
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
import wave
from pathlib import Path
from typing import Optional

import requests
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = SKILL_DIR / "config.json"


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE) as f:
        cfg = json.load(f)
    return {k: v for k, v in cfg.items() if v}


def sha256_hmac(key: str, data: Optional[bytes]) -> str:
    key_bytes = bytes(key, "utf-8")
    if data is None:
        data = b""
    return hmac.new(key_bytes, data, hashlib.sha256).hexdigest()


def get_tts_token(access_key: str, secret_key: str, appkey: str) -> Optional[str]:
    api_url = "https://sami.bytedance.com/internal/api/v1/token"
    api_version = "auth-v1"
    timestamp = int(time.time())
    expiration = 86400

    sign_key_info = bytes(f"{api_version}/{access_key}/{timestamp}/{expiration}", "utf-8")
    sign_key = hmac.new(bytes(secret_key, "utf-8"), sign_key_info, hashlib.sha256).hexdigest()
    signature = hmac.new(bytes(sign_key, "utf-8"), b"", hashlib.sha256).hexdigest()

    params = {
        "version": api_version,
        "access_key": access_key,
        "appkey": appkey,
        "timestamp": timestamp,
        "expiration": expiration,
        "signature": signature,
    }

    resp = requests.get(api_url, params=params, timeout=10)
    if resp.status_code != 200:
        logger.error("获取 TTS token 失败: %s", resp.text)
        return None
    return resp.json().get("token")


async def tts_websocket(token: str, appkey: str, speaker: str, text: str) -> bytes:
    api_url = "ws://sami.bytedance.com/internal/api/v1/ws"
    payload = {
        "text": text,
        "speaker": speaker,
        "audio_config": {
            "format": "pcm",
            "speech_rate": 0,
            "enable_timestamp": False,
            "sample_rate": 44100,
        },
    }
    req = {
        "token": token,
        "appkey": appkey,
        "namespace": "TTS",
        "event": "StartTask",
        "payload": json.dumps(payload),
    }

    binary_data = b""
    async with websockets.connect(api_url, ping_interval=None) as ws:
        await ws.send(json.dumps(req))
        req["event"] = "FinishTask"
        await ws.send(json.dumps(req))

        while True:
            res = await ws.recv()
            if isinstance(res, str):
                res_dict = json.loads(res)
                if res_dict.get("status_code") and res_dict["status_code"] != 20000000:
                    raise RuntimeError(f"TTS 任务失败: {res_dict}")
                if res_dict.get("event") == "TaskFinished":
                    break
                if "data" in res_dict:
                    break
            else:
                binary_data += res

    return binary_data


def save_pcm_to_wav(pcm_data: bytes, file_path: str, channels: int = 1, sample_width: int = 2, framerate: int = 44100):
    with wave.open(file_path, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(framerate)
        wav_file.writeframes(pcm_data)


def generate_tts(speaker: str, text: str, output: str) -> dict:
    cfg = load_config()
    access_key = cfg.get("tts_access_key") or os.getenv("TTS_ACCESS_KEY", "")
    secret_key = cfg.get("tts_secret_key") or os.getenv("TTS_SECRET_KEY", "")
    appkey = cfg.get("tts_appkey") or os.getenv("TTS_APPKEY", "")

    if not all([access_key, secret_key, appkey]):
        return {
            "success": False,
            "error": "TTS 未配置。请运行 seedance_generate.py --setup 配置 TTS 密钥。",
        }

    token = get_tts_token(access_key, secret_key, appkey)
    if not token:
        return {"success": False, "error": "获取 TTS token 失败"}

    try:
        pcm_data = asyncio.run(tts_websocket(token, appkey, speaker, text))
    except Exception as exc:
        return {"success": False, "error": f"TTS 合成失败: {exc}"}

    if not pcm_data:
        return {"success": False, "error": "TTS 返回空数据"}

    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    save_pcm_to_wav(pcm_data, str(output_path))

    if output_path.exists() and output_path.stat().st_size > 0:
        logger.info("TTS 生成成功: %s (%d bytes)", output_path, output_path.stat().st_size)
        return {"success": True, "audio_path": str(output_path.resolve())}
    else:
        return {"success": False, "error": "生成的音频文件为空"}


def main():
    parser = argparse.ArgumentParser(description="TTS 语音合成工具")
    parser.add_argument("--speaker", type=str, required=True, help="音色代码（如 ICL_c797a8f5b575）")
    parser.add_argument("--text", type=str, required=True, help="要合成的文本")
    parser.add_argument("--output", type=str, required=True, help="输出音频文件路径（.wav）")
    args = parser.parse_args()

    result = generate_tts(args.speaker, args.text, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("success") else 1)


if __name__ == "__main__":
    main()
