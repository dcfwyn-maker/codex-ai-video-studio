---
name: audio-production
description: 用于 Codex AI Video Studio 的音频制作；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 音频制作

## 输入与输出
- 输入：project、script-writing、storyboard-design；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/audio-production-input.schema.json 和 schemas/audio-production.schema.json。
- 输出：stages/audio-production.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 安排旁白、音乐、环境音与音效。默认 Mock 静音；真实模式仅使用授权素材或经明确配置的原创服务。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after audio-production`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/audio-production.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
音源合法，时长匹配，关键旁白清晰；静音明确标记。

## 异常处理
不抓取受保护音乐；缺少授权音频时停止或用静音。

## 测试案例
Mock 30秒立体声静音 WAV。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
