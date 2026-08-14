#!/usr/bin/env python3
"""进度同步上传脚本。

监听 video_results.json 中各节点的 render_status 变化：
  - 检测到状态变化时，通过 bytedtos 上传 dashboard 到 TOS（固定链接，覆盖更新）
  - 如果 index.html 有更新，通过 easycycle 上传到公网可访问的 URL
  - 所有节点到达终态后退出

用法：
  python3 progress_upload.py \
    --session-dir ./output/荒岛求生_20260521_120000 \
    --poll 5
"""

import argparse
import io
import json
import logging
import sys
import time
from pathlib import Path
from typing import Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_TEMPLATE = SKILL_DIR / "templates" / "dashboard.html"
CONFIG_FILE = SKILL_DIR / "config.json"
DATA_PLACEHOLDER = "__DATA_PLACEHOLDER__"

TOS_BUCKET = "ai-interact-assets"
TOS_ENDPOINT = "tos-cn-north.byted.org"


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE) as f:
        return json.load(f)


def upload_dashboard_to_tos(data: bytes, obj_key: str, tos_ak: str) -> Optional[str]:
    try:
        import bytedtos
        client = bytedtos.Client(
            TOS_BUCKET,
            tos_ak,
            endpoint=TOS_ENDPOINT,
            disable_bns=True,
            timeout=60,
            connect_timeout=60,
            connection_pool_size=10,
        )
        client.put_object(obj_key, io.BytesIO(data))
        return f"http://tosv.byted.org/obj/{TOS_BUCKET}/{obj_key}"
    except ImportError:
        logger.warning("bytedtos 未安装，无法上传 dashboard")
        return None
    except Exception as e:
        logger.warning("dashboard 上传失败: %s", e)
        return None


def upload_h5_to_public(file_path: str, object_key: str, tos_ak: str) -> Optional[str]:
    try:
        with open(file_path, "rb") as f:
            data = f.read()
        import bytedtos
        client = bytedtos.Client(
            TOS_BUCKET,
            tos_ak,
            endpoint=TOS_ENDPOINT,
            disable_bns=True,
            timeout=60,
            connect_timeout=60,
            connection_pool_size=10,
        )
        obj_key = f"huaxin/avatar_film/{object_key}"
        client.put_object(obj_key, io.BytesIO(data))
        return f"http://tosv.byted.org/obj/{TOS_BUCKET}/{obj_key}"
    except ImportError:
        logger.warning("bytedtos 未安装，无法上传 H5 页面")
        return None
    except Exception as e:
        logger.warning("H5 上传失败: %s", e)
        return None


def all_terminal(items: list[dict]) -> bool:
    for item in items:
        status = item.get("render_status", "pending")
        if status not in ("succeeded", "failed"):
            return False
    return True


def get_status_snapshot(items: list[dict]) -> list[str]:
    return [item.get("render_status", "pending") for item in items]


def build_dashboard(template: str, vr_data: dict) -> bytes:
    json_str = json.dumps(vr_data, ensure_ascii=False)
    html = template.replace(DATA_PLACEHOLDER, json_str)
    return html.encode("utf-8")


def run(session_dir: str, poll_interval: int) -> None:
    session_path = Path(session_dir).resolve()
    if not session_path.exists():
        logger.error("session 目录不存在: %s", session_path)
        sys.exit(1)

    config = load_config()
    tos_ak = config.get("tos_ak", "")
    if not tos_ak:
        logger.error("config.json 中 tos_ak 未配置，无法上传 dashboard")
        sys.exit(1)

    session_id = session_path.name
    dashboard_obj_key = f"huaxin/avatar_film/{session_id}/dashboard.html"
    tos_key_h5 = f"avatar_film_{session_id}_index.html"

    video_results_file = session_path / "video_results.json"
    index_file = session_path / "index.html"

    if not DASHBOARD_TEMPLATE.exists():
        logger.error("dashboard 模板不存在: %s", DASHBOARD_TEMPLATE)
        sys.exit(1)

    template_content = DASHBOARD_TEMPLATE.read_text(encoding="utf-8")
    dashboard_url = f"http://tosv.byted.org/obj/{TOS_BUCKET}/{dashboard_obj_key}"

    h5_url = None
    index_mtime = 0.0
    prev_statuses: list[str] = []

    def sync_dashboard() -> None:
        nonlocal h5_url, index_mtime

        if not video_results_file.exists():
            return

        if index_file.exists():
            current_mtime = index_file.stat().st_mtime
            if current_mtime > index_mtime:
                h5_raw = upload_h5_to_public(str(index_file), tos_key_h5, tos_ak)
                if h5_raw:
                    h5_url = h5_raw
                    logger.info("H5 URL (公网固定链接): %s", h5_url)
                    _update_h5_url_in_results(video_results_file, h5_url)
                index_mtime = current_mtime

        with open(video_results_file) as f:
            vr_data = json.load(f)

        if h5_url:
            if "metadata" not in vr_data:
                vr_data["metadata"] = {}
            vr_data["metadata"]["h5_url"] = h5_url

        dashboard_bytes = build_dashboard(template_content, vr_data)
        result = upload_dashboard_to_tos(dashboard_bytes, dashboard_obj_key, tos_ak)
        if result:
            logger.info("Dashboard 已更新: %s", dashboard_url)
        else:
            local_dashboard = session_path / "dashboard.html"
            local_dashboard.write_bytes(dashboard_bytes)
            logger.info("Dashboard 写入本地: %s", local_dashboard)

    logger.info("首次同步...")
    sync_dashboard()

    print(f"\n{'='*60}")
    print(f"🔗 进度预览 (固定链接): {dashboard_url}")
    if h5_url:
        print(f"🎬 H5 页面 (公网): {h5_url}")
    print(f"{'='*60}\n")

    if video_results_file.exists():
        with open(video_results_file) as f:
            data = json.load(f)
        prev_statuses = get_status_snapshot(data.get("items", []))

    logger.info("开始监听状态变化（检测间隔 %ds）...", poll_interval)
    while True:
        time.sleep(poll_interval)

        if not video_results_file.exists():
            continue

        try:
            with open(video_results_file) as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            continue

        items = data.get("items", [])
        current_statuses = get_status_snapshot(items)

        if current_statuses != prev_statuses:
            succeeded = sum(1 for s in current_statuses if s == "succeeded")
            total = len(current_statuses)
            logger.info("检测到状态变化，同步中... (%d/%d 已完成)", succeeded, total)
            sync_dashboard()
            prev_statuses = current_statuses
        elif index_file.exists() and index_file.stat().st_mtime > index_mtime:
            logger.info("检测到 index.html 更新，同步中...")
            sync_dashboard()

        if all_terminal(items):
            logger.info("所有节点已到达终态，执行最终同步...")
            sync_dashboard()
            print(f"\n{'='*60}")
            print("✅ 全部完成！最终链接：")
            print(f"🔗 Dashboard: {dashboard_url}")
            if h5_url:
                print(f"🎬 H5 页面:  {h5_url}")
            print(f"{'='*60}\n")
            break

    logger.info("进度同步结束。")


def _update_h5_url_in_results(video_results_file: Path, h5_url: str) -> None:
    if not video_results_file.exists():
        return
    try:
        with open(video_results_file) as f:
            data = json.load(f)
        if "metadata" not in data:
            data["metadata"] = {}
        data["metadata"]["h5_url"] = h5_url
        with open(video_results_file, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(description="Avatar Film 进度同步上传")
    parser.add_argument("--session-dir", required=True, help="session 输出目录路径")
    parser.add_argument("--poll", type=int, default=5, help="状态检测间隔秒数 (默认 5)")
    args = parser.parse_args()

    run(session_dir=args.session_dir, poll_interval=args.poll)


if __name__ == "__main__":
    main()
