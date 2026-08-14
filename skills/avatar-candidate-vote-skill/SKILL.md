---
name: avatar-candidate-vote
description: Use when creating AI avatar multi-candidate voting H5 works, pseudo vote results, Seedance rendering, or dashboard delivery.
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar Candidate Vote - AI分身候选项投票创作

## 概述

你将根据用户主题和候选项，创作一个 AI 分身候选项伪投票互动作品。必须由大模型做意图理解、候选项拆解、视频节点设计和 prompt 编译，不得使用固定候选项模板或内置 builder 直接生成。

流程：Planner → Compiler → Judger → `video_results.json` → H5 → 可选渲染和 dashboard。

## 核心原则

- 用户候选项可以明确给出，也可以由你根据主题原创，但必须符合用户意图。
- 不做真实投票，不存储用户选择，不接后端。
- 伪结果只在 H5 前端展示，百分比可由用户指定；未指定时由你按运营表达合理分配，总和为 100。
- 示例 brief 只作字段格式参考，不能当内容模板。

## 第零步：检查配置

真实渲染前检查 `${SKILL_DIR}/config.json` 中的 `seedance_api_key` 和 `tos_ak`。缺失时只提示字段名，不输出密钥。

## 第一步：确认创作参数

提取：

- 主题：必填。
- 候选项：至少 2 个；用户未给出时，根据主题生成 2-5 个候选项并说明。
- 人设、风格、目标用户、参考图、语音模式。
- 全自动模式：用户明确要求才启用。

仅当主题缺失时询问用户。

## 第二步：Planner 设计节点

生成：

- `intro`：开场视频节点，引导用户“看完候选项再投票”。
- 每个候选项一个视频节点，节点 ID 使用语义化英文或拼音短 ID，如 `candidate-1`。

每个节点包含：

- `title`
- `abstract`
- `aside`：15-25 个中文字
- `dialogue`：10-20 个中文字
- 候选节点额外包含 `candidate.title`、`candidate.description`、`candidate.fake_percent`

所有候选节点的 `parent_id` 都是 `intro`。本模式的视频节点不得包含 `vote`。

## 第三步：Compiler 生成视频 Prompt

每个 prompt 用固定前缀：

```text
漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，
```

如有主角参考图，追加：

```text
主角形象参考[图片1]，保持身体比例不变，
```

prompt 必须围绕候选项差异生成不同画面：背景、动作、表情、道具、分镜、候选记忆点、投票前期待感。不得把所有候选写成同一套镜头。

禁止描述主角年龄、性别、五官、发型、肤色、体型；禁止字幕、文字、弹窗、按钮 UI、logo。

## 第四步：Judger 自检

检查并直接修正：

- 候选项是否符合主题。
- 候选节点是否都不同。
- fake_percent 是否总和 100。
- 视频节点是否没有 `vote`。
- 字数字段是否合规。
- prompt 是否包含禁用内容。

## 第五步：展示并确认

非全自动模式下展示：

- 开场设计。
- 候选项列表、伪百分比、每项剧情摘要。
- prompt 摘要。

等待用户确认。

## 第六步：构建 video_results.json

写入 `output/<作品标题>_<日期时间>/video_results.json`：

```json
{
  "metadata": {
    "title": "作品标题",
    "mode": "candidate-vote",
    "agent": "avatar-candidate-vote"
  },
  "items": [
    {
      "node_id": "intro",
      "parent_id": "",
      "abstract": "",
      "aside": "",
      "prompt": "",
      "dialogue": "",
      "ref_images": [],
      "ref_audios": [],
      "vote": {},
      "render_status": "pending",
      "video_path": "",
      "video_url": "",
      "render_error": ""
    }
  ]
}
```

候选节点在上述字段基础上增加：

```json
"candidate": {
  "title": "",
  "description": "",
  "fake_percent": 0
}
```

## 第七步：生成 H5

生成单文件 `index.html`：

- 先播放 `intro`。
- 展示候选项卡片和候选视频。
- 用户点击投票后展示伪结果。
- 不存储选择，不请求后端。
- 不显示 `node_id`、`prompt`、`render_status`。
- `video_url` 为空时显示“视频生成中”。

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

