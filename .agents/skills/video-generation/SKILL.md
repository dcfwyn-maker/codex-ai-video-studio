---
name: video-generation
description: 用于 Codex AI Video Studio 的视频生成；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 视频生成

## 输入与输出
- 输入：project、keyframe-generation、motion-prompt；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/video-generation-input.schema.json 和 schemas/video-generation.schema.json。
- 输出：stages/video-generation.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 按首尾帧、运镜、时长、分辨率、版本调用 Provider；检查解码；记录任务状态、预算、哈希。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after video-generation`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/video-generation.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
素材存在且可解码，目标时长后期可对齐；Mock 不伪装真实生成。

## 异常处理
超时或费用未知时禁止自动再扣费；对账后再继续。

## 测试案例
模拟断网或超时，保留未完成状态并恢复。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
