---
name: avatar-interactive-story
description: Use when creating AI avatar branching story videos, interactive剧情选择, multi-ending H5 works, Seedance rendering, or dashboard delivery.
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar Interactive Story - AI分身剧情分支创作

## 概述

你将作为影片创作团队，根据用户给定主题端到端完成 AI 分身互动剧情作品。工作方式必须与 `avatar-film` 一致：由大模型做意图理解和创作，不得使用固定剧情模板、固定节点文案或内置 builder 代替创作。

流程：
1. Planner：理解主题、人设、参考图和互动目标，原创 7 节点剧情树。
2. Compiler：为每个节点生成 Seedance 视频 prompt。
3. Judger：按约束自检并修正。
4. 构建：写 `video_results.json`，生成单文件 H5。
5. 渲染：按需调用 `scripts/seedance_generate.py` 和 `scripts/progress_upload.py`。

## 核心原则

- 必须由大模型根据用户输入创作，不得套用示例剧情。
- `inputs/` 中的文件只作格式示例，不是生产模板。
- 节点数量固定为 7，但节点内容、分支、选择、场景、台词都必须从用户意图生成。
- 如果用户提供参考图，必须先观察实际视觉内容，再写剧情和 prompt。

## 第零步：检查配置

真实渲染前检查 `${SKILL_DIR}/config.json`：

- `seedance_api_key`
- `tos_ak`
- 如用户指定音色，还需检查 `tts_access_key`、`tts_secret_key`、`tts_appkey`

缺失配置时，只提示需要补齐字段名，不要输出任何密钥值。

## 第一步：确认创作参数

从用户输入中提取：

- 主题：必填。
- 人设：默认“主角具备鲜明个性，表达自然，关键时刻会主动做选择”。
- 参考图：可多张，需记录用途，如主角形象、场景、道具。
- 语音模式：`free`、`silent` 或指定音色。
- 全自动模式：用户明确说“全自动/不用确认/自动跑完”才启用。

仅当主题缺失时询问用户。

## 第二步：Planner 创作剧情树

原创 7 个节点，节点 ID 固定：

- `root`
- `root-1`
- `root-2`
- `root-1-1`
- `root-1-2`
- `root-2-1`
- `root-2-2`

规则：

- `root`、`root-1`、`root-2` 是决策节点，必须有 `vote`。
- 4 个叶子节点不得有 `vote`。
- 每个决策节点有 2 个选项，选项必须指向真实子节点。
- 每个节点包含 `abstract`、`aside`、`dialogue`。
- `aside` 为 15-25 个中文字。
- `dialogue` 为 10-20 个中文字。
- 分支必须体现“用户选择改变剧情走向”，不是同一剧情换说法。

## 第三步：Compiler 生成视频 Prompt

每个节点 prompt 用以下固定前缀开头：

```text
漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，
```

如果有主角参考图，追加：

```text
主角形象参考[图片1]，保持身体比例不变，
```

生成 prompt 时必须包含背景、动作、表情、道具、分镜、节奏和台词处理。主角外貌由参考图决定，prompt 中只能用“主角”指代，不得描述主角年龄、性别、五官、发型、肤色、体型。

禁止提示模型生成字幕、文字、弹窗、按钮 UI、logo。

## 第四步：Judger 自检

逐节点检查并直接修正：

- 节点顺序是否父节点在子节点前。
- 决策节点是否有上下文明确的问题。
- 叶子节点是否无 `vote`。
- `aside`、`dialogue` 字数是否合规。
- prompt 是否误写外貌、字幕、文字、UI、logo。
- 分支是否确实不同。

## 第五步：展示并确认

非全自动模式下，向用户展示：

- 每个节点的剧情摘要。
- 决策节点的问题和选项。
- 每个节点的视频 prompt 摘要。

等待用户确认“开始渲染”或提出修改。

## 第六步：构建 video_results.json

创建 `output/<作品标题>_<日期时间>/video_results.json`。格式：

```json
{
  "metadata": {
    "title": "作品标题",
    "mode": "interactive-story",
    "agent": "avatar-interactive-story"
  },
  "items": [
    {
      "node_id": "root",
      "parent_id": "",
      "abstract": "",
      "aside": "",
      "prompt": "",
      "dialogue": "",
      "ref_images": [],
      "ref_audios": [],
      "vote": {
        "question": "",
        "options": [
          {"text": "", "next": "root-1"},
          {"text": "", "next": "root-2"}
        ]
      },
      "render_status": "pending",
      "video_path": "",
      "video_url": "",
      "render_error": ""
    }
  ]
}
```

所有 item 必须包含上述字段。父节点必须排在子节点之前。

## 第七步：生成 H5

先生成 H5，再开始渲染。保存到 `output/<session>/index.html`。

要求：

- 单文件 HTML。
- 竖屏移动端优先。
- 根据作品情绪重新设计视觉风格，不照搬示例。
- `video_url` 为空时显示“视频生成中”占位。
- 视频成功后脚本会按 `data-node-id` 更新视频地址。
- 不显示 `node_id`、`prompt`、`render_status`、调试信息。

## 第八步：真实渲染

用户确认后执行：

```bash
python3 ${SKILL_DIR}/scripts/seedance_generate.py \
  --batch ./output/<session>/video_results.json \
  --output-dir ./output/<session> \
  --ratio "9:16" \
  --resolution "720p" \
  --use-parent-frames
```

进度上传：

```bash
python3 ${SKILL_DIR}/scripts/progress_upload.py \
  --session-dir ./output/<session> \
  --poll 5
```

失败后可重新执行渲染命令，已成功节点会自动跳过。

