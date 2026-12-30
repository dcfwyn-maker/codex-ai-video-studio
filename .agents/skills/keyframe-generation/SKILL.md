---
name: keyframe-generation
description: 用于 Codex AI Video Studio 的关键帧生成；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 关键帧生成

## 输入与输出
- 输入：project、storyboard-design、visual-style、asset-consistency；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/keyframe-generation-input.schema.json 和 schemas/keyframe-generation.schema.json。
- 输出：stages/keyframe-generation.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 按镜头创建首尾帧，携带原图、资产锁、风格与镜头版本；使用 Provider，保存候选路径。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after keyframe-generation`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/keyframe-generation.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
每镜头两张完整图片；尺寸正确，核查产品一致性；真实素材必须审核。

## 异常处理
失败使用有限重试；付费状态不明必须停机对账。

## 测试案例
重做S02仅生成S02新版首尾帧；其他镜头保持缓存。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
