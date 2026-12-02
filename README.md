# MLSys 六道 AI 基础设施课程项目调研

这份中文调研逐题说明 Agent 要交付什么、怎样计分、哪些开源实现可以复用，以及如何设计第一组对照实验。题目来自 2026 年秋季 AI Infrastructure 课程。本文是独立调研，课程规则和评测更新以官网为准。[课程项目官网](https://mlsys.github.io/projects/) · [中文题面](https://mlsys.github.io/projects/zh/)

| 材料 | 内容 |
|---|---|
| [第 2、4 题各 8 小时的完整对照](eight-hour-comparison/RESULTS.md) | 两题各用 ACP 和 CCI 4 小时。包含选题建议、逐案成绩、资源补测及[复现代码](eight-hour-comparison/reproduction/README.md) |
| [第 2、4 题 RTX 5090 短试跑](pilot-5090/README.md) | 在 SCO 上运行的修复与性能对照、用例级记录、可复现代码 |
| [完整报告](六题调研.md) | 六题对比、论文和源码依据、复算结果与实验建议 |
| [逐时检索记录](检索记录.jsonl) | 每行一条 JSON，含检索时间、题号、来源与读取范围 |
| [复算脚本与结果](复算/) | 使用公开题包复核输入、数值和评分的程序及数据 |

## 六道题

| 题目 | 核心问题 |
|---|---|
| [1 · 推理服务优化](https://mlsys.github.io/projects/#project-1) | 多人同时请求模型时，怎样缩短首 token 等待、后续生成和整段请求的时间？ |
| [2 · 自动代码修复](https://mlsys.github.io/projects/#project-2) | Agent 能否根据故障日志定位问题，在 120 秒内交出通过测试的补丁？ |
| [3 · 计算图融合与内核生成](https://mlsys.github.io/projects/#project-3) | 怎样减少中间张量的读写，同时保持前向输出和所有梯度正确？ |
| [4 · 数据传输与计算](https://mlsys.github.io/projects/#project-4) | 从普通 CPU 内存出发，怎样安排分块、传输和设备计算，让 CPU 更早收到结果？ |
| [5 · KDA 预填充](https://mlsys.github.io/projects/#project-5) | 如何在昇腾 910C 上加速 Kimi Delta Attention，并让下一段输入能从正确状态接续？ |
| [6 · 数学强化学习](https://mlsys.github.io/projects/#project-6) | 用答题奖励更新固定的 Qwen 模型后，它在相同条件下能多做对几道新题？ |

检索从北京时间 2026 年 12 月 1 日 21:42 持续到 12 月 2 日 03:42，每题一小时。报告区分了公开题包的 CPU 复算、按假设推导的数值和原作者的硬件测量。课程设备上的加速比及隐藏成绩仍需正式评测。[官方公开题包合集](https://mlsys.github.io/projects/downloads/all-public.zip)
