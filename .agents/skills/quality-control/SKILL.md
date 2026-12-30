---
name: quality-control
description: 用于 Codex AI Video Studio 的画质检查；当用户要求制作、审核或修复商业视频对应环节时使用。
---

# 画质检查

## 输入与输出
- 输入：project、asset-consistency、video-generation、auto-editing；以项目 project.json 和 stages/ 对应 JSON 为准。
- 结构契约：项目根目录 schemas/quality-control-input.schema.json 和 schemas/quality-control.schema.json。
- 输出：stages/quality-control.json 及其中 artifacts 指向的文件。

## 执行步骤
1. 阅读项目 AGENTS.md 和上游阶段结果，校验输入契约。
2. 检查全片解码、分辨率、帧率、时长、原图哈希、音轨；人工检查产品外观、闪烁、文字及声音授权。
3. 使用项目执行引擎：`python -m studio run <项目路径> --stop-after quality-control`。不要绕过预算、审核、缓存和来源记录。
4. 检查生成文件与质量标准；如为离线模板，明确标记，不声称已调用生成模型。

## 提示词模板
读取项目 templates/quality-control.md，将输入的已确认事实填入；输出应符合 JSON Schema。不要擅自编造卖点或改变产品。

## 验收标准
技术检查全部成功；真实模式完成审核后才可导出。

## 异常处理
定位不合格镜头，redo 指定编号；不得自动把语义检查标为通过。

## 测试案例
损坏视频阻止导出；Mock 语义质检标记不适用。
执行 `python -m unittest discover -s tests -v` 检查共享执行引擎与契约。单个阶段的用例亦收录 docs/skill-test-cases.json。
