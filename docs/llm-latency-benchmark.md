# LLM 延迟实测结论

用 [tools/bench_llm.py](../tools/bench_llm.py) 对当前 `.env` 配置的模型做的真实调用测量（走的是生产同款 prompt/`CombinedTurnAgent.areply_stream` 代码路径，不是"hello world"合成测试）。

## 测得数据（2026-07-18）

- Provider：Aliyun 兼容模式 `https://llm-tssf1tecwb8qrgg0.cn-beijing.maas.aliyuncs.com/compatible-mode/v1`
- Model：`deepseek-v4-flash`
- 两组样例 prompt（L1 点餐场景 + L2 面试场景），共 4 次真实调用：

| 指标 | p50 | min | max |
|------|-----|-----|-----|
| TTFB（首个流式chunk） | ~8.2–12.3s | ~7.5s | ~32s（首轮偶发） |
| 总耗时 | ~8.5–12.6s | ~7.8s | ~32.4s |

## 结论（这是本次排查的核心发现）

**当前模型/供应商本身的响应延迟就是 7.5～12 秒量级，个别请求高达 32 秒。这已经远超"<1s"目标一个数量级以上，且发生在网络请求本身（TTFB），跟我们这边的调用链设计（是否流式、是否有线程跳转、是否有缓存）完全无关。**

也就是说：

1. 本次做的调用链精简（去线程跳转）、规则快路径扩展、进程内缓存、流式转发，对**能命中快路径/缓存的轮次**是有效的（可以做到本地计算，几乎零延迟）。
2. 但对于**真正需要调用大模型生成文案的轮次**，只要还在用这个 model/provider，无论怎么优化调用链，物理上都不可能达到 <1s —— 首字节都要等 8~12 秒。
3. 顺带验证了一个重要的技术细节：httpx/OpenAI SDK 的 `timeout` 参数只约束"每一次读操作"，不约束"整个流式响应的总耗时"——一个只是"慢慢吐字符"的请求可以在不触发单次读超时的情况下总共跑到 32 秒。因此本次改造额外加了一层基于 `time.monotonic()` 的总耗时硬性熔断（`LLM_TURN_TIMEOUT_SECONDS`，默认 15s，可通过环境变量调整），避免用户被晾在原地等 30 秒以上。

## 建议

- **在切换模型/供应商之前，先用 `python tools/bench_llm.py --model <候选模型> --base-url <候选endpoint>`（换一个真实可用的 key/endpoint）实测候选模型的 TTFB**，不要只看文档宣传的"极速"，用同样的脚本、同样的 prompt 对比。
- 如果找不到明显更快的候选，且产品上可以接受"多数轮次靠规则/缓存瞬间返回，少数真正需要大模型生成的轮次用打字机效果掩盖延迟"，那么本次改造里的流式转发（[docs 见 orchestrator/ws_handler 改动](../agents/combined_turn_agent.py)）已经是当前模型下能做的延迟体感优化上限。
- 如果产品目标就是"每一轮都要 <1s"，那这不是代码架构问题，必须先换一个真正低延迟的模型/供应商（多邻国级别的产品在生成式反馈上通常用专门优化过延迟的小模型，或者干脆把生成式反馈做成"异步补充"而不在关键路径上）。

## 如何复现

```bash
python tools/bench_llm.py --runs 3
python tools/bench_llm.py --model <candidate-model> --base-url <candidate-base-url> --runs 3
```

对比两组 `TTFB p50`，谁更接近产品目标就更值得用。
