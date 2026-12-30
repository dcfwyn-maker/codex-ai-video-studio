---
name: asset-consistency
description: 用于 Codex AI Video Studio 的资产一致性；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 资产一致性

## 输入与输出
- 输入：project、visual-style；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/asset-consistency-input.schema.json 和 schemas/asset-consistency.schema.json。
- 输出：stages/asset-consistency.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 读取原始产品图，锁定结构、比例、颜色、包装文字、LOGO、SKU，保存哈希。仅允许背景、灯光和运镜变化。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after asset-consistency`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/asset-consistency.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
输入哈希一致；对产品外观逐项人工核查。

## 异常处理
无多角度素材时不要补造不可见结构；设计平面镜头或请求补图。

## 测试案例
单张正面图锁定 SKU，不生成未提供的背面标签。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
