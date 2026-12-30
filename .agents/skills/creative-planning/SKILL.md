---
name: creative-planning
description: 用于 Codex AI Video Studio 的创意策划；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 创意策划

## 输入与输出
- 输入：project；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/creative-planning-input.schema.json 和 schemas/creative-planning.schema.json。
- 输出：stages/creative-planning.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 理解产品、品牌、受众与使用场景；提出创意策略。只可使用用户明示的卖点，不根据包装猜测功能。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after creative-planning`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/creative-planning.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
策划方向符合 brief，未把推测变成事实。

## 异常处理
无卖点时仅使用外观描述，询问客户核实。

## 测试案例
用户给出保温杯但无保温时长，不能写24小时保温。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
