# 陌生模型的适配方法

## 先把真实路径走通

1. 识别输入对象、官方 demo 或 test 入口、权重转换规则、预处理、推理函数、后处理和最终输出。记录有版本的依据。优先复用已有可信实现和公开 API。基线代码必须能独立推理，禁止从候选回填参考。
2. 用 CPU 原始实现先做一份试样，检查类型、形状、坐标、阈值、空输出、模型状态、下游实际使用的分支。将试样与正式任务分开，判据来源写到 `basis`。如果原始语义只能在专用 GPU、插件、通信环境上复现，停止使用默认 CPU 参考，先扩展可信参考接口并重新验证。
3. 把目标设备相关的迁移只写在候选里。无设备差异时可以共用一份文件，分别由参考和候选进程重新构建模型。若两侧共用预处理或后处理，须对照官方路径核对，工具不能发现两侧共同的语义错误。
4. 目标执行器支持 torch.nn.Module，默认将模型转换为 FP32、eval 和指定设备。冻结判据时要保证实际业务输出完整。在任务目录以外编写 `original.py`、`target.py`，以便保留多代历史。模型源代码、配置、自定义扩展留在只读 `--repo`，完整实现放在单个适配器文件中。禁止相对任务路径导入其他未绑定的代码。

## 适配器接口

所有函数都接收公开配置字典 `cfg`，常用键是 `weights`、`repo`、`target`、`options`、`role`。运行器会在模型导入前将给定仓库加入 Python 搜索路径。不要在模块顶层读取权重、探测设备、写文件或启动推理。`describe()` 必须能在主进程无模型导入的情况下调用。它提供参考计划，R 步骤会对照独立清单检查样本、字段及比较规则。对候选的同名函数不取信。以下为一个具体的分类器例子，写实际模型时按真实入口更换每个函数。

```python
import numpy as np
from common import continuous, discrete, ensure

def describe():
    return dict(schema=1, name="Lane type classifier", engine="torch",
                layout_in="N,C,H,W",
                outputs={"scores": continuous("N,C", 1e-4, 1e-4),
                         "lane_type": discrete("N", "int64")},
                basis="Original classifier returns N by C scores. Compare the same class decision.")

def preprocess(cfg, path):
    x = np.load(path, allow_pickle=False)
    ensure(x.ndim == 4 and x.dtype == np.float32, "expected batched FP32 tensor")
    return {"x": x}

def load(cfg):
    import torch
    from lane_model import build_model
    m = build_model(cfg["options"])
    state = torch.load(cfg["weights"], map_location="cpu", weights_only=True)
    m.load_state_dict(state, strict=True)
    return m

def configure(model, cfg, device):
    # Optional, for attributes not registered as torch buffers.
    if hasattr(model, "anchors") and hasattr(model.anchors, "to"):
        model.anchors = model.anchors.to(device)

def postprocess(cfg, raw, path, x):
    a = raw.numpy()
    return {"scores": a, "lane_type": a.argmax(1).astype("int64")}
```

查看完整可运行例子 [LR-ASPP](../scripts/recipes/lraspp.py) 和 [YOLOP](../scripts/recipes/yolop.py)。不需要仿照它们的网络结构或容差。

| 函数 | 必须满足 |
| --- | --- |
| `describe()` | 字段为 schema 整数 1、name、engine、layout_in、outputs、basis。用 `continuous(layout, atol, rtol)` 和 `discrete(layout, dtype)` 定义逐字段判据 |
| `preprocess(cfg,path)` | path 为 Path。返回非空字典，值为非空、有限的 NumPy 数组。浮点输入统一 FP32，整形、布尔标签保持语义。唯一键 `x` 会调用 `model(x)`，其他键调用 `model(**inputs)` |
| `load(cfg)` | 从原始权重构造含参数的 torch.nn.Module。运行器负责移动到目标，勿自行启用半精度。分类器、检测器和多输出网络可用包装模块调整签名 |
| `configure(model,cfg,device)` | 可选。设备迁移后处理未注册属性。使用实际传入的 device，参考进程始终是 CPU |
| `postprocess(cfg,raw,path,x)` | 原始输出包含张量、字典、列表或元组，张量已移至主机。x 是原预处理数组字典。输出含全部约定键的非空数组字典，类型和秩严格匹配 |

连续输出按 `abs(candidate-reference) <= atol + rtol * abs(reference)` 逐元素比较。离散字段逐元素相等。默认每样本每字段 `max_errors=0`。有明确依据时可在参考计划中指定非负整数上限，每个数组元素数必须严格大于上限。禁止候选看到结果后提高限值。模型必须至少有一个连续量。没有离散语义的模型将功能轴记为未评估。可变长度检测应给出真实 `count`，空结果用明确约定的占位行，类别和索引保持整型，包含顺序和置信度。不可只比较目标数或全局均值。

## 设备与算子迁移

| 现象 | 可执行的处理 | 必测反例 |
| --- | --- | --- |
| `.cuda()`、固定设备索引、漏迁移的网格 | 用输入的 `new_*`、`device`、注册 buffer 或配置函数重建。原始权重键保持严格一致 | CPU 与 NPU 都实测，检查形状变化和二次调用 |
| 自定义 CUDA 算子与 deformable attention | 先固定 dtype、布局、偏移单位、插值、padding 和梯度需求。找等价已有实现或写小范围张量参考，再封装同签名目标算子 | 越界、边界、空张量、非连续输入、重复索引和极值。用相同输入验证子算子后再回全模型 |
| 体素化、稀疏卷积、scatter | 核对坐标量化顺序、体素范围、重叠归并方式、点数上限、索引顺序和溢出策略。记录内存上限 | 空点云、重复点、边界、密集体素。稠密展开前核算峰值内存 |
| 多相机 BEV | 对每个样本保存相机序、内外参、坐标系、图像变换、时间戳与有效掩码。多输入用具名数组和包装模块传入 | 固定投影点检查像素回投、左右手系、角度单位和图像缩放 |
| 时序或跨帧缓存 | 以一个完整序列或显式历史窗口作为单个样本，每轮在模型内部从明确初态执行。外部隐式状态必须另写运行器 | 场景切换、首帧、缺帧、乱序、重复推理 |
| 末端微小数值差异造成决策变化 | 对比 logits、分支排序、置信门槛和 NMS 之前的几何数据，定位首个决策翻转点 | 阈值邻域、并列分数、接近整数的像素坐标、无检测帧 |

已知目标不支持的算子必须明确修复、说明分区执行边界或停在待处理。只把输入和结果搬到 NPU 不能证明模型内部的每个算子都跑在 NPU。若要求全算子驻留或排查隐藏 CPU 回落，另取目标环境的执行图和 profiler 证据。
