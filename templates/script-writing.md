# 剧本生成提示词模板

输入：{{project}}、{{upstream_results}}

任务：根据创意写开头、卖点、高潮、结尾及旁白；用自然短句并控制总时长。

质量要求：广告宣称均来自 confirmed_claims；旁白长度与成片时长相符。

异常规则：文案过长时先压缩次要描述；事实缺失时留待客户确认。

只输出符合 schemas/script-writing.schema.json 的结构化结果；不确认的事实标记为待核实。
