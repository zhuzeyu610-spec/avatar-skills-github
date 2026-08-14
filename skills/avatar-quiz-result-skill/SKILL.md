---
name: avatar-quiz-result
description: Use when creating AI avatar quiz-result H5 works, personality tests, choice-based outcomes, Seedance rendering, or dashboard delivery.
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar Quiz Result - AI分身测评结果创作

## 概述

你将根据用户主题创作一个测评结果互动作品。必须由大模型理解用户意图、设计测评题、结果类型、视频节点和 prompt，不得使用固定测评模板或内置 builder 直接生成。

流程：Planner → Compiler → Judger → `video_results.json` → H5 → 可选渲染和 dashboard。

## 核心原则

- 结果类型必须贴合主题和目标用户。
- 用户未提供题目时，由你原创 3-5 道测评题。
- 用户未提供结果时，由你原创至少 3 个结果。
- 结果只在前端展示，不代表真实画像，不存储用户选择。
- 示例 brief 只作格式参考，不能当内容模板。

## 第零步：检查配置

真实渲染前检查 `${SKILL_DIR}/config.json` 中的 `seedance_api_key` 和 `tos_ak`。缺失时只提示字段名。

## 第一步：确认创作参数

提取：

- 主题：必填。
- 测评结果类型：至少 3 个；用户未给出则原创。
- 测评题：可选，未给出则原创。
- 人设、风格、目标用户、参考图、语音模式。
- 全自动模式：用户明确要求才启用。

仅当主题缺失时询问用户。

## 第二步：Planner 设计节点

生成：

- `intro`：引导用户进入测评。
- 每个结果一个视频节点，展示该结果的情绪、特征和记忆点。

每个节点包含 `abstract`、`aside`、`dialogue`。`aside` 为 15-25 个中文字，`dialogue` 为 10-20 个中文字。

结果节点的 `parent_id` 都是 `intro`。本模式视频节点不得包含 `vote`。

## 第三步：Compiler 生成视频 Prompt

每个 prompt 用固定前缀：

```text
漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，
```

如有主角参考图，追加：

```text
主角形象参考[图片1]，保持身体比例不变，
```

prompt 必须体现测评氛围、选择反馈、结果归属感和结果差异。不同结果的画面、节奏、道具和情绪必须不同。

禁止描述主角外貌细节；禁止字幕、文字、弹窗、按钮 UI、logo。

## 第四步：Judger 自检

检查并修正：

- 结果数量是否至少 3 个。
- 题目选项是否都能映射到真实结果。
- 每个结果是否有差异化情绪和视觉记忆点。
- 视频节点是否没有 `vote`。
- prompt 是否包含禁用内容。

## 第五步：展示并确认

非全自动模式下展示题目、结果类型、节点摘要和 prompt 摘要，等待用户确认。

## 第六步：构建 video_results.json

写入 `output/<作品标题>_<日期时间>/video_results.json`。`metadata.mode` 固定为 `quiz-result`。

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

结果节点额外包含：

```json
"candidate": {
  "title": "",
  "description": "",
  "fake_percent": 0
}
```

可在 `metadata` 中加入 `quiz_questions`，供 H5 使用。

## 第七步：生成 H5

生成单文件 `index.html`：

- 先展示测评开场。
- 展示 3-5 道题，每题 2-4 个选项。
- 根据选项映射展示结果。
- 不存储选择，不请求后端。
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

