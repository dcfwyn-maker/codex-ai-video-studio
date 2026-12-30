# 真实模型 Provider 接入协议

内置三种实现：MockProvider（静态测试画面和静音）、ImportProvider（用户授权本地文件）及 GatewayProvider（通用 HTTPS）。接口为 quote(kind, request) -> 最大费用分，以及 generate(kind, request, target, job_id) -> 可选实际费用分，负责保存目标文件。供应商接口可按素材类型独立选模型。

## 显式启用 Gateway
项目模式 gateway，预算为人民币分，用户必须明确授权。以下金额仅演示协议，不是任何平台报价：
```bash
export VIDEO_STUDIO_GATEWAY_URL="https://YOUR_GATEWAY/v1/generate"
export VIDEO_STUDIO_GATEWAY_TOKEN="YOUR_TOKEN"
export VIDEO_STUDIO_IMAGE_MODEL="YOUR_IMAGE_MODEL"
export VIDEO_STUDIO_IMAGE_MAX_CENTS=100
export VIDEO_STUDIO_VIDEO_MODEL="YOUR_VIDEO_MODEL"
export VIDEO_STUDIO_VIDEO_MAX_CENTS=500
export VIDEO_STUDIO_AUDIO_MODEL="YOUR_AUDIO_MODEL"
export VIDEO_STUDIO_AUDIO_MAX_CENTS=100
python -m studio new projects/live --image path/to/product.png --brief "30秒广告" --mode gateway --review --budget-cents 6000
python -m studio run projects/live --allow-paid
```
PowerShell 对应语法：`$env:VIDEO_STUDIO_GATEWAY_URL = "https://YOUR_GATEWAY/v1/generate"`。密钥不能写入 project.json、日志或版本控制。示例 .env 不会自动加载。
在选择网关、模型、额度时需确认模型合同允许的素材处理及定价。Gateway 必须真实执行费用上限；本地无法控制第三方违反合同的额外收费。

## 请求
POST 配置的 HTTPS URL；Authorization: Bearer TOKEN；Idempotency-Key: job_id。禁止重定向。最长请求等待 300 秒。请求 JSON:
```json
{
  "kind": "image",
  "model": "your-image-model",
  "idempotency_key": "stable-job-id",
  "max_cost_cents": 100,
  "parameters": {
    "shot": "S01",
    "frame": "first",
    "width": 1080,
    "height": 1920,
    "prompt": "..."
  },
  "inputs_base64": {"source": "<PNG base64>"}
}
```
image 上传 source；video 上传 first/last；audio 传旁白文本及音频来源限制，要求返回原创或授权的 WAV 混音。API 网关负责真实供应商的异步提交、轮询、下载、授权音频和幂等。V1.0 不直接实现各平台专用异步 API。

成功 JSON:
```json
{
  "status": "succeeded",
  "artifact_base64": "<PNG/MP4/WAV base64>",
  "actual_cost_cents": 80
}
```
返回费用不得超过约定上限。图片是 PNG，视频是 MP4，音频是 WAV。上传单个输入限制 20 MiB，响应 128 MiB；避免返回不必要数据。音频不得复现、抓取受版权保护的音乐。除用户选定素材来源或明确选定适用服务外，默认不生成音乐。

## 失败与对账
每个付费任务先记录最高承诺金额，事务提交后才发送。成功后以供应商回执更新实际金额；没有确认回执则维持冻结上限。故障或进程退出不盲目重试。
使用 status 查看 running/uncertain 任务；在供应商后台核实该任务真正结算金额后才执行：
```bash
python -m studio reconcile projects/live "完整job-id" 20
python -m studio run projects/live --allow-paid
```
此操作不是退款，只记录人工核实后的账单；重试仍需要余量。不同项目之间预算独立，无法自动读取供应商全账户的剩余额度。若真实费用超上限，停止使用服务并人工解决。
