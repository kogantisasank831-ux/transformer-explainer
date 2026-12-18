# Tuning levers

Read in step 5 of SKILL.md. Change one lever at a time against the same model, workload, hardware and quality set.

- **Scheduling and batching:** concurrency and admission, continuous or dynamic batching, max sequences, batched tokens, chunked prefill, priorities, tuned to measured length and arrival distributions. Balance prefill throughput with decode latency; keep long prompts from starving interactive requests; bound queues and return actionable overload errors.
- **Prefix caching:** only for stable repeated prefixes with explicit keys, invalidation, memory bounds and tenant isolation. Verify real hit rate and saved compute; with unique prompts it can add overhead.
- **Quantization, kernels, compilation:** weight, activation or KV-cache quantization, optimized or fused kernels, graphs and compilation, CPU offload, each with compatibility and quality gates and measured load, warm-up, memory, throughput and tail latency. Engine support does not prove task quality.
- **Parallelism:** tensor, pipeline, data or expert, chosen from model fit, topology, communication and workload; measure scaling efficiency and failure domain. More GPUs can lower efficiency.
- **Speculative decoding:** draft or n-gram method chosen from the workload; measure acceptance and overhead and verify output quality; behavior depends on the pinned engine version.
- **Memory estimate:** weights, KV cache, activations, workspace, graph or compile memory and margin from the actual architecture (GQA, MQA or MHA, layers, head dims), precision, context and layout, then confirm with engine-reported capacity and controlled load; include fragmentation, replicas, adapters and other processes.
