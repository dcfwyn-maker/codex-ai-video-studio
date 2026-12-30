---
name: visual-style
description: 用于 Codex AI Video Studio 的视觉风格；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 视觉风格

## 输入与输出
- 输入：project、creative-planning、storyboard-design；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/visual-style-input.schema.json 和 schemas/visual-style.schema.json。
- 输出：stages/visual-style.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 制定色板、光线、构图、产品材质、画面比例、帧率；输出整片统一规范。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after visual-style`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/visual-style.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
风格统一，光线不能改变产品真实颜色，分辨率符合项目。

## 异常处理
遇到色差时使用原始产品参考并校准。

## 测试案例
9:16 固定1080×1920，所有镜头保持风格规范。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
