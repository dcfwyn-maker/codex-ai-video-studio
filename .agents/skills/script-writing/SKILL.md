---
name: script-writing
description: 用于 Codex AI Video Studio 的剧本生成；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 剧本生成

## 输入与输出
- 输入：project、creative-planning；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/script-writing-input.schema.json 和 schemas/script-writing.schema.json。
- 输出：stages/script-writing.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 根据创意写开头、卖点、高潮、结尾及旁白；用自然短句并控制总时长。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after script-writing`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/script-writing.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
广告宣称均来自 confirmed_claims；旁白长度与成片时长相符。

## 异常处理
文案过长时先压缩次要描述；事实缺失时留待客户确认。

## 测试案例
30秒脚本不捏造销量或功效。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
