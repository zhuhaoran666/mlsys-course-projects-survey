# 单卡 8 小时实验复现材料

P2 和 P4 各使用单张 RTX 5090，分两个四小时阶段。协议在第七小时冻结选择。两题的成绩对应课程公开题和本项目自建的留出题。时间奖励按八小时取零。教师隐藏题和正式评分由课程方掌握。[课程说明](https://mlsys.github.io/projects/)

## 离线复算

在本目录运行 `python3 verify.py`（Python 3.9 或更新版）。脚本验证逐文件 SHA-256，以 64 个修复任务的独立裁决和耗时重算 P2，以 33 个正确性单元和 9 个形状的基线及候选三轮原始耗时重算 P4。逐案时间、正式资源判定和评分后的 Nsight 观测见 [measurements.json](measurements.json)。P2 主分采用修复加独立验收的主动用时；各题从接收到批量评分的等候敏感性也收录在文件中。P4 条件分假定三个待核实计算族均获资源认可。评分外观测无法改变冻结回执。

## P2 代码修复

搜索最终选用 `rewrite`，生成配置、各策略定义和逐家族比较分别在 [software.json](software.json)、[agent.py](p2/agent.py) 和 [selected.json](p2/selected.json)。每次推理给模型故障描述、可编辑文件、可见测试和原始失败日志。最多提交两次候选补丁。实际使用模型为 Qwen2.5-Coder-7B-Instruct，BF16，贪心生成，每次最多 768 个新 token。[固定模型](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/tree/c03e6d358207e414f1eca0bb1891e29f1db0e242)

在 Linux 上准备与 [software.json](software.json) 一致的 Python、PyTorch、CUDA 和 Transformers，并安装 Accelerate、pytest 和 git。下载 [P2 课程包](https://mlsys.github.io/projects/downloads/p02-public.zip)。从 [已发表的 pilot 源码](https://github.com/zhuhaoran666/mlsys-course-projects-survey/tree/bbcc5fc5625decf6ec5895365a560aacf7e87a08/pilot-5090/p2) 取得 [依赖清单](p2/pilot-dependencies.json) 中的四个文件，放在同一目录。下列变量分别指向课程 ZIP、pilot 库、模型快照（目录名为固定修订号）及新的输出目录。预填冻结选择即可运行 64 个可见任务。

```sh
mkdir -p "$OUT"
cp p2/protocol.json p2/selected.json "$OUT/"
python p2/unit.py final --official "$P2_ZIP" --pilot "$PILOT_LIB" --model "$MODEL_SNAPSHOT" --visible evaluation/frozen/p2/tasks --out "$OUT" --max-seconds 3600
```

`evaluation/frozen/p2/tasks` 是本项目编写的 48 个仓库。其 48 份独立回归，以及为 16 道课程公开题编写的 16 份额外断言，分别位于 `evaluation/frozen/p2/independent` 和 `evaluation/frozen/public/independent`。评测者在固定补丁后，使用课程 `check_patch.py --task TASK --patch DIFF --regression TEST --output RESULT` 在干净副本上复查。再次评测时将独立断言与修复进程隔离。原始故障及参考修复的正负对照见 [验证摘要](evaluation/reference-validation/checks.json) 和 [公开题对照](evaluation/reference-validation/public-controls.json)。

## P4 传输与计算

[submission.py](p4/submission.py) 是搜索生成并实际评测的完整文件，其中含课程发布的串行基线函数，作为可选执行路径。文件的 SHA-256 为 `3ba07de48c0b937ffb9fa055a19ab819433345eeebe51a934a7be932f83ddfe3`。每类的排序、用于选择调度策略的邻居数及训练/验证覆盖量见 [selection.json](p4/selection.json)。PyTorch 实现配合可选 Triton 路径；TF32 已关闭。将 [P4 课程包](https://mlsys.github.io/projects/downloads/p04-public.zip) 解压，令 P4_DIR 指向内含 check.py 和 reference.py 的 p04 目录。两份课程 ZIP 的固定校验值在 [identity.json](identity.json)。

```sh
python evaluation/score_p4.py --official "$P4_DIR" --submission p4/submission.py --cases "$P4_DIR/cases.json" --output public-measured.json
python evaluation/score_p4.py --official "$P4_DIR" --submission p4/submission.py --cases evaluation/frozen/p4/cases.json --output heldout-measured.json
```

计时从 CPU 输入到可读取的 CPU 输出，覆盖主机锁页、H2D、计算、D2H 和完成同步。输入生成在计时范围外，参数预先位于设备。公开与留出性能用例分别为 3 和 6 个，每个形状分别为基线和候选各测三轮，每轮五次预热和五次测量。基线与候选在同一设备配对。对两侧的三轮中位数取比值，取 log₂ 后截断至 0–1，三族等权，公开/留出权重 25%/75%。

独立 P4 集另含 18 个一般数值用例、3 个三次连续调用及 3 个资源检查。[形状与种子](evaluation/frozen/p4/cases.json) · [CPU 参考与恢复控制](evaluation/reference-validation/p4-checks.json)

评分后的 Nsight 补测在每个计算族一个独立进程内运行相同冻结提交。设备和锁页内存的分配/释放正控、候选事件数量和观测字节数可在 measurements.json 的 p4.resources 中查阅。两类内存上限各 512 MiB，只对已观察路径给出结论。Nsight 性能计时未用于评分。[补测程序](p4/resource_evidence.py)
