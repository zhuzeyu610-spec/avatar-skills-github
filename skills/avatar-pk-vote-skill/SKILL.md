---
name: avatar-pk-vote
description: Use when creating AI avatar A/B PK voting H5 works, two-option camp battles, pseudo winner results, Seedance rendering, or dashboard delivery.
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar PK Vote - AI分身双选 PK 创作

## 概述

你将根据用户主题创作一个 A/B 双阵营 PK 伪投票作品。必须由大模型理解主题、塑造双方阵营、设计胜负悬念和视频 prompt，不得使用固定 PK 模板或内置 builder 直接生成。

流程：Planner → Compiler → Judger → `video_results.json` → H5 → 可选渲染和 dashboard。

## 核心原则

- 必须且只能有 2 个 PK 选项。
- 双方阵营要有明确差异和对抗张力。
- 不做真实投票，不存储用户选择，不接后端。
- 伪结果只在 H5 前端展示。
- 示例 brief 只作格式参考，不能当内容模板。

## 第零步：检查配置

真实渲染前检查 `${SKILL_DIR}/config.json` 中的 `seedance_api_key` 和 `tos_ak`。缺失时只提示字段名。

## 第一步：确认创作参数

提取：

- 主题：必填。
- A/B 选项：用户未给出时，由你根据主题设计两个对立但都合理的阵营。
- 人设、风格、目标用户、参考图、语音模式。
- 全自动模式：用户明确要求才启用。

仅当主题缺失时询问用户。

## 第二步：Planner 设计节点

生成 3 个节点：

- `intro`：制造 A/B 对决悬念。
- A 阵营节点：展示 A 的路线、理由和高光。
- B 阵营节点：展示 B 的路线、理由和高光。

每个节点包含 `abstract`、`aside`、`dialogue`。`aside` 为 15-25 个中文字，`dialogue` 为 10-20 个中文字。

两个选项节点的 `parent_id` 都是 `intro`。本模式视频节点不得包含 `vote`。

## 第三步：Compiler 生成视频 Prompt

每个 prompt 用固定前缀：

```text
漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，
```

如有主角参考图，追加：

```text
主角形象参考[图片1]，保持身体比例不变，
```

prompt 必须体现 A/B 差异：阵营色彩、动作节奏、情绪强度、舞台调度、对抗张力。不得把两边写成同一种画面。

禁止描述主角外貌细节；禁止字幕、文字、弹窗、按钮 UI、logo。

## 第四步：Judger 自检

检查并修正：

- 是否正好 2 个 PK 选项。
- A/B 是否有明确差异和胜负悬念。
- fake_percent 是否总和 100。
- 视频节点是否没有 `vote`。
- prompt 是否包含禁用内容。

## 第五步：展示并确认

非全自动模式下展示 A/B 设定、伪百分比、节点摘要和 prompt 摘要，等待用户确认。

## 第六步：构建 video_results.json

写入 `output/<作品标题>_<日期时间>/video_results.json`。`metadata.mode` 固定为 `pk-vote`。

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

两个 PK 节点额外包含：

```json
"candidate": {
  "title": "",
  "description": "",
  "fake_percent": 0
}
```

## 第七步：生成 H5

生成单文件 `index.html`：

- 先播放开场。
- 展示 A/B 两个阵营和 VS 氛围。
- 用户选择后展示伪胜方结果。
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

