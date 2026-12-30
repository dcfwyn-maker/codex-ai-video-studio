---
name: auto-editing
description: 用于 Codex AI Video Studio 的自动剪辑；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 自动剪辑

## 输入与输出
- 输入：project、storyboard-design、video-generation、audio-production；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/auto-editing-input.schema.json 和 schemas/auto-editing.schema.json。
- 输出：stages/auto-editing.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 按镜头时间线归一化分辨率、帧率和时长，拼接，混入授权音轨，生成软字幕和 SRT。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after auto-editing`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/auto-editing.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
时长匹配，有音轨和字幕文件，无错序。

## 异常处理
素材过短使用最后一帧补齐并在人工审核中确认。

## 测试案例
六镜头按序合成30秒 MP4。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
