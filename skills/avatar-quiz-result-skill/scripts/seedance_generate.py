#!/usr/bin/env python3
"""Seedance 2.0 视频生成 CLI 工具。

支持两种模式：
  1. 单条生成：指定 --prompt 直接生成单个视频
  2. 批量生成：指定 --batch video_results.json 串行生成，实时更新状态

用法：
  # 首次配置
  python3 seedance_generate.py --setup

  # 单条生成
  python3 seedance_generate.py \
    --prompt "视频描述prompt" \
    --ref-images img1.png img2.png \
    --output-dir ./output \
    --ratio 9:16 --duration 5 --resolution 720p

  # 批量生成（读取 video_results.json，串行处理每个节点）
  python3 seedance_generate.py \
    --batch ./output/video_results.json \
    --output-dir ./output \
    --ratio 9:16 --duration 5 --resolution 720p
"""

import argparse
import base64
import json
import logging
import mimetypes
import os
import sys
import time
from pathlib import Path
from typing import Optional
from uuid import uuid4

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = SKILL_DIR / "config.json"

DEFAULT_CONFIG = {
    "seedance_api_key": "",
    "seedance_model": "ep-20260312200506-bnmjz",
    "seedance_base_url": "https://ark-cn-beijing.bytedance.net/api/v3",
    "tts_access_key": "",
    "tts_secret_key": "",
    "tts_appkey": "",
}


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return DEFAULT_CONFIG.copy()
    with open(CONFIG_FILE) as f:
        cfg = json.load(f)
    merged = DEFAULT_CONFIG.copy()
    merged.update({k: v for k, v in cfg.items() if v})
    return merged


def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    logger.info("配置已保存到 %s", CONFIG_FILE)


def setup_interactive() -> None:
    cfg = load_config()
    print("\n=== Avatar Film 配置 ===\n")
    print(f"配置文件位置: {CONFIG_FILE}\n")

    print("请输入 Seedance 视频生成 API Key（必填）：")
    api_key = input(f"  当前值: {cfg.get('seedance_api_key') or '未配置'}\n  新值（回车跳过）: ").strip()
    if api_key:
        cfg["seedance_api_key"] = api_key

    print("\nSeedance Model Endpoint（回车使用默认值）：")
    model = input(f"  当前值: {cfg.get('seedance_model', DEFAULT_CONFIG['seedance_model'])}\n  新值: ").strip()
    if model:
        cfg["seedance_model"] = model

    print("\nSeedance Base URL（回车使用默认值）：")
    base_url = input(f"  当前值: {cfg.get('seedance_base_url', DEFAULT_CONFIG['seedance_base_url'])}\n  新值: ").strip()
    if base_url:
        cfg["seedance_base_url"] = base_url

    print("\n--- TTS 配置（可选，用于语音合成）---")
    print("TTS Access Key：")
    tts_ak = input(f"  当前值: {cfg.get('tts_access_key') or '未配置'}\n  新值（回车跳过）: ").strip()
    if tts_ak:
        cfg["tts_access_key"] = tts_ak

    print("TTS Secret Key：")
    tts_sk = input(f"  当前值: {'***' if cfg.get('tts_secret_key') else '未配置'}\n  新值（回车跳过）: ").strip()
    if tts_sk:
        cfg["tts_secret_key"] = tts_sk

    print("TTS AppKey：")
    tts_appkey = input(f"  当前值: {cfg.get('tts_appkey') or '未配置'}\n  新值（回车跳过）: ").strip()
    if tts_appkey:
        cfg["tts_appkey"] = tts_appkey

    save_config(cfg)
    print("\n配置完成！")


def encode_file(file_path: str, default_mime: str) -> tuple[str, str]:
    mime_type, _ = mimetypes.guess_type(file_path)
    mime_type = mime_type or default_mime
    with open(file_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return encoded, mime_type


def upload_file_public(path: str, prefix: str) -> Optional[str]:
    try:
        from bytedance import easycycle
        tos_url_expires = 60 * 60 * 24 * 1000
        tos_bucket = "bigspeech-platform"
        bname = os.path.basename(path)
        with open(path, "rb") as af:
            f_data = af.read()
            f_url = easycycle.upload_data_and_get_public_url(
                easycycle.Host.CN,
                'wangtuo.todd',
                f_data,
                tos_bucket,
                f"{prefix}_{bname}",
                tos_url_expires,
            )
            return f_url
    except Exception as e:
        logger.warning("文件上传失败（将尝试 base64 内联）: %s", e)
        return None


def build_content(
    prompt: str,
    ref_images: Optional[list[str]] = None,
    ref_audios: Optional[list[str]] = None,
) -> list[dict]:
    content = []

    if ref_images:
        for img_path in ref_images:
            if img_path.startswith("http"):
                url = img_path
            elif os.path.exists(img_path):
                encoded, mime_type = encode_file(img_path, "image/png")
                url = f"data:{mime_type};base64,{encoded}"
            else:
                logger.warning("参考图不存在，跳过: %s", img_path)
                continue
            content.append({
                "type": "image_url",
                "image_url": {"url": url},
                "role": "reference_image",
            })

    if ref_audios:
        for audio_path in ref_audios:
            if audio_path.startswith("http"):
                url = audio_path
            elif os.path.exists(audio_path):
                url = upload_file_public(audio_path, f"avatar_film/{uuid4().hex}")
                if not url:
                    encoded, mime_type = encode_file(audio_path, "audio/wav")
                    url = f"data:{mime_type};base64,{encoded}"
            else:
                logger.warning("参考音频不存在，跳过: %s", audio_path)
                continue
            content.append({
                "type": "audio_url",
                "audio_url": {"url": url},
                "role": "reference_audio",
            })

    content.append({"type": "text", "text": prompt})
    return content


def is_rate_limit_error(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    markers = ("429", "too many requests", "ratelimit", "rate limit")
    return any(m in text for m in markers)


def generate_single_video(
    client,
    model: str,
    prompt: str,
    ref_images: Optional[list[str]] = None,
    ref_audios: Optional[list[str]] = None,
    output_dir: str = "./output",
    ratio: str = "9:16",
    duration: int = -1,
    resolution: str = "720p",
    on_task_created=None,
) -> dict:
    content = build_content(prompt, ref_images=ref_images, ref_audios=ref_audios)

    attempt = 0
    task_id = None
    while True:
        attempt += 1
        try:
            result = client.content_generation.tasks.create(
                model=model,
                content=content,
                ratio=ratio,
                duration=duration,
                watermark=False,
                resolution=resolution,
            )
            task_id = result.id
            logger.info("任务创建成功: task_id=%s (attempt=%d)", task_id, attempt)
            break
        except Exception as exc:
            if not is_rate_limit_error(exc):
                logger.error("任务创建失败: %s", exc)
                return {"status": "failed", "error": str(exc)}
            logger.info("触发频率限制，5秒后重试 (attempt=%d)", attempt)
            time.sleep(5)

    if on_task_created and task_id:
        on_task_created(task_id)

    waited = 0
    poll_interval = 5
    while True:
        status = client.content_generation.tasks.get(task_id=task_id)
        state = getattr(status, "status", "")
        if state == "succeeded":
            video_url = status.content.video_url
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            save_file = output_path / f"{task_id}.mp4"
            try:
                resp = requests.get(video_url, stream=True, timeout=120)
                resp.raise_for_status()
                with save_file.open("wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                logger.info("视频下载成功: %s", save_file)
            except Exception as exc:
                logger.error("视频下载失败: %s", exc)
                return {"status": "failed", "task_id": task_id, "video_url": video_url, "error": f"下载失败: {exc}"}

            permanent_url = upload_file_public(str(save_file), f"avatar_film/{task_id}")
            if permanent_url:
                logger.info("视频已上传永久存储: %s", permanent_url)
                video_url = permanent_url
            else:
                logger.warning("视频上传永久存储失败，保留原始 URL（可能会过期）")

            return {
                "status": "succeeded",
                "task_id": task_id,
                "video_path": str(save_file.resolve()),
                "video_url": video_url,
            }
        elif state == "failed":
            error_msg = getattr(status, "error", "unknown error")
            logger.error("任务失败: task_id=%s error=%s", task_id, error_msg)
            return {"status": "failed", "task_id": task_id, "error": str(error_msg)}
        else:
            logger.info("等待中: task_id=%s status=%s waited=%ds", task_id, state, waited)
            time.sleep(poll_interval)
            waited += poll_interval


def create_client(api_key: str, base_url: str):
    try:
        from volcenginesdkarkruntime import Ark
    except ImportError:
        logger.error("请先安装 volcengine SDK: pip install 'volcengine-python-sdk[ark]'")
        sys.exit(1)
    return Ark(api_key=api_key, base_url=base_url)


def run_batch(
    batch_file: str,
    output_dir: str,
    ratio: str,
    duration: int,
    resolution: str,
    use_parent_frames: bool = False,
) -> None:
    batch_path = Path(batch_file)
    if not batch_path.exists():
        logger.error("批量文件不存在: %s", batch_file)
        sys.exit(1)

    with open(batch_path) as f:
        data = json.load(f)

    items = data.get("items", [])
    if not items:
        logger.error("video_results.json 中没有 items")
        sys.exit(1)

    cfg = load_config()
    api_key = cfg.get("seedance_api_key") or os.getenv("SEEDANCE2_0_API_KEY", "")
    base_url = cfg.get("seedance_base_url") or DEFAULT_CONFIG["seedance_base_url"]
    model = cfg.get("seedance_model") or DEFAULT_CONFIG["seedance_model"]

    if not api_key:
        logger.error("未配置 Seedance API Key。请先运行: python3 %s --setup", __file__)
        sys.exit(1)

    client = create_client(api_key, base_url)

    total = len(items)
    succeeded = 0
    failed = 0
    skipped = 0

    for idx, item in enumerate(items):
        node_id = item.get("node_id", f"item_{idx}")
        prompt = item.get("prompt", "")

        if not prompt:
            logger.warning("[%d/%d] node_id=%s 没有 prompt，跳过", idx + 1, total, node_id)
            skipped += 1
            continue

        if item.get("render_status") == "succeeded":
            logger.info("[%d/%d] node_id=%s 已生成成功，跳过", idx + 1, total, node_id)
            skipped += 1
            continue

        logger.info("[%d/%d] 开始生成: node_id=%s", idx + 1, total, node_id)

        item["render_status"] = "generating"
        _save_batch(batch_path, data)

        ref_images = item.get("ref_images") or []
        ref_audios = item.get("ref_audios") or []

        effective_prompt = prompt
        effective_ref_images = list(ref_images)

        if use_parent_frames:
            parent_frame_paths, parent_id = _resolve_parent_frames(item, items, output_dir)
            if parent_frame_paths:
                effective_ref_images.extend(parent_frame_paths)
                start_idx = len(ref_images) + 1
                refs = "、".join(f"[图片{start_idx + i}]" for i in range(len(parent_frame_paths)))
                effective_prompt = effective_prompt + f"，画面衔接上一幕视频截帧{refs}保持视觉连贯"
                logger.info("[%s] 注入父节点 %s 的 %d 帧作为参考", node_id, parent_id, len(parent_frame_paths))

        item["ref_images"] = effective_ref_images
        item["prompt"] = effective_prompt
        _save_batch(batch_path, data)

        def _on_task_created(tid: str):
            item["task_id"] = tid
            _save_batch(batch_path, data)

        result = generate_single_video(
            client=client,
            model=model,
            prompt=effective_prompt,
            ref_images=effective_ref_images or None,
            ref_audios=ref_audios or None,
            output_dir=output_dir,
            ratio=ratio,
            duration=duration,
            resolution=resolution,
            on_task_created=_on_task_created,
        )

        item["render_status"] = result["status"]
        if result["status"] == "succeeded":
            item["video_path"] = result.get("video_path", "")
            item["video_url"] = result.get("video_url", "")
            item["task_id"] = result.get("task_id", "")
            item.pop("render_error", None)
            succeeded += 1
            logger.info("[%d/%d] node_id=%s 生成成功: %s", idx + 1, total, node_id, result.get("video_path"))
            _update_index_html(output_dir, node_id, item["video_url"])
        else:
            item["render_error"] = result.get("error", "unknown")
            item["task_id"] = result.get("task_id", "")
            failed += 1
            logger.error("[%d/%d] node_id=%s 生成失败: %s", idx + 1, total, node_id, result.get("error"))

        _save_batch(batch_path, data)

    print(f"\n{'='*50}")
    print(f"批量生成完成: 总计={total} 成功={succeeded} 失败={failed} 跳过={skipped}")
    print(f"结果已更新到: {batch_path}")
    print(f"{'='*50}")


def _save_batch(path: Path, data: dict) -> None:
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _update_index_html(session_dir: str, node_id: str, video_url: str) -> None:
    index_path = Path(session_dir) / "index.html"
    if not index_path.exists():
        return
    html = index_path.read_text(encoding="utf-8")
    import re
    pattern = re.compile(
        r'("node_id"\s*:\s*"' + re.escape(node_id) + r'"[^}]*"video_url"\s*:\s*")[^"]*(")',
    )
    new_html, count = pattern.subn(lambda m: m.group(1) + video_url + m.group(2), html)
    if count > 0:
        index_path.write_text(new_html, encoding="utf-8")
        logger.info("[%s] index.html 视频链接已更新", node_id)


def _get_video_duration(video_path: str) -> Optional[float]:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path,
    ]
    try:
        import subprocess
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        if result.returncode == 0:
            return float(result.stdout.strip())
    except Exception:
        pass
    return None


def _extract_parent_frames(video_path: str, parent_id: str, output_dir: str, n: int = 3) -> list[str]:
    duration = _get_video_duration(video_path)
    if duration is None or duration <= 0:
        logger.warning("[%s] 无法获取父节点视频时长，跳过帧参考", parent_id)
        return []

    frame_dir = Path(output_dir) / "parent_frames"
    frame_dir.mkdir(parents=True, exist_ok=True)

    video_stem = Path(video_path).stem
    timestamps = [duration * (i + 1) / (n + 1) for i in range(n)] if n > 1 else [duration - 0.1]

    frame_paths: list[str] = []
    for i, ts in enumerate(timestamps):
        frame_path = frame_dir / f"{video_stem}_{parent_id}_f{i}.jpg"
        if not frame_path.exists():
            import subprocess
            cmd = [
                "ffmpeg", "-y", "-ss", f"{ts:.3f}",
                "-i", video_path, "-frames:v", "1", str(frame_path),
            ]
            try:
                result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=False)
                if result.returncode != 0:
                    logger.warning("[%s] 抽帧 %d 失败: %s", parent_id, i, result.stderr.strip())
                    continue
            except FileNotFoundError:
                logger.warning("未找到 ffmpeg，无法抽取父节点帧")
                return []
            except Exception as exc:
                logger.warning("[%s] 抽帧 %d 异常: %s", parent_id, i, exc)
                continue
        if frame_path.exists() and frame_path.stat().st_size > 0:
            frame_paths.append(str(frame_path))
    return frame_paths


def _resolve_parent_frames(item: dict, items: list[dict], output_dir: str) -> tuple[list[str], str]:
    parent_id = item.get("parent_id", "")
    if not parent_id:
        return [], ""

    parent_item = next((it for it in items if it.get("node_id") == parent_id), None)
    if parent_item is None:
        logger.warning("[%s] 未找到父节点 %s", item.get("node_id"), parent_id)
        return [], ""

    parent_video = parent_item.get("video_path", "")
    parent_status = parent_item.get("render_status", "")
    if parent_status != "succeeded" or not parent_video or not Path(parent_video).exists():
        logger.warning("[%s] 父节点 %s 无可用视频，跳过帧参考", item.get("node_id"), parent_id)
        return [], ""

    frame_paths = _extract_parent_frames(parent_video, parent_id, output_dir)
    if not frame_paths:
        return [], ""

    return frame_paths, parent_id


def main():
    parser = argparse.ArgumentParser(description="Seedance 2.0 视频生成工具")
    parser.add_argument("--setup", action="store_true", help="交互式配置 API 密钥")

    group = parser.add_mutually_exclusive_group()
    group.add_argument("--prompt", type=str, help="单条模式：视频生成 prompt")
    group.add_argument("--batch", type=str, help="批量模式：video_results.json 文件路径")

    parser.add_argument("--ref-images", nargs="*", default=[], help="单条模式：参考图片路径列表")
    parser.add_argument("--ref-audios", nargs="*", default=[], help="单条模式：参考音频路径列表")
    parser.add_argument("--output-dir", type=str, default="./output", help="输出目录")
    parser.add_argument("--ratio", type=str, default="9:16", help="画面比例 (默认 9:16)")
    parser.add_argument("--duration", type=int, default=-1, help="视频时长秒数 (默认 -1，由 API 自动选择)")
    parser.add_argument("--resolution", type=str, default="720p", help="分辨率 (默认 720p)")
    parser.add_argument("--use-parent-frames", action="store_true", help="批量模式：子节点自动参考父节点视频抽帧")
    args = parser.parse_args()

    if args.setup:
        setup_interactive()
        return

    if args.batch:
        run_batch(
            batch_file=args.batch,
            output_dir=args.output_dir,
            ratio=args.ratio,
            duration=args.duration,
            resolution=args.resolution,
            use_parent_frames=args.use_parent_frames,
        )
        return

    if not args.prompt:
        parser.error("请指定 --prompt（单条模式）或 --batch（批量模式），或使用 --setup 进行配置")

    cfg = load_config()
    api_key = cfg.get("seedance_api_key") or os.getenv("SEEDANCE2_0_API_KEY", "")
    base_url = cfg.get("seedance_base_url") or DEFAULT_CONFIG["seedance_base_url"]
    model = cfg.get("seedance_model") or DEFAULT_CONFIG["seedance_model"]

    if not api_key:
        logger.error("未配置 Seedance API Key。请先运行: python3 %s --setup", __file__)
        sys.exit(1)

    client = create_client(api_key, base_url)
    result = generate_single_video(
        client=client,
        model=model,
        prompt=args.prompt,
        ref_images=args.ref_images or None,
        ref_audios=args.ref_audios or None,
        output_dir=args.output_dir,
        ratio=args.ratio,
        duration=args.duration,
        resolution=args.resolution,
    )

    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("status") == "succeeded" else 1)


if __name__ == "__main__":
    main()
