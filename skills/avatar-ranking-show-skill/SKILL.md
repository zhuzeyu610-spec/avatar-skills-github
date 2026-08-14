---
name: avatar-ranking-show
description: Use when creating AI avatar ranking reveal H5 works, countdown lists, TOP榜单, Seedance rendering, or dashboard delivery.
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar Ranking Show - AI分身榜单揭晓创作

## 概述

你将根据用户主题创作一个榜单揭晓互动作品。必须由大模型理解主题、设计榜单项、排序逻辑、揭晓节奏和视频 prompt，不得使用固定榜单模板或内置 builder 直接生成。

流程：Planner → Compiler → Judger → `video_results.json` → H5 → 可选渲染和 dashboard。

## 核心原则

- 榜单内容必须来自用户输入或你的主题理解。
- 用户未给出榜单项时，由你原创至少 3 个榜单项。
- 名次、描述、揭晓顺序必须自洽。
- 榜单是预设运营内容，不代表真实统计排名。
- 示例 brief 只作格式参考，不能当内容模板。

## 第零步：检查配置

真实渲染前检查 `${SKILL_DIR}/config.json` 中的 `seedance_api_key` 和 `tos_ak`。缺失时只提示字段名。

## 第一步：确认创作参数

提取：

- 主题：必填。
- 榜单项：至少 3 个；用户未给出则原创。
- 排序方式：倒序揭晓为默认。
- 人设、风格、目标用户、参考图、语音模式。
- 全自动模式：用户明确要求才启用。

仅当主题缺失时询问用户。

## 第二步：Planner 设计节点

生成：

- `intro`：建立榜单悬念和倒计时感。
- 每个榜单项一个视频节点，按倒序揭晓。

每个节点包含 `abstract`、`aside`、`dialogue`。`aside` 为 15-25 个中文字，`dialogue` 为 10-20 个中文字。

榜单节点的 `parent_id` 都是 `intro`。本模式视频节点不得包含 `vote`。

## 第三步：Compiler 生成视频 Prompt

每个 prompt 用固定前缀：

```text
漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，
```

如有主角参考图，追加：

```text
主角形象参考[图片1]，保持身体比例不变，
```

prompt 必须体现名次差异、揭晓仪式感、悬念递进和压轴高光。不同名次的画面强度和节奏应逐步升级。

禁止描述主角外貌细节；禁止字幕、文字、弹窗、按钮 UI、logo。

## 第四步：Judger 自检

检查并修正：

- 榜单项是否至少 3 个。
- 倒序揭晓是否清晰。
- 第一名是否有压轴感。
- 视频节点是否没有 `vote`。
- prompt 是否包含禁用内容。

## 第五步：展示并确认

非全自动模式下展示榜单顺序、节点摘要和 prompt 摘要，等待用户确认。

## 第六步：构建 video_results.json

写入 `output/<作品标题>_<日期时间>/video_results.json`。`metadata.mode` 固定为 `ranking-show`。

每个 item 必须包含：

- `node_id`
- `parent_id`
- `abstract`
- `aside`
- `prompt`
- `dialogue`
- `ref_images`
- `ref_audios`
- `vote`: `{}`
- `render_status`: `"pending"`
- `video_path`: `""`
- `video_url`: `""`
- `render_error`: `""`

榜单节点额外包含：

```json
"candidate": {
  "title": "",
  "description": "",
  "fake_percent": 0
}
```

## 第七步：生成 H5

生成单文件 `index.html`：

- 先展示榜单开场。
- 按倒序逐步揭晓榜单项。
- 最终展示完整榜单。
- 不请求后端。
- 不显示生产调试字段。

## 第八步：真实渲染

```bash
python3 ${SKILL_DIR}/scripts/seedance_generate.py \
  --batch ./output/<session>/video_results.json \
  --output-dir ./output/<session> \
  --ratio "9:16" \
  --resolution "720p"
```

```bash
python3 ${SKILL_DIR}/scripts/progress_upload.py \
  --session-dir ./output/<session> \
  --poll 5
```

