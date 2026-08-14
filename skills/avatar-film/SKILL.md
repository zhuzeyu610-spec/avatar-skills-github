---
name: avatar-film
description: >
  AI分身影片创作技能。根据主题和人设，通过Planner→Compiler→Judger多角色协作创作视频作品。
  当前支持 interactive-story（互动分支剧情）模式。
  当用户需要创作AI视频、互动剧情、分身影片、短视频时触发。
  需要外部API：Seedance视频生成、TTS语音合成（可选）。
allowed-tools: Bash(python3 *) Bash(pip install *) Bash(ffmpeg *) Bash(ffprobe *)
---

# Avatar Film - AI分身影片创作

## 概述

你将作为一个影片创作团队，根据用户给定的主题，端到端完成从文案创作到视频渲染的全流程：
1. **创作阶段**：依次扮演 Planner（剧情骨架）→ Compiler（视频 Prompt）→ Judger（自我评审）三个角色
2. **构建阶段**：将方案整理为 `video_results.json`，生成可交互的 H5 页面
3. **渲染阶段**：调用 Seedance API 批量生成视频，子节点自动参考父节点画面帧保持视觉连续性
4. **交付阶段**：通过实时更新的 Dashboard 页面展示渲染进度和最终产物

支持全自动模式（跳过中间确认，直接跑到出预览链接）和断点续渲（已成功节点自动跳过）。

## 环境依赖
依赖版本需与指令中一致：
```bash
pip install volcengine-python-sdk[ark]==5.0.20 bytedance.easycycle==1.1.72 bytedtos==1.1.20 --index-url https://bytedpypi.byted.org/simple
```

## 工作流程

### 第零步：检查配置

在做任何事之前，先读取 `${SKILL_DIR}/config.json`，检查以下字段是否已配置（非空）：

必填项：
- `seedance_api_key`：视频生成 API Key
- `tos_ak`：TOS 上传 Access Key（用于 dashboard 预览链接上传）
- 如果均已配置：跳过，直接进入第一步。
- 如果有缺失：立即提醒用户需要配置对应字段，引导用户提供后写入 `config.json`，然后才继续。

TTS 配置（`tts_access_key` / `tts_secret_key` / `tts_appkey`）仅在用户指定了具体音色代码时才需要。如果用户指定了音色但 TTS 配置为空，同样需要在此步骤引导配置。

配置一次后永久生效，后续使用不再询问。

### 第一步：确认创作参数

从用户消息中提取以下信息：
- **主题**（必须）：创作主题
- **全自动模式**：当用户明确表达"全自动"、"自动跑完"、"不用确认"等意图时，启用全自动模式

如果用户已经在消息中提供了主题和创作模式，直接进入下一步，不要提问。
仅当用户没有明确说明主题时，才询问缺失的必要信息。

以下参数使用默认值，仅在用户主动提及时才采用用户给的值：
- **创作模式**（当前仅支持 interactive-story，后续可扩展）
- **人设**（默认：无特定人设）：主角的性格、说话风格等
- **参考图**（默认：无）：支持多张，用户应说明每张图的用途（如"角色形象"、"场景参考"、"道具参考"等）。提取为有序列表，后续 prompt 中按顺序用 `[图片N]` 引用
- **语音模式**（默认 free）：
  - `free`：不限制人物音色，视频中角色自然发声
  - `指定音色`：可为不同角色分别指定音色代码（如 `角色A: ICL_c797a8f5b575, 角色B: ICL_xxx`）
  - `silent`：角色不说话，纯环境音

**全自动模式说明**：
启用后跳过所有中间确认环节（第六步、第八步），Planner→Compiler→Judger 完成后直接构建 video_results.json、生成 H5、启动渲染并返回预览链接。适用于批量生产场景。

### 第二步：加载创作规范

根据创作模式，读取对应的 profile 文档获取详细创作规范：
- interactive-story → 读取 [profiles/interactive-story.md](profiles/interactive-story.md)
- t2v → 读取 [profiles/t2v.md](profiles/t2v.md)
- games-video → 读取 [profiles/games-video.md](profiles/games-video.md)

### 第三步：Planner - 创作剧情骨架

按照 profile 中的 Planner 规范，生成剧情骨架/文案。注意：
- 严格遵守 profile 中定义的输出格式
- 角色行为和台词要贴合人设
- 节点用树路径命名：root、root-1、root-2、root-1-1 等
- **如果有参考图，必须先观察参考图的实际视觉内容**（性别、体型、穿搭风格、场景特征等），确保剧本内容与参考图匹配，不出现矛盾（如男性角色穿裙子）

### 第四步：Compiler - 生成视频Prompt

按照 profile 中的 Compiler 规范，为每个节点生成详细的视频生成 prompt。注意：
- 主角外貌由参考图决定，prompt中只用"主角"指代
- prompt要足够详细：背景、动作、表情、道具、分镜
- 禁止生成任何文字/字幕相关的提示

### 第五步：Judger - 自我评审

对照 profile 中的 Judger 评审维度进行自检：
- 如果发现问题，直接修改对应节点，不需要告知用户
- 反复自检直到所有维度通过
- 重点检查：主角外貌描写合规、人设角色隔离、无文字生成

### 第六步：展示方案并等待用户确认

> ⚡ 全自动模式下跳过本步，直接进入第七步。

将完整方案展示给用户，包括：
- 每个节点的剧情/文案
- 每个节点的视频prompt
- 等待用户说"开始渲染"或提出修改意见

如果用户提出修改意见，修改后重新展示，直到用户确认。

### 第七步：构建 video_results.json

用户确认后，创建本次会话的输出目录并将方案整理为 `video_results.json`。并生成一个精准表达和强吸引力的的作品标题，字数6～10字。

**输出目录规则**：每次创作使用独立子目录，命名格式为 `output/<作品标题>_<日期时间>/`。
例如：`output/荒岛求生怎么活下去_20250701_1430/`

将 `video_results.json` 保存到该会话目录中。

**数据格式**：按当前 profile 中定义的 `video_results.json 数据格式` 章节构建，确保包含该 profile 要求的所有字段。

**每个节点的 prompt 构建规则**：
1. 固定前缀：`漫画风格无真人，画面无文本无字幕，禁止品牌logo生成，`
2. 参考图引用：根据该节点 `ref_images` 中每张图的用途，生成对应的引用描述。`[图片N]` 中 N = 该图在 `ref_images` 数组中的位置 + 1。例如：
   - 单角色：`主角形象参考[图片1]，保持身体比例不变，`
   - 双角色：`角色A形象参考[图片1]，角色B形象参考[图片2]，保持身体比例不变，`
   - 角色+道具：`主角形象参考[图片1]，保持身体比例不变，主角手持[图片2]中展示的道具，`
   - 角色+场景：`主角形象参考[图片1]，保持身体比例不变，场景参考[图片2]的环境风格，`
3. 语音处理：
   - `silent` 模式：追加 `声音只有环境音和背景音乐，所有角色全程无台词，`
   - `free` 模式：不添加额外限制
   - 指定音色：为每个角色分别调用 TTS 生成参考音频，按顺序放入 `ref_audios`，prompt 中按索引引用。例如：
     - 单角色：`主角语气和音色请参考[音频1]，除给定台词外无其他台词，`
     - 多角色：`角色A音色参考[音频1]，角色B音色参考[音频2]，除给定台词外无其他台词，`
4. 最后拼接节点自身的prompt

**注意**：`--use-parent-frames` 运行时会在 `ref_images` 末尾追加父节点帧，并自动在 prompt 末尾插入对应的 `[图片N]` 引用。Agent 构建 prompt 时无需预留父帧位置，只管当前节点自身的参考图。

**生成TTS参考音频**（仅指定音色模式且节点有台词时，每个角色分别调用）：
```bash
python3 ${SKILL_DIR}/scripts/tts_generate.py \
  --speaker "ICL_xxx" \
  --text "该角色的台词内容" \
  --output ./output/<session_dir>/tts_<node_id>_<角色标识>.wav
```
`--text` 的长度必须控制在 **10～20字**。生成后用 `ffprobe` 检查音频时长，必须 **≥ 2 秒**（Seedance API 硬性要求）。若不足 2 秒，需加长台词文本后重新生成, 并调整相应prompt中的对应台词。

### 第八步：向用户确认 video_results.json

> ⚡ 全自动模式下跳过本步，直接进入第九步。

将生成的 `video_results.json` 展示给用户做最终确认：
- 展示每个节点的 node_id 和 prompt 摘要
- 确认 ref_images / ref_audios 路径是否正确
- 确认节点数量和顺序

**必须等用户明确确认后才能进入渲染环节。**

### 第九步：生成H5互动页面

用户确认 `video_results.json` 后，**先生成 H5 页面再开始渲染**：
1. 读取当前 profile 的 .md 文件中的「H5 互动页面生成规范」章节，了解核心功能要求和 UI 设计原则
2. 读取 `${SKILL_DIR}/h5-examples/<profile>.html` 作为结构参考（如 `h5-examples/interactive-story.html`）
3. 从 `video_results.json` 中提取节点数据（video_url、aside、dialogue、vote 等）
4. 参考示例的代码结构和交互逻辑，但根据当前作品的情感基调重新设计视觉风格
5. 生成单文件 HTML，保存到 `output/<session_dir>/index.html`

此时视频尚未生成，`video_url` 为空的节点页面中应显示"生成中"占位动画。
渲染脚本每个视频成功后会直接修改 `index.html` 中对应节点的视频 src，无需页面内轮询。

**重要**：H5 是最终交付给用户的作品，禁止显示任何生产/调试状态信息（如"刷新可同步最新生成"、node_id、渲染状态等内部信息）。

### 第十步：启动渲染 + 进度同步（非阻塞）

H5 页面生成后，启动两个后台进程：

**进程 1：批量视频渲染**
```bash
python3 ${SKILL_DIR}/scripts/seedance_generate.py \
  --batch ./output/<session_dir>/video_results.json \
  --output-dir ./output/<session_dir> \
  --ratio "9:16" \
  --resolution "720p" \
  --use-parent-frames
```

渲染脚本的行为：
- 串行处理 `video_results.json` 中的每个 item
- 已 `succeeded` 的自动跳过
- 每提交一个任务，立刻将 `task_id` 写入 JSON（status=generating）
- 视频完成后下载 → `upload_file_public` 获取永久 URL → 更新 JSON（status=succeeded）
- 每个视频成功后，自动更新 `index.html` 中 `data-node-id` 匹配的视频 src

**进程 2：进度上传**
```bash
python3 ${SKILL_DIR}/scripts/progress_upload.py \
  --session-dir ./output/<session_dir> \
  --poll 5
```

此脚本的逻辑：
1. 每 5 秒检测 `video_results.json` 中各节点的 `render_status`
2. 与上一轮状态对比，有变化时才触发上传
3. 读取 `templates/dashboard.html` 模板，将 `video_results.json` 数据**内联注入**
4. 将合成后的自包含 HTML 上传到 TOS
5. 检测 `index.html` 文件变化，若有更新也上传到 TOS
6. 所有节点到达终态后停止

TOS key 格式：
- Dashboard: `huaxin/avatar_film/{session_id}/dashboard.html`
- H5 页面: `avatar_film_{session_id}_index.html`

启动后将 **dashboard URL** 返回给用户：
```
🔗 Dashboard 进度页：<dashboard URL>
渲染进行中，共 N 个视频节点。Dashboard 页面会实时更新进度，刷新即可查看最新状态。
```

**进度状态说明**：
- 无 render_status 字段：待处理
- `generating`：正在生成中
- `succeeded`：生成成功（含 video_path, video_url）
- `failed`：生成失败（含 render_error）

`--use-parent-frames` 说明：
- 对于有 `parent_id` 的节点，脚本会自动从已渲染的父节点视频中抽取 3 帧
- 将帧图片追加到该节点的 `ref_images` 末尾
- 在 prompt 末尾追加 `，画面衔接上一幕视频截帧[图片N]、[图片M]、[图片O]保持视觉连贯`
- 这样子节点视频能视觉承接父节点画面
- 要求 items 列表中父节点排在子节点前面（按树的层级排序）

### 第十一步：汇总产出

渲染完成后：
- 读取 `video_results.json` 展示所有节点的渲染状态
- 如果有失败节点，询问用户是否重试（重新执行 --batch 即可，已成功的会自动跳过）
- 将最终的 H5 页面链接展示给用户（TOS 上的 `index.html` URL）

## 注意事项

- 视频渲染是异步长任务，每个节点可能需要1-5分钟
- 渲染脚本串行执行，失败不影响后续节点
- 已成功的节点再次运行 --batch 会自动跳过
- 父子节点按 items 列表顺序渲染，确保父节点在前
- 所有中间状态实时写入 video_results.json，支持断点续渲
