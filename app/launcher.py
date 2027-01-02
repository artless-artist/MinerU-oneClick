"""MinerU 便携版 —— 一键启动菜单。

所有中文提示都在这里打印（启动用的 .bat 保持纯 ASCII，避免 cmd.exe 按
GBK 解析 UTF-8 时吞掉换行导致的诡异报错）。

「缺什么、齐了没」的判断统一取自 pkg_info，首启自动补齐交给 bootstrap，
本文件只负责交互与展示。当前 mineru 版本不写死在这里 —— 一律问
importlib.metadata（升级后菜单 [6] 会自动改掉 pkg_info 里的记录值）。
"""

from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path

import bootstrap
import env_setup
import pkg_info
from env_setup import DATA_DIR, MODELS_DIR, OUTPUT_DIR, PYTHON_EXE, ROOT
from pkg_info import (
    LLAMA_SERVER,
    REQUIRED_MODULES,
    dir_size,
    human,
    models_ready,
    models_ready_for,
    small_model_state,
    vlm_model_state,
)

LINE = "=" * 66


# --------------------------------------------------------------------------
# 工具
# --------------------------------------------------------------------------
def vulkan_devices() -> list[str]:
    """探测版面 VLM（llama.cpp）可用的 Vulkan 设备。

    直接问包内的 llama-server --list-devices，得到的就是真正会被使用的设备，
    比查注册表或读驱动信息可靠。探测失败/无设备时返回空列表（此时 VLM 会自动
    回落到 CPU，功能不受影响，只是慢）。
    """
    if not LLAMA_SERVER.is_file():
        return []
    try:
        proc = subprocess.run(
            [str(LLAMA_SERVER), "--list-devices"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:  # noqa: BLE001
        return []
    out = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return [line.strip() for line in out.splitlines() if line.strip().startswith("Vulkan")]


def run_mineru(args: list[str], *, cwd: Path | None = None) -> int:
    """以包内解释器运行 ``mineru app.cli`` 命令，输出直通当前控制台。"""
    env = env_setup.build_env()
    cmd = [str(PYTHON_EXE), str(ROOT / "app" / "cli.py"), *args]
    print()
    try:
        return subprocess.call(cmd, env=env, cwd=str(cwd or ROOT))
    except KeyboardInterrupt:
        print("\n[已中断]")
        return 130


def pause(msg: str = "按回车键返回菜单…") -> None:
    try:
        input(f"\n{msg}")
    except (EOFError, KeyboardInterrupt):
        print()


def ask(prompt: str, default: str = "") -> str:
    try:
        raw = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return default
    return raw or default


def strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


# --------------------------------------------------------------------------
# 版本号
# --------------------------------------------------------------------------
def current_version() -> str:
    """已安装的 mineru 版本。

    运行时问 importlib.metadata（即 site-packages 里的 dist-info），所以**升级后
    自动跟随**，不依赖任何文件被改写；`MINERU_VERSION` 只在元数据读不到时兜底。
    """
    return pkg_info.mineru_version() or pkg_info.MINERU_VERSION


def set_console_title() -> None:
    """把控制台窗口标题栏同步成实际版本号。

    启动的 .bat 必须保持纯 ASCII（cmd 按 OEM 代码页解析 bat，中文会出错），
    所以那里只能写死的 `title MinerU Portable`；真正的版本号由这里补上。
    非 Windows，或 stdout 被重定向（无控制台）时静默跳过，不影响任何功能。
    """
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(f"MinerU {current_version()} Portable")
    except Exception:  # noqa: BLE001
        pass


# --------------------------------------------------------------------------
# 横幅
# --------------------------------------------------------------------------
def banner() -> None:
    small, vlm = models_ready()
    chosen, _partial = pkg_info.read_tier_choice()
    print()
    print(LINE)
    ver = current_version()
    # 标题刻意写短：控制台把 「——」「→」 这类「歧义宽度」字符按全角渲染，比 uikit
    # 的宽度表算出来的更宽；标题一长，窄窗口里就会被控制台自己折断成半行（实测 67 列即折）。
    print(f"  MinerU {ver}  便携版   PDF / 图片 / Office → Markdown")
    print(LINE)
    print(f"  程序目录 : {ROOT}")
    print(f"  模型目录 : {MODELS_DIR}")
    print(f"  输出目录 : {OUTPUT_DIR}")
    status_small = "就绪" if small else "缺失"
    status_vlm = "就绪" if vlm else "缺失"
    total = dir_size(MODELS_DIR)
    deps_bad = len(pkg_info.deps_problems())
    deps_state = "就绪" if deps_bad == 0 else f"缺失 {deps_bad} 项"
    print(f"  Python 依赖 : {deps_state}")
    print(f"  模型状态 : 小模型 {status_small} / 版面 VLM {status_vlm}   (共 {human(total)})")
    if chosen is not None:
        print(f"  档位偏好 : {chosen}（决定补下哪些模型、命令行向导的默认值；")
        print("               WebUI 内可随时切换档位，不受此项限制）")
    # 只有「当前档位真的不够用」才提示补齐 —— basic 用户不用看 VLM 缺失的告警
    active = chosen or ("standard" if env_setup.path_is_ascii() else "basic")
    if deps_bad or not models_ready_for(active):
        print("  [提示] 组件不完整：菜单 [4] 可查看缺什么，[5] 可自动补齐")
    if not env_setup.path_is_ascii():
        print(LINE)
        print("  [重要] 本包所在路径含非英文字符，standard / advanced / flash 档")
        print("         无法调用版面 VLM（会报“No mapping for the Unicode character”）。")
        print("         请把整个文件夹移到纯英文路径（如 D:\\Tools\\MinerU）后使用；")
        print("         或先改用 basic 档（中文路径下可正常工作）。")
    print(LINE)


def ask_tier(*, first_run: bool = False, default: str = "standard") -> str:
    """询问解析档位，返回 "standard" / "basic"。

    只在需要时调用（首次下载模型、或进入 WebUI / 解析向导）。
    ``first_run=True`` 时用「下载量」口径提示，其余场景用「识别质量」口径。
    ``default`` 是回车时的取值：优先沿用使用者上次选过的档位。
    """
    print()
    if first_run:
        print("  请选择要下载的模型档位（现在选，之后才开始下载）：")
        print("    [1] standard  小模型 + 版面 VLM   约 2.1 GB  （推荐，识别质量最好）")
        print("                  公式、表格、多栏排版更准")
        print("    [2] basic     仅小模型            约 0.9 GB  （快、省空间）")
        print("                  纯文本 PDF 效果接近；复杂排版 / 公式可能识别不佳")
        print()
        print("  提示：选 basic 可省下约 1.2 GB；以后想升级，菜单 [5] 可随时补下。")
    else:
        print("  解析档位（影响识别质量与速度）：")
        print("    [1] standard  推荐。ONNX 小模型 + 版面 VLM，识别质量最好")
        print("                  公式、表格、多栏排版更准；较慢、占显存较多")
        print("    [2] basic     只用 ONNX 小模型。快、省显存，纯文本 PDF 效果接近")
        print("                  无版面 VLM，复杂排版 / 公式可能识别不佳")
    hint = "1" if default != "basic" else "2"
    picked = ask(f"  请选择 [1/2]（回车={hint}）：", hint)
    return {"1": "standard", "2": "basic"}.get(picked, default)


def remembered_tier() -> str:
    """使用者上次选定的档位；从没选过则返回按路径推出的默认值。"""
    chosen, _partial = pkg_info.read_tier_choice()
    if chosen is not None:
        return chosen
    return "standard" if env_setup.path_is_ascii() else "basic"


def webui_full_tiers() -> bool:
    """WebUI 该不该对外广告全部档位 —— 由「本机实际装了什么」决定，而不是去问使用者。

    为什么这里不能问：界面里本身就有一个档位滑块，候选项来自服务端广告出来的能力。
    启动前再问一遍，除了多余，还会把界面的选项从 4 个砍成 2 个 —— 明明装全了
    模型的人，反而在界面里找不到 standard / advanced。所以只判断「最高能跑到哪」，
    把具体选哪档留给界面。

    为什么也不用上游的 `--tier auto`：它只看硬件、不看模型 —— CPU 机器哪怕 VLM
    装齐了也只放开两档，GPU 机器哪怕只有小模型也放开四档（一选就报模型未就绪）。
    """
    small, vlm = models_ready()
    return small and vlm and env_setup.path_is_ascii()


def resolve_tier(tier: str, *, where: str) -> str:
    """按档位把模型备齐；缺什么补什么，全部就绪时静默通过。

    返回最终实际使用的档位（中文路径下 VLM 档会被自动降回 basic）。
    """
    blocker = env_setup.vlm_path_blocker()
    if tier in env_setup.VLM_TIERS and blocker is not None:
        print()
        print("  [冲突] 所选档位需要版面 VLM，但它无法在非英文路径下加载：")
        print(f"    {blocker}")
        print()
        print("  已自动改用 basic 档继续（纯文本 PDF 效果差不多）。")
        print(f"  如确实要 standard：先把文件夹移到纯英文路径，再重跑{where}。")
        tier = "basic"
        pkg_info.write_tier_choice(tier)

    if not pkg_info.deps_ready() or not models_ready_for(tier):
        print()
        print(f"  所选档位（{tier}）组件还没齐，先补齐再继续。")
        if not bootstrap.ensure_ready(tier=tier, argv=["--tier", tier], ask_if_missing=False):
            print()
            print("  [失败] 组件未能补齐，请检查网络后重试；")
            print("         或改用菜单 [5] 手动补齐。")
            pause()
            return tier
    return tier


def menu() -> None:
    print()
    print("  [1] 打开网页界面 (WebUI)      ← 推荐，拖拽文件即可解析")
    print("  [2] 解析文件（命令行向导）")
    print("  [3] 打开 MinerU 命令行")
    print("  [4] 环境自检 / 模型校验")
    print("  [5] 检查并补齐缺失组件（依赖 + 模型）")
    print("  [6] 升级 MinerU（只换程序，不动模型）")
    print("  [0] 退出")
    print()


# --------------------------------------------------------------------------
# [1] WebUI
# --------------------------------------------------------------------------
def action_webui() -> None:
    port = env_setup.find_free_port(7860)
    url = f"http://127.0.0.1:{port}"

    # 不再询问档位：界面里本来就有档位选择器，这里只决定「本机能跑到哪一档」。
    full = webui_full_tiers()
    tier = "standard" if full else "basic"   # 补齐时用的档位（自写层的叫法）
    if not pkg_info.deps_ready() or not models_ready_for(tier):
        print()
        print(f"  补齐 {tier} 档所需组件…")
        if not bootstrap.ensure_ready(tier=tier, argv=["--tier", tier], ask_if_missing=False):
            print()
            print("  [失败] 组件未能补齐，请检查网络后重试；")
            print("         或改用菜单 [5] 手动补齐。")
            pause()
            return

    print()
    print(LINE)
    print("  即将启动网页界面，浏览器会自动打开：")
    print(f"      {url}")
    print("  首次解析需要加载模型，可能要等几十秒。")
    print("  关闭时：回到本窗口按 Ctrl+C，或直接关掉本窗口。")
    print(f"  档位在界面内切换：{' / '.join(pkg_info.webui_tier_names(want_all=full))}")
    if not full:
        if not env_setup.path_is_ascii():
            print("  （本包路径含非英文字符，版面 VLM 无法加载，故只开放这两档；")
            print("    移到纯英文路径后即可解锁 standard / advanced）")
        else:
            print("  （本机只装了 ONNX 小模型；菜单 [5] 可补下版面 VLM，")
            print("    之后就能在界面里选 standard / advanced）")
    print(LINE)
    print()
    run_mineru(
        [
            "mineru-kit",
            "webui",
            "--server-name",
            "127.0.0.1",
            "--server-port",
            str(port),
            "--output-dir",
            str(OUTPUT_DIR),
            # 参数名与取值都随上游变过（4.0.x: --api-server-tier standard；
            # 4.1.x: --tier advanced），由 pkg_info 现探，探不到就不传。
            *pkg_info.webui_tier_args(want_all=full),
        ]
    )
    pause()


# --------------------------------------------------------------------------
# [2] 解析向导
# --------------------------------------------------------------------------
def action_parse(argv: list[str] | None = None) -> None:
    print()
    print("  支持格式：PDF、png/jpg 等图片；Word/PPT/Excel、WPS、")
    print("            Pages/Numbers/Keynote、RTF、ODT/ODS/ODP、EPUB、")
    print("            OFD、HTML、MHTML、CSV、TeX 源码")
    print("  非 PDF/图片的文档按 flash 档解析（快、不占显存），不用选档位。")
    print("  可以直接把文件从资源管理器拖进本窗口，或粘贴完整路径；")
    print("  多个文件/整个文件夹用空格分隔。")
    print()

    if argv:
        raw = " ".join(argv)
        print(f"  已接收参数：{raw}")
    else:
        raw = ask("  请输入文件或文件夹路径：")

    if not raw.strip():
        print("  [取消] 没有输入路径。")
        pause()
        return

    inputs: list[Path] = []
    for token in raw.replace('"', " ").replace("'", " ").split():
        path = Path(strip_quotes(token)).expanduser()
        if not path.exists():
            print(f"  [警告] 路径不存在，已跳过：{path}")
            continue
        inputs.append(path)
    if not inputs:
        print("  [取消] 没有有效路径。")
        pause()
        return

    natives = [p for p in inputs if pkg_info.is_native_document(p)]
    native_only = len(natives) == len(inputs)

    print()
    tier: str | None = None
    if native_only:
        # 上游规定：原生文档固定走 flash；单文件若显式传 --tier basic 之类会被直接拒绝
        print("  原生文档（Word/PPT/Excel/WPS/iWork/EPUB 等）：固定按 flash 档解析，")
        print("  不需要选档位（单文件若显式传 --tier 会被上游拒绝）。")
        if not pkg_info.deps_ready() or not models_ready_for("basic"):
            print()
            print("  解析组件还没齐，先补齐再继续（flash 只需小模型与依赖）。")
            if not bootstrap.ensure_ready(tier="basic", argv=["--tier", "basic"], ask_if_missing=False):
                print()
                print("  [失败] 组件未能补齐，请检查网络后重试；")
                print("         或改用菜单 [5] 手动补齐。")
                pause()
                return
    else:
        tier = ask_tier(default=remembered_tier())
        pkg_info.write_tier_choice(tier)
        tier = resolve_tier(tier, where="本向导")
        if natives:
            print()
            print("  提示：其中的原生文档（Word/PPT 等）会自动按 flash 档解析，")
            print("        所选档位只作用于 PDF / 图片。")

    print()
    print("  输出格式：")
    print("    [1] markdown     单文件 .md。图片以 base64 内联在正文里（默认）")
    print("                     体积大，适合只取文字、或整篇丢给 AI 读")
    print("    [2] zip          推荐。得到 markdown.md + images/ 图片文件，")
    print("                     正文用 images/xxx.webp 相对路径引用，便于存档")
    print("    [3] middle_json  结构化 JSON，不含图片，适合二次开发")
    # 序号与名称都接受，避免习惯直接敲 markdown / zip 的人被静默改成默认值
    fmt_raw = ask("  请选择 [1/2/3]（回车=1）：", "1")
    fmt = {"1": "markdown", "2": "zip", "3": "middle_json"}.get(fmt_raw, fmt_raw)
    if fmt not in ("markdown", "middle_json", "zip"):
        fmt = "markdown"

    tier_args = ["--tier", tier] if tier else []
    args = ["mineru-kit", "parse", *[str(p) for p in inputs], "-o", str(OUTPUT_DIR), *tier_args, "-f", fmt]
    print()
    print(f"  输出目录：{OUTPUT_DIR}")
    tier_note = f" --tier {tier}" if tier else ""
    print(f"  执行：mineru-kit parse ...{tier_note} -f {fmt}")
    code = run_mineru(args)
    if code == 0:
        print()
        print(f"  [完成] 结果已写入：{OUTPUT_DIR}")
    else:
        print()
        print(f"  [失败] 退出码 {code}，请查看上方日志（日志目录：{DATA_DIR / 'logs'}）")
    pause()


# --------------------------------------------------------------------------
# [3] 交互式命令行
# --------------------------------------------------------------------------
def action_shell() -> None:
    print()
    print("  已进入 MinerU 命令行（PATH 里已有 mineru / mineru-kit 等命令）。")
    print("  常用示例：")
    print("    mineru-kit parse 文档.pdf -o D:\\out\\文档.md --tier standard")
    print("    mineru-kit models verify --tier standard")
    print("    mineru-kit --help")
    print("  输入 exit 返回菜单。")
    print()
    env = env_setup.build_env()
    comspec = env.get("COMSPEC") or r"C:\Windows\System32\cmd.exe"
    try:
        subprocess.call([comspec, "/k"], env=env, cwd=str(ROOT))
    except KeyboardInterrupt:
        pass


# --------------------------------------------------------------------------
# [4] 自检
# --------------------------------------------------------------------------
def action_selfcheck() -> None:
    print()
    print(LINE)
    print("  环境自检")
    print(LINE)

    print(f"[1] 便携解释器   : {PYTHON_EXE}")
    print(f"                  存在={PYTHON_EXE.is_file()}  版本={sys.version.split()[0]}")

    try:
        ver = importlib.metadata.version("mineru")
        print(f"[2] mineru 版本   : {ver}")
    except Exception as exc:  # noqa: BLE001
        print(f"[2] mineru 版本   : 读取失败 ({exc})")

    print("[3] 关键依赖      :")
    for mod, label in REQUIRED_MODULES:
        try:
            __import__(mod)
            state = "OK"
        except Exception as exc:  # noqa: BLE001
            state = f"失败 ({type(exc).__name__}: {exc})"
        print(f"      {label:<18} {mod:<18} {state}")
    # 4.5 起 WebUI 是独立分发包（mineru[webui]），不在上面的核心模块里：
    # 只装 mineru==X 时 gradio 这一行仍是 OK，但菜单 [1] 启动会报缺 mineru-webui。
    if pkg_info.webui_is_extra():
        webui_issues = pkg_info.webui_problems()
        webui_state = "OK" if not webui_issues else "失败"
        print(f"      {'网页界面扩展':<18} {'mineru-webui':<18} {webui_state}")
        for issue in webui_issues:
            print(f"          -> {issue}")

    print("[4] 模型          :")
    for label, (ok, base, lack) in (
        ("小模型 (basic 档)  ", small_model_state()),
        ("版面 VLM (standard)", vlm_model_state()),
    ):
        print(f"      {label}: {'就绪' if ok else '缺失'}  {base}")
        if ok:
            continue
        if not base.is_dir():
            print("          尚未下载（菜单 [5] 可下载）")
            continue
        for name in lack[:5]:
            print(f"          缺少 {name}")
        if len(lack) > 5:
            print(f"          … 共缺 {len(lack)} 项")
    print(f"      模型总体积        : {human(dir_size(MODELS_DIR))}")

    print("[5] 路径隔离      :")
    for key in ("MINERU_HOME", "TEMP", "APPDATA", "LOCALAPPDATA", "HF_HOME", "MODELSCOPE_CACHE"):
        value = os.environ.get(key, "(未设置)")
        inside = "包内 OK" if value != "(未设置)" and value.lower().startswith(str(ROOT).lower()) else "包外 !"
        print(f"      {key:<16} = {value}   [{inside}]")

    print("[6] 路径字符集    :")
    if env_setup.path_is_ascii():
        print(f"      纯 ASCII        : 是  -> standard 档可用")
    else:
        print(f"      纯 ASCII        : 否  -> 版面 VLM 不可用（只能 basic 档）")
        print(f"      {env_setup.vlm_path_blocker()}")

    print("[7] 硬件与加速    :")
    print(f"      CPU 逻辑核数      : {os.cpu_count()}")
    print(f"      MINERU_DEVICE_MODE: {os.environ.get('MINERU_DEVICE_MODE', '(未设置 → 自动)')}")
    devices = vulkan_devices()
    if devices:
        print("      版面 VLM 加速后端  : Vulkan（会自动挑选显卡，无需配置）")
        for dev in devices:
            print(f"          {dev}")
    else:
        print("      版面 VLM 加速后端  : 未检测到可用 Vulkan 设备")
        print("          -> 自动回落到 CPU，功能不受影响，只是慢一些")
    try:
        import onnxruntime

        providers = onnxruntime.get_available_providers()
        print(f"      ONNX 可用后端     : {providers}")
        if not any(tag in p for p in providers for tag in ("CUDA", "TensorRT", "Dml", "OpenVINO")):
            print("          -> 版面分析/OCR/公式识别固定跑 CPU（本包设计如此）")
    except Exception as exc:  # noqa: BLE001
        print(f"      ONNX 后端探测失败 : {exc}")

    print("[8] WebUI 档位参数:")
    tier_flag = pkg_info.upstream_webui_tier_flag()
    if tier_flag is None:
        print("      识别失败        : 上游换了参数名，启动器将不传该参数（退回上游默认）")
    else:
        full_args = " ".join(pkg_info.webui_tier_args(want_all=True)) or "(不传)"
        basic_args = " ".join(pkg_info.webui_tier_args(want_all=False)) or "(不传)"
        print(f"      上限参数        : {tier_flag}")
        print(f"      模型装齐时      : {full_args}"
              f"  -> 界面 {' / '.join(pkg_info.webui_tier_names(want_all=True))}")
        print(f"      只有小模型时    : {basic_args}"
              f"  -> 界面 {' / '.join(pkg_info.webui_tier_names(want_all=False))}")

    print()
    print("[9] 用 MinerU 官方命令复核模型状态：")
    run_mineru(["mineru-kit", "models", "verify", "--tier", "standard"])

    print()
    print(LINE)
    print("  自检结束")
    print(LINE)
    pause()


# --------------------------------------------------------------------------
# [5] 下载模型
# --------------------------------------------------------------------------
def action_download_models() -> None:
    print()
    print("  检查依赖与模型，缺失的部分自动补齐。")
    print("  依赖走清华 PyPI 镜像；模型走 ModelScope（与 MinerU 官方一致）。")
    print("  basic 档需要 ONNX 小模型（约 860 MB）；")
    print("  standard 档还需要版面 VLM（约 1.24 GB）。")
    print()
    tier = ask_tier(default=remembered_tier())
    pkg_info.write_tier_choice(tier)

    dep_issues = pkg_info.deps_problems()
    if dep_issues:
        print()
        print("  依赖尚不完整：")
        for issue in dep_issues:
            print("      " + issue)
        if not bootstrap.install_deps():
            print("\n  [失败] 依赖未装全，请检查网络后重试。")
            pause()
            return
    if not models_ready_for(tier):
        if not bootstrap.install_models(tier):
            print("\n  [失败] 模型未下载完整，请检查网络后重试。")
            pause()
            return
    print()
    print("  [完成] 组件已就绪。")
    pause()


# --------------------------------------------------------------------------
# [6] 升级 MinerU
# --------------------------------------------------------------------------
def action_upgrade() -> None:
    print()
    print(LINE)
    print("  升级 MinerU")
    print(LINE)
    print("  只替换包内的上游程序文件（几十 MB）。模型权重、output 里的结果、")
    print("  档位设置都不受影响；升级后会自动同步自写层的版本号与依赖锁定表。")
    print()

    current = bootstrap.current_version() or "(读不到)"
    print(f"  当前版本 : {current}")
    print("  正在查询可安装的版本…")
    latest, versions = bootstrap.available_versions()
    if latest is None:
        print("  [失败] 查不到版本列表（多半是网络问题）。稍后可重试，或手动执行：")
        print(f'      "{PYTHON_EXE}" -m pip install --upgrade "mineru[webui]==<版本>"')
        print("      -i https://mirrors.aliyun.com/pypi/simple")
        pause()
        return
    print(f"  最新版本 : {latest}")
    if versions:
        shown = "、".join(versions[:12])
        print("  可选版本 : " + shown + ("…" if len(versions) > 12 else ""))
    print()

    raw = ask(f"  目标版本（回车={latest}；q=取消）：", latest)
    target = raw.strip().lstrip("vV")
    if target.lower() in ("q", "quit", "exit"):
        print("  [取消] 未做任何改动。")
        pause()
        return
    if not bootstrap.is_version_like(target):
        print(f"  [取消] 这不像版本号：{target}")
        pause()
        return
    if target == bootstrap.current_version():
        print(f"  当前已经是 {target}，无需升级。")
        pause()
        return
    if versions and target not in versions:
        print(f"  [警告] 版本列表里没有 {target}，可能是拼错了。")
        if ask("  仍要继续？(y/N)：", "n").lower() not in ("y", "yes"):
            print("  [取消] 未做任何改动。")
            pause()
            return
    if ask(f"  确认升级到 {target}？(y/N)：", "n").lower() not in ("y", "yes"):
        print("  [取消] 未做任何改动。")
        pause()
        return

    print()
    print("  需要联网（pip 走国内镜像）。升级期间请勿关闭本窗口。")
    if not bootstrap.upgrade_mineru(target):
        print()
        print("  [失败] 升级未完成，环境仍是原来的版本。请检查网络后重试；")
        print("         若提示权限不足或被占用，请先关掉其他正在运行的 MinerU 窗口。")
        pause()
        return

    print()
    print(LINE)
    print("  升级完成，开始复核")
    print(LINE)

    print("[1] 冒烟测试：逐个导入命令入口（首次可能要十几秒）…")
    ok, notes = bootstrap.smoke_test()
    for note in notes:
        print("      " + note)
    if not ok:
        print()
        print("  [警告] 冒烟测试未通过 —— 新版可能改了模块结构，或依赖没装全。")
        print("         回退办法：菜单 [6] 里再装回旧版本，或执行")
        print(f'                   "{PYTHON_EXE}" -m pip install "mineru[webui]=={current}"')
        if current not in ("(读不到)", "(未安装)") and ask(
            f"         现在就自动回退到 {current}？(y/N)：", "n"
        ).lower() in ("y", "yes"):
            if bootstrap.upgrade_mineru(current):
                print("         [完成] 已回退到 " + current)
            else:
                print("         [失败] 回退未成功，请手动处理。")
        pause()
        return

    print("[2] 同步自写层（版本号 + 依赖锁定表）")
    for note in bootstrap.sync_self_layer(target):
        print("      " + note)

    print("[3] 校验模型清单是否跟上新版")
    same, issues = bootstrap.check_model_catalog()
    for note in issues:
        print("      " + note)
    if not same:
        print()
        print("  [注意] 新版需要的模型还没下全，或旧版目录已不适用。")
        print("         菜单 [5] 选 standard 会自动补齐；旧目录确认不用后可手动删除。")

    print()
    print(LINE)
    print(f"  已升级到 mineru {bootstrap.current_version()}")
    print("  建议接着跑一次菜单 [4] 环境自检，确认依赖与模型都正常。")
    print(LINE)
    pause()


# --------------------------------------------------------------------------
# 入口
# --------------------------------------------------------------------------
def main() -> int:
    env_setup.apply_env()
    env_setup.apply_safe_stdio()

    # 本进程所有 print 走安全折行：避免「某一行正好占满窗口列数」时控制台
    # 多插一个空行、导致整屏漂一格（详见 uikit 模块头注释）。
    # 窗口 ≥72 列时输出与改造前逐字节相同。
    import uikit

    uikit.install()

    # 窗口标题栏写实际版本（bat 里那行 title 只能是不带版本的纯 ASCII 兜底）。
    set_console_title()

    argv = sys.argv[1:]
    # 首启自举：缺依赖/模型就自动下载（全量包或已补齐时几乎零开销直接放行）。
    # 档位取「使用者上次选过的」；从没选过才在下载前问一次，且只问这一次。
    # 拖文件直接解析（argv 传了路径）时无人交互，不询问，直接用默认/记住的档位：
    # 中文路径下 standard 本来就不可用，此时只下 basic，省掉 1.2 GB。
    headless = bool(argv) and all(not a.startswith("-") for a in argv)
    default_tier = "standard" if env_setup.path_is_ascii() else "basic"

    def _choose() -> str:
        picked = ask_tier(first_run=True, default=default_tier)
        pkg_info.write_tier_choice(picked)
        return picked

    if not bootstrap.ensure_ready(
        tier=default_tier,
        argv=argv,
        tier_chooser=_choose,
        ask_if_missing=not headless,
    ):
        pause("  按回车键退出…")
        return 1

    # 支持「把文件拖到 启动MinerU.bat 上」直接解析
    if headless:
        banner()
        action_parse(argv)
        return 0

    while True:
        os.system("cls")
        banner()
        menu()
        choice = ask("  请选择 [0-6]（回车=1）：", "1")
        os.system("cls")

        if choice in ("1", "webui"):
            banner()
            action_webui()
        elif choice in ("2", "parse"):
            banner()
            action_parse()
        elif choice in ("3", "shell", "cli"):
            banner()
            action_shell()
        elif choice in ("4", "check"):
            action_selfcheck()
        elif choice in ("5", "models", "download"):
            banner()
            action_download_models()
        elif choice in ("6", "upgrade", "update"):
            banner()
            action_upgrade()
        elif choice in ("0", "q", "quit", "exit"):
            print("\n  已退出。\n")
            return 0
        else:
            print(f"\n  [提示] 无效选择：{choice}")
            pause()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n  已中断退出。\n")
        sys.exit(130)
