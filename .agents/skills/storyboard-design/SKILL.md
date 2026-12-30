---
name: storyboard-design
description: 用于 Codex AI Video Studio 的分镜设计；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 分镜设计

## 输入与输出
- 输入：project、script-writing；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/storyboard-design-input.schema.json 和 schemas/storyboard-design.schema.json。
- 输出：stages/storyboard-design.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 分配连续的整数秒时长；每镜头列编号、起始、持续、景别意图、运镜、字幕及转场；确保总时长一致。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after storyboard-design`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/storyboard-design.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
ID 唯一且连续，时长总和等于需求；分镜可制作。

## 异常处理
拆分复杂动作，避免不可实现的连续长镜头。

## 测试案例
30秒6镜头，S01至S06 起止无缺口。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
