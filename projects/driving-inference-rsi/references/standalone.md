# 单 Agent 执行手册

## 环境与输入

使用 Python 3.10 或更新版本，安装 NumPy。`demo` 仅依赖 NumPy。真实模型需 PyTorch 以及匹配的 torchvision、Pillow 和模型自身依赖。建议使用支持 `torch.load(weights_only=True)` 的可信版本。昇腾需驱动、CANN、匹配的 torch_npu 和可分配的设备，先加载对应环境。所有执行都在运行命令的机器上完成。服务器上用已有授权连接，将包与本次输入放进隔离目录，进入指定容器或解释器再运行。不要把密钥、SSH 配置、令牌写进任务、报告或经验记录。

只用可信资产。Python 适配器、仓库导入、TorchScript、预训练权重和绘图库都可能执行代码。必要时在专用容器中关闭外网，使用只读原件和单独可写工作目录。默认不开启后台服务，无需连接专家系统。预留输入、参考、自测、正式结果、诊断以及后续代次的磁盘空间。每个样本每个阶段各有 NPZ，密集分割模型若输出较大应先用独立试验任务估算空间。

## 从空目录开始

```bash
python -B "$DRIVE" --help
python -B "$DRIVE" demo --job smoke01
python -B "$DRIVE" verify --job smoke01
python -B "$DRIVE" export --job smoke01 --out release01
python -B release01/skill/scripts/drive.py predict --delivery release01 --weights smoke01-fixtures/linear.npz --samples smoke01-fixtures/samples --out replay01
```

`demo` 通过后用 `python -B "$DRIVE" replay --job smoke01 --delivery release01 --out verified01` 再核验交付包。

`demo` 的数据和模型位于任务的同级目录。每条命令中的输出必须是新路径。进入携带包的其他对话时，读取 `SKILL.md` 后，从真实任务开始。不要将演练数字作为项目验收。

## 真实模型任务

以下 JSON 的路径相对 JSON 所在目录解析。可用绝对路径。任务配置不接受额外键、重复键或以布尔值冒充的计数。每个可选字段均可直接省略。

```json
{
  "schema": 1,
  "job": "jobs/m01",
  "recipe": "custom",
  "repo": "upstream",
  "reference": "adapters/original.py",
  "candidate": "adapters/target.py",
  "weights": "weights/model.pth",
  "samples": "images",
  "target": "npu:0",
  "warmup": 1,
  "repeat": 3,
  "threads": 3,
  "timeout": 1800,
  "max_generations": 12,
  "requirements": "requirements.json"
}
```

运行 `python -B "$DRIVE" task --file task.json`。等价的直接入口为 `run`，字段中的下划线改为命令行连字符。`--job`、`--target`、`--recipe`、`--weights`、`--samples` 必填。custom 另需 `--reference` 和独立 `--requirements`。禁止改写设备为 CPU 来绕过不可用的 NPU。

| 可选输入 | 作用 |
| --- | --- |
| `--repo` | 加入导入路径，绑定选定源码、配置和动态库摘要。YOLOP 必须提供 |
| `--reference` | 自定义模型原始 CPU 适配器，必须实现 `describe()` |
| `--candidate` | 待验实现，默认复用参考适配器，模型参数、输入和前向结果在指定设备检查 |
| `--options` | 自定义适配器的公开配置 JSON，内容固化到任务与交付，不放秘密和会变化的外部路径 |
| `--fallback` | 预先指定的一个备选适配器，出现适用故障时最多自动尝试一次 |
| `--warmup / --repeat / --threads / --timeout` | 每样本预热、正式次数、线程数、单个子进程超时秒数，默认 1、3、3、1800 |
| `--labels / --quality-key / --ignore-label / --min-iou` | 像素语义标注目录、离散二维掩码键、可忽略标签和 mIoU 下限。默认键 `mask`，不默认丢弃任何标签 |
| `--max-forward-p95-ms` | 所有正式前向观测合计的第 95 百分位上限，单位毫秒，越低越好 |
| `--npu-memory-fraction / --min-free-mib` | NPU 进程分配器占总 HBM 的上限比例和加载前最低可用 MiB。可选，依赖 torch_npu 的相关接口。显存上限不保证设备独占或算力隔离 |
| `--requirements` | 见下方独立清单。内置模型省略时只证明当前目录已发现的样本与内置消费字段 |
| `--max-generations` | 含首代的总尝试数，默认 12，允许 1 到 1000。仅限制总次数，不要求用完 |
| `--initial-change` | 说明第一代相对原始实现改了什么 |

### 独立清单

从原始需求、数据集索引和下游消费者编写。清单先于运行确定。文件名须按实际解析顺序列全。outputs 与参考规则精确比对，包含类型、布局、绝对及相对容差、允许错误数。详见[检测示例](../assets/ssdlite/requirements.json)。下例与[分类适配器](adapters.md)对应，两个输入文件为示意。

```json
{
  "schema": 1,
  "basis": "车道分类接口，逐项核对类别得分和类别 ID",
  "samples": ["a.npy", "b.npy"],
  "quality": "unmeasured",
  "outputs": {
    "scores": {"kind":"continuous","dtype":"float32","layout":"N,C","atol":0.0001,"rtol":0.0001,"max_errors":0},
    "lane_type": {"kind":"discrete","dtype":"int64","layout":"N","max_errors":0}
  }
}
```

quality 填 unmeasured 表示无独立标签，measure 表示有语义分割标注、仅测量，required 还需传 labels 和 min_iou。用户明确要求业务精度时按要求实施和冻结，不能用未测或仅测量宣称已达标。设备、标签、阈值来自本次任务，一起写入 contract.json。外部清单防止双方共同遗漏已声明内容，无法证明清单作者没有遗漏。

样本目录只扫一层，按文件名排序，每批 1 至 512 份。自定义适配器读取目录内所有非隐藏文件。把标注、配置和程序放到其他目录。需要指定样本时可直接传单文件。标注为 `文件名去扩展名.npy`，二维整型，尺寸需和实际输出一致，禁止把参考的预测值当作人工真值。先确认类别映射。对有效像素逐类累计全批交并集，再对非空并集的类别求均值。此内置语义指标不适用于检测 AP、3D NDS 或轨迹 ADE。目标需要这些指标时，应另接官方评价器再验收。

## 现成适配器

```bash
python -B "$DRIVE" run --job lr01 --recipe lraspp --weights lraspp_mobilenet_v3_large-d234d4ea.pth --samples images --target cpu
python -B "$DRIVE" run --job yo01 --recipe yolop --repo YOLOP --weights YOLOP/weights/End-to-end.pth --samples YOLOP/inference/images --target npu:0
python -B "$DRIVE" run --job ts01 --recipe torchscript --weights net.pt --samples npy_inputs --target cpu
```

- LR-ASPP 使用 [TorchVision MobileNetV3 Large 官方权重和变换](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.segmentation.lraspp_mobilenet_v3_large.html)，检查全部分数和逐像素类别。输入图片支持 JPG、PNG、BMP、WebP。
- [YOLOP](https://github.com/hustvl/YOLOP/tree/8d8f68df318c71f01d6f813c024df646c7d1978f) 使用对应提交的原始代码、End-to-end.pth、示例道路图和原 demo 处理口径。需 OpenCV、PyYAML、yacs、tqdm、prefetch-generator、scipy、matplotlib 及仓库实际导入的依赖。Torch、torchvision 与 NPU 版本以本机配套环境为准。该适配器限定官方演示的缩放回投方式。非匹配分辨率应重新审查后处理，不能悄悄插值到方便比对的形状。
- TorchScript 限有参数的可信模型。每个 NPY 是一个含批维度的 FP32 输入，返回单个 N×F 浮点张量。只做数值验证。输出存在业务消费者就写自定义适配器并增加相应功能判据。

## 每步的实物

| 步骤与角色 | 接收 | 写入 | 未通过时 |
| --- | --- | --- | --- |
| 01 基线盘点 | 真实任务、代码、权重、样本 | `contract.json`、`01/baseline.json` | 补齐原件，修改原件须新建 |
| 02 适配评估 | 参考适配器、输出消费者 | `02/assessment.json` | 核对输出契约与业务范围 |
| R 判据评审 | 比较规则和硬指标 | `R/freeze.json`、样本与数组范围 | 在运行前按真实依据纠正，另起任务 |
| 03 环境验证 | 解释器、设备、导入依赖 | `03/ready.json`、运算探针 | 修环境再进 03 |
| 04 数据 | 原始样本和候选预处理 | `04/inputs.json`、逐样本 NPZ | 修正数据路径、顺序和布局 |
| 05.ref 参考 | 原始实现、同一权重和原图 | `05.ref/run.json`、参考 NPZ | 输入不一致回 04，参考失效停止 |
| 05 适配 | 候选和已绑定输入 | 全量自测、`05/selftest.json`、候选摘要 | 查漏项、精度与设备，隔离修复 |
| 06 运行 | 自测通过的候选 | 独立进程实测、`06/run.json` 和正式 NPZ | 排除环境、资源、重复性问题 |
| 07 验收 | 冻结规则、参考、正式结果 | `07/acceptance.json`、四类结果 | 明确失败原因并重新自测 |
| 08 回归 | 原始样本与全量候选 | `08/regression.json`、与参考及正式结果对照 | 修复状态、预处理或导出差异 |

上述目录名中的 01 至 08、R、05.ref 均在 `g001/` 等代次目录下。`state.json` 的 `links` 记录复用路径。`receipt.json` 将本步文件、依赖、角色版本与任务摘要关联。`index.html` 可直接本地打开。状态码 0 表示命令执行成功，2 表示本轮未采用或命令行参数错误，3 表示入口或校验异常。`ROLLED_BACK` 时查看 `active`。`verify` 重算选定候选，默认验证当前采用代。`--generation N` 可核验指定通过代。

## 准备可复验示例

此技能包不捆绑大权重、原图和外部模型源码。已有本地资产时直接使用上一节命令。需要复现这三个指定的公开示例时，可明确联网或指定离线缓存。检查源仓库的使用条件。联网模式只读取锁定的 GitHub 提交和 PyTorch 官方下载域，逐个核对文件大小与 SHA-256。运行推理本身不自动联网。

```bash
python -B /path/to/driving-inference-rsi/scripts/examples.py --model ssdlite --target cpu --out detector --download
python -B "$DRIVE" task --file detector/task.json
python -B "$DRIVE" verify --job detector/job
python -B "$DRIVE" export --job detector/job --out detector/release
python -B "$DRIVE" replay --job detector/job --delivery detector/release --out detector/replayed
```

`--model` 可为 `lraspp`、`yolop` 或 `ssdlite`。准备单个示例后到 JSON 里检查目标和样本，再启动任务。`ssdlite` 是在一份未内置它的独立包上完成的陌生模型接入，现以 [参考文件](../assets/ssdlite/reference.py) 和 [候选文件](../assets/ssdlite/candidate.py) 作为自定义接口示例保留。使用 [TorchVision SSDLite320 MobileNetV3 Large](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html) 的原始 CPU 口径，按原顺序完整比较每张图模型返回的坐标、分数、类别和数量。仅支持 CPU 复现，模型返回框数量并非真值。

离线时将 `--download` 换为 `--cache CACHE`。缓存下 `yolop/` 存放原始仓库，另放 *.pth 形式的 TorchVision 权重文件。具体路径和预期内容见 [锁定文件](../assets/example-files.json)。示例生成器只读取选定模型相关文件，原本的换行会根据 Git 内容校正。

已验证的本地 Windows CPU 环境为 Python 3.13.12、PyTorch 2.8.0+cpu、TorchVision 0.23.0+cpu、NumPy 2.4.4、Pillow 12.1.1。YOLOP 还用到 OpenCV 4.13.0、SciPy 1.16.2、matplotlib 3.10.6、scikit-learn 1.7.2、PyYAML 6.0.3、yacs 0.1.8、tqdm 4.67.1、prefetch-generator 1.0.3。这是复验环境记录。不要据此替换已配套的 NPU 环境。

回归测试可运行 `python -B /path/to/driving-inference-rsi/tests/self_test.py`。此测试只用 NumPy 及本地临时目录，测试内容覆盖生成、拒绝、恢复、回退和交付复跑。
