# Codex AI Video Studio V1.0
**面向电商商业广告的 Codex 项目级 Skill + Python 执行引擎**

当前版本可离线执行完整流程，真实输出 MP4、关键帧、独立镜头、字幕、日志及质检报告。它不是在线 AI 视频生成服务，Mock 视频以静态首尾帧和静音测试完整工程。真实制作需要授权素材（import）或用户自己的真实模型 API 网关（gateway）。

## 安装（macOS / Windows / Linux）
将工程解压到一个新目录，在终端进入该目录。安装 Python 3.11+、FFmpeg 和 ffprobe，保证命令在 PATH 上。
- macOS：安装 Python 及 FFmpeg（例如使用 Homebrew：`brew install python ffmpeg`）。
- Windows：安装 Python 3.11+ 和 FFmpeg 官方提供的可执行程序，将 bin 加入 PATH。PowerShell 中用 `py -3` 替代 python3；如果激活脚本被阻止，可直接运行 `.venv\Scripts\python.exe`。
- Linux：通过系统软件包管理器安装 Python、FFmpeg。

macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Windows PowerShell:
```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
本次实际验证环境：Linux、Python 3.12.16、FFmpeg 7.1.6；macOS/Windows 命令为兼容安装指引，未在两种系统实测。

## 立即跑通（零模型费用）
```bash
python -m studio new projects/my_ad --image examples/demo_product.png --brief "制作30秒高端产品广告" --product "演示商品" --brand DEMO --sku DEMO01
python -m studio run projects/my_ad
python -m studio status projects/my_ad
```
默认 30 秒、6 镜头、1080×1920、30 FPS、Mock、预算 0 分。默认不启用人工审核（可加 --review）。示例源图是合成测试品，不代表真实品牌。

## 在 Codex 里一句话使用
将解压后的工程文件夹作为 Codex 工作目录打开。项目 AGENTS.md 和 .agents/skills/ 下的 13 个项目级 Skill 是入口。
上传/放入产品图片后，在 Codex 输入：
> 启动 Video Director Master Agent。根据我的产品图制作30秒高端商业广告，9:16，电影级摄影，保留原始产品外观及包装文字。先使用 Mock 模式验证工作流，采用分阶段审核。不要调用付费API。

Codex 负责自然语言理解、原始图像核对、创意方案及结构化计划编写；Python 负责确定性执行、状态、预算和媒体处理。请让 Codex 生成符合 schemas/plan.schema.json 的 plan.json，然后传入 --plan；否则使用离线模板。
```bash
python -m studio new projects/my_ad --image examples/demo_product.png --brief "30秒高端广告" --product "演示商品" --brand DEMO --claim "产品展示" --plan examples/codex_plan_example.json --review
python -m studio run projects/my_ad
```
注意：上面是与前一个示例二选一，项目目录已存在时必须换一个名称，不会覆盖。

## 人工审核、恢复、局部重做
每次 run 遇到审核阶段退出码 3 时，查看项目阶段文件和素材，明确批准后：
```bash
python -m studio approve projects/my_ad storyboard-design
python -m studio run projects/my_ad
python -m studio approve projects/my_ad keyframe-generation
python -m studio run projects/my_ad
python -m studio approve projects/my_ad quality-control
python -m studio run projects/my_ad
```
真实模式必需关键帧和成片审核，只有用户检查通过才调用 approve。
单镜头重做：
```bash
python -m studio redo projects/my_ad S04
python -m studio run projects/my_ad
```
此命令提升 S04 的 revision，保留其他镜头成功缓存，重做关键帧、该镜头、剪辑、质检和输出；原有下游审批作废且当前 final.mp4 被移除，防止误用。旧素材留在版本化目录。程序异常后直接 run 恢复；失败任务按最多 attempts 次有限重试。若耗尽，检查原因后对具体镜头 redo；音频等非镜头任务耗尽需另建项目或开发者修复。不要手动修改数据库。

## 真实模式
### A. 导入用户有权使用的素材（无需 API）
准备相应目录，其中：
- S01_first.png、S01_last.png ... S06_first.png、S06_last.png；分辨率必须与项目一致；
- S01.mp4 ... S06.mp4；
- mix.wav：用户授权的旁白/音乐/音效混音。生成音乐时使用原创或有权使用的素材，不抓取受保护作品。
```bash
python -m studio new projects/real_ad --image path/to/product.png --brief "30秒商业广告" --mode import --import-dir path/to/authorized_assets --review
python -m studio run projects/real_ad
```
如果重做导入镜头，先由用户提供相应的新首尾帧和视频，再运行 redo。真实视频仍需要逐项人工视觉审核，不能仅依靠哈希。
### B. 用户自己的 HTTPS 模型网关
详见 docs/PROVIDER_GATEWAY.md。V1.0 实现通用同步 HTTP Adapter，而非可灵/Veo/Runway 的官方 SDK。需用户提供已实现兼容协议的服务端、账户、明确模型及费用上限；无有效凭据不会调用。未进行真实计费请求。

## 文件说明
- AGENTS.md：Codex 项目规则
- .agents/skills/：总导演和12个 Skill，包含步骤、I/O 规范位置、提示词入口、验收和测试案例
- schemas/：项目、计划、13个 Skill 输出与输入契约
- templates/：13个独立中文提示词模板
- studio/：CLI、SQLite 调度与任务、Provider 实现、阶段执行
- tests/：自动化验收
- 完整示例项目与全部 119 个原始工程文件：见 [V1.0 完整工程 ZIP](releases/Codex-AI-Video-Studio-V1.0.zip)，解压后查看 examples/demo_project/。在线仓库保留可直接运行的源代码、Skill、契约、模板、示例输入及测试。
- docs/test-report.txt：执行得到的实际单元/集成测试报告
- docs/PROVIDER_GATEWAY.md：真实供应商接口约定
- docs/skill-test-cases.json：13个 Skill 测试案例与验收标准
- docs/验收与局限.md：实测范围及限制

## 项目输出
```text
project/
  project.json  state.sqlite
  input/        # 原始产品图、可选 Codex 计划
  stages/       # 每阶段完整结果及媒体哈希
  keyframes/    # Sxx_rN_first.png / last.png
  clips/        # Sxx_rN.mp4
  audio/mix.wav
  editing/      # 归一化镜头、拼接清单、SRT、rough.mp4
  output/       # final.mp4、delivery.json
```
`python -m studio --help` 查看 CLI。原图/计划哈希变化时请新建项目。迁移项目应在任务停止后完整复制目录，保留相对路径文件及数据库。
