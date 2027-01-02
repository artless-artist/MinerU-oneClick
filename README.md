# MinerU 便携版（Windows x64）

MinerU: 把 PDF / 图片 / Word / PPT / Excel 等文档转成结构化 Markdown 等格式，便于AI进行解析的开源项目，源项目地址：[opendatalab/MinerU](https://github.com/opendatalab/MinerU)

本项目为 MinerU 的 Windows版本免安装整合包，内置一键启动、环境自检，**首次启动时自动补齐组件**（Python 依赖 + 模型权重），不含任何对 MinerU 源码的修改。

本整合包具体特性如下：

- **便携版**：不自带安装程序，双击 `启动MinerU.bat` 就能用；整包可搬移，自带环境无须配置；不写注册表，删除文件夹即可卸载
- **自动配置**： 首次启动会自动下载所需环境与模型（优先使用国内的镜像源以加速下载），如果检查到已经就绪就跳过，不会重复下载（如果需要在无网环境下使用，可以先在有网电脑上启动一次，待下载就绪后将整个整合包的文件夹复制到无网电脑上）

---

## 特别注意

- 本整合包为自动下载模型增加了用户选择机制：在首次启动时，需要选择之后使用basic档位或者standard档位，这将决定所下载的文件
  - 选择前者只会下载小模型，占用体积小，对电脑性能要求低，但是解析效果稍差，而且只有fast与basic两个档位可用
  - 选择后者则会下载小模型加上VLM模型，占用体积大，对性能要求高，但是在fast与basic两个档位的基础上还能够启用解析效果更好的standard与advanced档位
  - 在首次启动时选择basic，在之后可以在菜单的“检查并补齐缺失组件”选项中继续下载VLM模型，使用完整功能
- 虽然本整合包为便携处理，但是尽可能放在纯英文且较短的路径下
  - 因为项目中的VLM模型依赖 llama.cpp 的 Windows 原生库，无法在中文路径下使用，路径含中文时本包不会使用VLM解析版面，虽然仍能正常工作，且对于纯文本 PDF 效果差不多，但要用完整质量就请放英文路径
  - 如果路径太长，在解析完成就会出现无法下载的情况，这时文件其实已经就绪了，存放在整合包的output下，只是无法下载；请确保路径与文件名不要超过260个字符，或者在Windows系统中打开长路径设置

## 快速开始

1. 下载并解压本包到任意目录（**路径使用纯英文，不要包含中文字符**）
2. 双击 **`启动MinerU.bat`**（或 `Start-MinerU.bat`，两者等价，只是为了防止某些终端对中文支持不好）
3. 首次启动若缺组件会自动下载，需要选择一下模式（standard模式会下载完全的包体，而如果电脑性能不足，可以选择basic模式，只会下载较小的模型），等它跑完
4. 弹出菜单后输入1再回车，打开对应网址即可使用；或者选择2，在命令行模型下给出文件夹路径一次解析整个文件夹内的所有文档

```
  [1] 打开网页界面 (WebUI)      ← 推荐，拖拽文件即可解析
  [2] 解析文件（命令行向导）
  [3] 打开 MinerU 命令行
  [4] 环境自检 / 模型校验
  [5] 检查并补齐缺失组件（依赖 + 模型）
  [6] 升级 MinerU（只换程序，不动模型）
  [0] 退出
```

也可以直接把 PDF 拖到 `启动MinerU.bat` 上，或者直接使用 AI Agent 调用，跳过菜单直接解析

---

## 目录结构

```text
MinerU/
├─ 启动MinerU.bat            # 一键入口（中文名，方便双击）
├─ Start-MinerU.bat          # 同上（ASCII 名，方便命令行/脚本调用）
├─ README.md                 # 本文件
├─ LICENSE-MinerU.md         # MinerU 官方许可证（再分发请保留）
├─ .gitignore               # 分发用忽略规则，避免模型文件入库
├─ requirements.lock.txt     # 依赖的版本锁定表，供首启精确复现
│
├─ app/                      # 启动器与自检（纯 Python，可读可改）
│  ├─ launcher.py            #   交互菜单、横幅、自检 [4]、补齐 [5]、升级 [6]
│  ├─ bootstrap.py           #   首启自举：装依赖 + 下模型
│  ├─ pkg_info.py            #   所需环境与模型的检查结果
│  ├─ env_setup.py           #   环境隔离：所有可写路径重定向进包内
│  ├─ uikit.py               #   控制台输出保险：按窗口宽度安全折行（见文件头注释）
│  ├─ cli.py                 #   命令行转发壳
│  └─ bin/*.bat              #   mineru / mineru-kit / mineru-api 等命令外壳
│
├─ scripts/
│  └─ bootstrap_python.ps1   # 步骤 0：下载便携 CPython（纯 ASCII，只输出英文）
│
├─ skills/
│  └─ mineru-portable/       # Agent Skill（已适配本包，见「在 AI Agent 中使用」）
│     └─ SKILL.md
│
├─ runtime/python/           # 便携解释器（首启自动下载，不入库）
├─ data/                     # 全部可写数据（模型/日志/临时/缓存，不入库）
│  └─ models/                #   模型权重（首启自动下载，不入库）
└─ output/                   # 解析结果默认输出到这里（不入库）
```

---

## 高级用法

包内已经为你准备好命令外壳（`app\bin\` 优先于 `Scripts\`，保证整包搬移后仍可用）。  
从菜单 **[3] 打开 MinerU 命令行** 进入交互式 shell 后：

```bat
:: 解析单个文件，指定档位与输出格式
mineru-kit parse 文档.pdf -o D:\out --tier standard -f markdown

:: 核对模型状态
mineru-kit models verify --tier standard

:: 起 WebUI，指定端口（`--tier` 是服务端档位上限：basic 只放两档，advanced 放全部四档）
mineru-kit webui --server-name 127.0.0.1 --server-port 7860 --tier advanced

:: 查看完整帮助
mineru-kit --help
```

也可以不进 shell，直接用包内解释器调用：

```bat
runtime\python\python.exe app\cli.py mineru-kit parse 文档.pdf -o output --tier basic
```

---

## 升级 MinerU

上游发了新版本，**不用重新下载整个整合包** ，`output` 里的结果以及档位设置都不受影响，只换程序部分；模型多数时候能继续用，若上游换了模型仓库（4.5 就换过），菜单 `[4]` 会显示缺失，按 `[5]` 补下即可（注意，有时上游产生的更新会影响整合包的运行，可以告知我进行修改，或者找 AI 自行修复）。

在菜单里选 **`[6] 升级 MinerU`**：它会列出可安装的版本，在确认后走国内镜像升级，并自动做三件收尾：

1. **冒烟测试**：把 7 个命令入口逐个 import 一遍，并检查网页界面扩展（4.5 起是独立包 `mineru-webui`）是否齐备 —— 撞出「新版改了模块结构 / 拆包」这类 pip 查不出的问题；
2. **同步自写层**：改掉 `app\pkg_info.py` 里的 `MINERU_VERSION`，并按当前环境重新生成 `requirements.lock.txt`；
3. **核对模型**：问新版期望哪些模型仓库，再查本机模型是否齐备；缺了就提示用菜单 `[5]` 补下（模型清单运行时直接读上游随包清单，上游改名或换权重不用再改自写层）。

升级后横幅与**窗口标题栏**都会自动显示新版本号（运行时读已安装包的 `dist-info`，不依赖任何文件被改写）。

若出错，可以告知作者或 AI 进行修复，或回退到旧版本暂时使用。

手动升级（等价做法）：

```bat
runtime\python\python.exe -m pip install --upgrade "mineru[webui]" -i https://mirrors.aliyun.com/pypi/simple
```

### 升级过程中产生过现已修复的问题
> **4.5 起 WebUI 拆成了独立分发包**：`mineru-webui` 只挂在 `mineru[webui]` extra 上，核心包不再依赖 gradio。
> 只装 `mineru==X` 的话，菜单 `[1]` 启动会报「请运行 pip install "mineru[webui]==X" 安装 WebUI」。
> 菜单 `[6]` 和 `[5]` 现已统一带 `[webui]` 安装，自检 `[4]` 也会把 `mineru-webui` 单列一行。

> **4.5 起模型仓库也换过**：小模型目录从 `MinerU-4_models_onnx` 改成 `MinerU-4.5_models_onnx`，
> 权重从 `PP-DocLayoutV2` 换成 `V4` 等，体积也从约 0.9 GB 降到约 0.4 GB。
> 此前自写层把旧清单写死，首启下载完成后仍会误报「模型未能下载完整」；现在模型就绪判定改为
> 运行时读上游随包清单，旧版遗留目录会在升级时提示可删。

> 镜像换成 `https://pypi.tuna.tsinghua.edu.cn/simple` 也行，但清华源偶尔对 mineru 的 wheel 文件返回 403，遇到就换阿里云。

>**为什么升级后还得动自写层？** `app\pkg_info.py` 的 `MINERU_VERSION` 和 `requirements.lock.txt`
是照当前版本写死的：`bootstrap` 补齐依赖时**第一个计划就是 `-r requirements.lock.txt`**，
不改这两处，下次菜单 `[5]` 补依赖会把刚升上去的版本**降级回旧版**。菜单 `[6]` 会自动处理，手动升级请自己改。

>**什么情况不能只换程序**：新版要求更高的 Python、改了命令名或档位名 —— 那要改 `app\` 里的几个常量
（`env_setup.VLM_TIERS`、`cli.py` 的入口表、`launcher.py` 的档位文案）；只有**换了模型仓库**才需要重下模型。
升级后跑一次菜单 `[4]` 环境自检即可确认。 
**4.1 起已经踩过的一个坑**：上游把 WebUI 的档位上限参数从 `--api-server-tier` 改名成 `--tier`，
> 并且把 `advanced` 拆成了独立一档（旧的 `standard` 放四档，新的 `standard` 只放三档）。
> 启动器现在**不写死**这个参数：选项名从上游 webui 命令的声明里探，取值从上游档位映射表反查，
> 探不到就不传（退回上游默认）。所以这类改名以后不用再改代码。

---

## 在 AI Agent 中使用（可选）

如果希望完全由AI代劳，本包自带一个**已适配便携版的 Agent Skill**，放在  
`skills\mineru-portable\SKILL.md`。让 AI 安装 `skills\mineru-portable`：安装时它会问一次整合包所在路径（若直接从包内安装会自动识别并请你确认），把路径写进 skill 再复制到 skills 目录。装好之后，直接对 Agent 说“帮我读一下这份 PDF 讲了什么”，它就自己调包内命令、把结果读出来回答你，不会再问整合包在哪。

这个 skill 是 MinerU 官方 skill 的便携适配版，主要差异：

- 调用方式改成走本包（`app\bin\*.bat` 或 `runtime\python\python.exe app\cli.py`），不假定 PATH 里有 `mineru`
- 去掉安装/升级步骤（本包免安装），并说明模型档位、包路径需为纯英文才能用 VLM 档等本包特有事项
- 注明**有状态文档库（doclib）路线当前不可用**，主力走无状态的 `mineru-kit parse`（详见 skill 内的说明）

它只是一份说明文档，**不含任何脚本、不会安装或下载东西、也不修改 MinerU 源码**；所有命令都只在包内运行。

---

## 如何自己构建

1. 从 [PyPI](https://pypi.org/project/mineru/) 或 [官方仓库](https://github.com/opendatalab/MinerU) 取对应版本的 `mineru-<版本>-py3-none-any.whl`
2. 用 `scripts\bootstrap_python.ps1` 下载便携 CPython（版本由脚本固定）
3. `runtime\python\python.exe -m pip install -r requirements.lock.txt`（国内先加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`）
4. `runtime\python\python.exe app\bootstrap.py --tier standard` 预下模型
5. 手工清理 `__pycache__` / `*.pdb` / `data\{logs,temp,gradio,...}` 后再分发包

---

## 许可证与致谢

- **MinerU**  [MinerU Open Source License](https://github.com/opendatalab/MinerU/blob/master/LICENSE.md) 基于 Apache 2.0 开源，并带有如下附加条款：
  - 商业使用：MAU ≤ 1 亿 **且** 月收入 ≤ 2000 万美元时免费；
  - **署名义务**：若基于 MinerU 向第三方提供在线服务，必须在界面或公开文档显著位置标明使用了 MinerU。
- **便携 CPython** 由 [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone) 提供，遵循 PSF Python 许可证。
- **模型权重**来自 ModelScope：
  - `OpenDataLab/MinerU-4.5_models_onnx`（ONNX 小模型：版面/OCR/公式/表格）
  - `jinzhenj/MinerU2.5-Pro-2605-1.2B-GGUF`（版面 VLM，GGUF）
- 本整合包（`app/` + `scripts/`）不修改 MinerU 任何源码。
