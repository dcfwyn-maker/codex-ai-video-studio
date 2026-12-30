---
name: motion-prompt
description: 用于 Codex AI Video Studio 的运镜提示词；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 运镜提示词

## 输入与输出
- 输入：project、storyboard-design、keyframe-generation；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/motion-prompt-input.schema.json 和 schemas/motion-prompt.schema.json。
- 输出：stages/motion-prompt.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 为镜头描述摄影机运动、主体动作、光线及禁止变形的约束；不虚构未见的产品结构。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after motion-prompt`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/motion-prompt.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
每个镜头恰有一份提示词，静物主体保持稳定。

## 异常处理
动作冲突时改为单一缓慢运镜。

## 测试案例
正面包装特写只推进，不环绕至未知背面。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
