"""便携包的「资产清单」—— 一个整合包跑起来需要哪些东西、现在齐了没有。

单一真相来源：launcher.py（自检/横幅）与 bootstrap.py（首启自动补齐）都从这里取判断，
避免两边各写一份清单、改了一处忘了另一处。

清单口径与 mineru/model/registry.py 保持一致；模型文件缺一不可，且必须带
上游的完成标记文件（.mineru_complete），否则 MinerU 仍会判定「未就绪」去重下。
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path

from env_setup import MODELS_DIR, PYTHON_DIR, ROOT

# --------------------------------------------------------------------------
# 模型资产
# --------------------------------------------------------------------------
# 上游的模型仓库名与权重文件名会跟着版本变：4.5 把小模型目录从 MinerU-4_models_onnx
# 换成 MinerU-4.5_models_onnx，版面模型从 PP-DocLayoutV2 换成 V4，还多了
# Table/LynxTSR/*、MFR/pp_formulanet_plus_m_lite/*。自写层以前把清单抄死在这里，
# 结果上游一升级，首启下载明明成功、照样被判成「模型未能下载完整」。
#
# 现在改为运行时现读上游自己的两处记录，口径与上游 verify_model_repo 一致
# （文件在 + 字节数相符）：
#   * 小模型（4.5+ 起随包发布清单）：<mineru 包>/model/data/<仓库名>.json，
#     逐项给出「相对路径 + 字节数」，文件落在 data/models/<仓库名>/ 下；
#   * 整仓下载的仓库（如版面 VLM GGUF）：下载完成后仓库根目录的 .mineru_complete，
#     新版为 JSON {"version":1,"files":{相对路径: 字节数}}。
# 两处都读不到时（4.1.x 及更早没有这些清单）才退回下面这份旧常量。
LEGACY_SMALL_MODEL_NAME = "MinerU-4_models_onnx"
LEGACY_VLM_MODEL_NAME = "MinerU2.5-Pro-2605-1.2B-GGUF"

LEGACY_SMALL_MODEL_FILES = (
    "Layout/PP-DocLayoutV2/inference.onnx",
    "MFR/pp_formulanet_plus_m/PP-FormulaNet_plus-M.onnx",
    "OCR/paddleocr/ch_PP-OCRv6_tiny_det_infer.onnx",
    "OCR/paddleocr/ch_PP-OCRv6_small_rec_infer.onnx",
    "OCR/paddleocr/seal_PP-OCRv4_det_infer.onnx",
    "Table/slanet-plus.onnx",
    "Table/unet.onnx",
    "Table/PP-LCNet_x1_0_table_cls.onnx",
)
LEGACY_VLM_MODEL_FILES = (
    "MinerU2.5-Pro-2605-1.2B-Q8_0.gguf",
    "mmproj-MinerU2.5-Pro-2605-1.2B-Q8_0.gguf",
)
COMPLETE_MARKER = ".mineru_complete"

# --------------------------------------------------------------------------
# Python 依赖资产
# --------------------------------------------------------------------------
# 导入名 -> 说明。只列「缺了就跑不起来」的关键项；其余由 pip 依赖解析保证。
REQUIRED_MODULES: tuple[tuple[str, str], ...] = (
    ("mineru", "MinerU 本体"),
    ("onnxruntime", "ONNX 小模型推理"),
    ("mineru_llama_cpp", "llama.cpp 版面 VLM"),
    ("gradio", "网页界面"),
    ("cv2", "图像处理"),
    ("docvortex", "文档解析内核"),
)

MINERU_VERSION = "4.5.8"
LOCK_FILE = ROOT / "requirements.lock.txt"
PYTHON_EXE = PYTHON_DIR / "python.exe"
LLAMA_SERVER = PYTHON_DIR / "Lib" / "site-packages" / "mineru_llama_cpp" / "bin" / "llama-server.exe"


# --------------------------------------------------------------------------
# 体积辅助
# --------------------------------------------------------------------------
def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


# --------------------------------------------------------------------------
# 就绪判断
# --------------------------------------------------------------------------
def missing_files(base: Path, names: tuple[str, ...]) -> list[str]:
    return [n for n in names if not (base / n).is_file()]


def _file_matches(path: Path, size: int) -> bool:
    try:
        return path.is_file() and path.stat().st_size == size
    except OSError:
        return False


def _missing_in_manifest(base: Path, files: dict[str, int]) -> list[str]:
    return [name for name, size in files.items() if not _file_matches(base / name, size)]


def _mineru_model_data_dir() -> Path | None:
    """已安装 mineru 包里随包发布的模型清单目录（<mineru>/model/data）。"""
    try:
        spec = importlib.util.find_spec("mineru")
    except (ImportError, ValueError):
        return None
    origin = getattr(spec, "origin", None)
    if not origin:
        return None
    data_dir = Path(origin).parent / "model" / "data"
    return data_dir if data_dir.is_dir() else None


def release_manifest() -> tuple[str, dict[str, int]] | None:
    """小模型的随包发布清单 -> (仓库名, {相对路径: 字节数})；老版本没有则 None。"""
    data_dir = _mineru_model_data_dir()
    if data_dir is None:
        return None
    for path in sorted(data_dir.glob("*_onnx.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        entries = payload.get("files") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            continue
        files = {
            item["path"]: item["size"]
            for item in entries
            if isinstance(item, dict)
            and isinstance(item.get("path"), str)
            and isinstance(item.get("size"), int)
        }
        if files:
            return path.stem, files
    return None


def _marker_files(directory: Path) -> dict[str, int] | None:
    """读仓库根 .mineru_complete 记录的文件清单（新版 JSON）；读不到返回 None。"""
    try:
        payload = json.loads((directory / COMPLETE_MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    files = payload.get("files") if isinstance(payload, dict) else None
    if not isinstance(files, dict) or not files:
        return None
    return {str(name): size for name, size in files.items() if isinstance(size, int)}


def _legacy_marker(directory: Path) -> bool:
    """4.1.x 留下的旧完成标记：零字节普通文件。"""
    marker = directory / COMPLETE_MARKER
    try:
        return marker.is_file() and marker.stat().st_size == 0
    except OSError:
        return False


def small_model_state() -> tuple[bool, Path, list[str]]:
    """小模型（ONNX）：(就绪?, 目录, 缺少项)。

    优先按上游随包的发布清单判（4.5+）；读不到清单（4.1.x 及更早）才退回旧常量。
    """
    manifest = release_manifest()
    if manifest is not None:
        repo_name, files = manifest
        base = MODELS_DIR / repo_name
        missing = _missing_in_manifest(base, files)
        return not missing, base, missing
    legacy = MODELS_DIR / LEGACY_SMALL_MODEL_NAME
    missing = missing_files(legacy, LEGACY_SMALL_MODEL_FILES)
    return (legacy.is_dir() and not missing), legacy, missing


def vlm_model_state() -> tuple[bool, Path, list[str]]:
    """整仓下载的模型（当前是版面 VLM GGUF）：(就绪?, 目录, 缺少项)。

    不看死目录名：在 data/models/ 里找带完成标记的仓库目录，按标记记录的文件清单
    逐个核对（文件在且字节数一致）。4.1.x 的零字节旧标记仍按旧文件名兼容。
    """
    candidates: list[Path] = []
    if MODELS_DIR.is_dir():
        try:
            candidates = sorted(
                p for p in MODELS_DIR.iterdir() if p.is_dir() and (p / COMPLETE_MARKER).is_file()
            )
        except OSError:
            candidates = []

    best: tuple[Path, list[str]] | None = None
    for directory in candidates:
        files = _marker_files(directory)
        if files is not None:
            missing = _missing_in_manifest(directory, files)
        elif _legacy_marker(directory):
            missing = missing_files(directory, LEGACY_VLM_MODEL_FILES)
        else:
            missing = [f"{COMPLETE_MARKER}（完成标记损坏，读不出文件清单）"]
        if not missing:
            return True, directory, []
        if best is None or len(missing) < len(best[1]):
            best = (directory, missing)
    if best is not None:
        return False, best[0], best[1]
    return False, MODELS_DIR / LEGACY_VLM_MODEL_NAME, list(LEGACY_VLM_MODEL_FILES)


def models_ready() -> tuple[bool, bool]:
    """返回 (小模型就绪, 版面 VLM 就绪)。"""
    return small_model_state()[0], vlm_model_state()[0]


def models_ready_for(tier: str) -> bool:
    """按档位判断是否够用：basic 只要有 ONNX 小模型，standard 两者都要。"""
    small, vlm = models_ready()
    return small if tier == "basic" else (small and vlm)


# --------------------------------------------------------------------------
# 档位偏好（记住使用者选过什么）
# --------------------------------------------------------------------------
# 为什么需要这个文件：
#   「模型齐不齐」与「使用者想用哪一档」是两件事。只想用 basic 的人，常态就是
#   「小模型在、VLM 故意不装」——如果拿「模型不齐」当询问条件，他每次启动都会
#   被问一遍「要不要下 VLM」。所以把偏好单独记下来，询问时机改为
#   「从没选过 + 当前档位真的缺东西」。
#
# 放在 models 目录下（与 VLM 的 .mineru_complete 同一层），随模型一起被整体
# 拷贝/清理；文件极小，只有一行档位名。
TIER_CHOICE_FILE = MODELS_DIR / ".tier_choice"
PARTIAL_MARKER = ".partial"  # 与档位名同文件：basic.partial 表示「借用 basic 跑，缺 VLM」


def _parse_tier_choice(text: str) -> tuple[str | None, bool]:
    """解析标记文件内容 -> (档位, 是否为「容忍缺件」状态)。"""
    lines = [ln.strip().lower() for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return None, False
    raw = lines[0]
    partial = len(lines) > 1 and lines[1] == PARTIAL_MARKER.lstrip(".")
    tier = raw if raw in ("basic", "standard") else None
    return tier, partial


def read_tier_choice() -> tuple[str | None, bool]:
    """读取使用者上次选定的档位。

    返回 ``(tier, partial)``：

    * ``tier`` 为 ``"basic"`` / ``"standard"``；从没选过则为 ``None``。
    * ``partial=True`` 表示上次是「明知缺件也照样用」——例如选了 standard 但
      VLM 没下成，或者选了 basic 后想留个念想。此时重新启动只做静默提示，
      不再反复追问。
    """
    try:
        return _parse_tier_choice(TIER_CHOICE_FILE.read_text(encoding="utf-8"))
    except OSError:
        return None, False


def write_tier_choice(tier: str, *, partial: bool = False) -> None:
    """落盘使用者选定的档位（失败不抛异常，只是下次会重新问一次）。"""
    if tier not in ("basic", "standard"):
        return
    body = tier if not partial else f"{tier}\n{PARTIAL_MARKER}"
    try:
        TIER_CHOICE_FILE.parent.mkdir(parents=True, exist_ok=True)
        TIER_CHOICE_FILE.write_text(body + "\n", encoding="utf-8")
    except OSError:
        pass


def missing_modules() -> list[tuple[str, str]]:
    """返回 [(导入名, 说明), ...]，仅含真正导入不了的。"""
    missing: list[tuple[str, str]] = []
    for mod, label in REQUIRED_MODULES:
        try:
            found = importlib.util.find_spec(mod) is not None
        except (ImportError, ValueError):
            found = False
        if not found:
            missing.append((mod, label))
    return missing


def deps_ready() -> bool:
    return not deps_problems()


def mineru_version() -> str | None:
    try:
        return importlib.metadata.version("mineru")
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------
# 上游 WebUI 扩展：4.5 起 WebUI 拆成独立分发包，只在 mineru[webui] extra 里
# --------------------------------------------------------------------------
# 上游改过一次打包方式：
#   4.1.x 及更早 —— WebUI 代码在 mineru 包内（mineru.kit.gradio），gradio 是核心依赖；
#   4.5.x 起   —— 拆成 mineru-webui==<同版本>，只在 `mineru[webui]` extra 里，
#                 核心包的依赖里已经没有 gradio，且要求 gradio>=6.32,<7。
# 只装 `mineru==X`（不给 extra）时，菜单 [1] 会报
#   请运行 pip install "mineru[webui]==X" 安装 WebUI。
# 判断依据取上游元数据的 Provides-Extra，不记版本号 —— 上游再改一次也不会失效。
def webui_is_extra() -> bool:
    """上游是否把 WebUI 拆成了独立分发包。"""
    try:
        extras = importlib.metadata.metadata("mineru").get_all("Provides-Extra") or ()
    except Exception:  # noqa: BLE001
        return False
    return "webui" in [str(e).strip().lower() for e in extras]


def webui_install_spec() -> str:
    """把 WebUI 装齐要用的 pip 规格（带 extra）。"""
    return f"mineru[webui]=={mineru_version() or MINERU_VERSION}"


def _gradio_requirement() -> str | None:
    """mineru-webui 元数据里对 gradio 的版本约束（形如 ``<7,>=6.32``）。"""
    try:
        reqs = importlib.metadata.requires("mineru-webui") or ()
    except Exception:  # noqa: BLE001
        return None
    try:
        from packaging.requirements import Requirement
    except Exception:  # noqa: BLE001
        return None
    for raw in reqs:
        try:
            req = Requirement(raw)
        except Exception:  # noqa: BLE001
            continue
        if req.name.lower() != "gradio":
            continue
        if req.marker is not None:
            try:
                if not req.marker.evaluate():
                    continue
            except Exception:  # noqa: BLE001
                pass
        return str(req.specifier) or None
    return None


def webui_problems() -> list[str]:
    """WebUI 跑不起来的原因清单；空列表 = 可用。老布局（WebUI 在核心包里）直接返回空。"""
    if not webui_is_extra():
        return []
    problems: list[str] = []
    core = mineru_version()
    try:
        webui_ver = importlib.metadata.version("mineru-webui")
    except Exception:  # noqa: BLE001
        webui_ver = None
    if webui_ver is None or importlib.util.find_spec("mineru_webui") is None:
        problems.append(f'未安装 mineru-webui（补装：pip install "{webui_install_spec()}"）')
        return problems
    if core and webui_ver != core:
        problems.append(f"mineru-webui {webui_ver} 与 mineru {core} 版本不一致")
    try:
        gradio_ver = importlib.metadata.version("gradio")
    except Exception:  # noqa: BLE001
        problems.append("未安装 gradio")
        return problems
    if not gradio_ver:
        # 升级 gradio 时 pip 偶尔留下一个空的旧 dist-info，导致读不到版本号；
        # 上游那行 `version("gradio") not in SpecifierSet(...)` 会因此报错。
        problems.append("gradio 安装不完整（读不到版本号）")
        return problems
    spec = _gradio_requirement()
    if spec:
        try:
            from packaging.specifiers import SpecifierSet

            if not SpecifierSet(spec).contains(gradio_ver, prereleases=True):
                problems.append(f"gradio {gradio_ver} 不满足 mineru-webui 要求的 {spec}")
        except Exception:  # noqa: BLE001
            pass
    return problems


def deps_problems() -> list[str]:
    """依赖层的全部问题（核心模块 + WebUI 扩展），空列表 = 齐了。"""
    problems = [f"缺少 {label}（{mod}）" for mod, label in missing_modules()]
    problems += [f"WebUI 扩展：{p}" for p in webui_problems()]
    return problems


# --------------------------------------------------------------------------
# 输入格式：哪些文档只能走 flash 档
# --------------------------------------------------------------------------
# 上游把输入分成两类：
#   * PDF / 图片 —— 可调档（flash / basic / standard / advanced 都行）；
#   * 原生文档（Office、WPS、iWork、RTF、ODF、EPUB、OFD、HTML、MHTML、CSV、TeX）——
#     本地固定走 flash 档。单文件解析时若还显式传 --tier basic 之类，上游直接报
#     `Tier 'basic' is only supported for PDF and image files; 'docx' files use tier 'flash'.`
# 所以解析向导要先认出这类输入：是它就不要再问档位，也不要传 --tier。
# 清单不写死：跑的时候问上游 mineru.filetypes（4.5.8 叫 FLASH_ONLY_PARSE_EXTENSIONS），
# 探不到（模块改结构 / 还没装好）才退回下面这份常量。
FLASH_ONLY_SUFFIXES_FALLBACK = frozenset({
    ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".rtf",
    ".odt", ".ods", ".odp", ".wps", ".et", ".dps",
    ".pages", ".numbers", ".key", ".tex", ".latex",
    ".epub", ".ofd", ".html", ".htm", ".shtml", ".mhtml", ".mht", ".csv", ".tsv",
})
IWORK_SUFFIXES: tuple[str, ...] = (".pages", ".numbers", ".key")


def flash_only_suffixes() -> frozenset[str]:
    """「只能走 flash 档」的输入扩展名集合（带点、小写）。"""
    try:
        from mineru.filetypes import FLASH_ONLY_PARSE_EXTENSIONS

        found = frozenset(f".{str(ext).lower().lstrip('.')}" for ext in FLASH_ONLY_PARSE_EXTENSIONS)
        if found:
            return found
    except Exception:  # noqa: BLE001
        pass
    return FLASH_ONLY_SUFFIXES_FALLBACK


def is_native_document(path: Path) -> bool:
    """这个输入是不是「原生文档」（只能走 flash 档、不能显式传质量档）。

    目录按批量处理（目录里的原生文档由上游自己切 flash），不算；但 iWork 单文件
    （.pages / .numbers / .key）在磁盘上是目录包，要按文件看。
    """
    suffix = path.suffix.lower()
    if suffix not in flash_only_suffixes():
        return False
    return path.is_file() or suffix in IWORK_SUFFIXES


# --------------------------------------------------------------------------
# 上游 WebUI 的「档位上限」参数 —— 上游改过名也改过语义，一律运行时现探
# --------------------------------------------------------------------------
TIER_ORDER: tuple[str, ...] = ("flash", "basic", "standard", "advanced")


def upstream_webui_tier_flag() -> str | None:
    """上游 WebUI 里「档位上限」那个命令行选项的名字；探不到返回 None。

    上游改过一次名：4.0.x 是 ``--api-server-tier``，4.1.x 起是 ``--tier``。
    与其记版本号（记了也会忘了更新），不如直接看 webui 命令声明的 typer 参数。
    """
    try:
        import inspect

        from mineru.kit.commands import webui as upstream_webui
    except Exception:  # noqa: BLE001
        return None
    try:
        parameters = inspect.signature(upstream_webui.webui_cmd).parameters
    except (AttributeError, TypeError, ValueError):
        return None
    for name, param in parameters.items():
        decls = getattr(param.default, "param_decls", None) or ()
        flags = [d for d in decls if isinstance(d, str) and d.startswith("--")]
        if "--api-server-tier" in flags:
            return "--api-server-tier"
        if name == "tier" and "--tier" in flags:
            return "--tier"
    return None


def upstream_ceiling_for(tiers: tuple[str, ...]) -> str | None:
    """反查：想让界面出现且仅出现 ``tiers`` 这几档，上限该设成哪个值。

    同一件事两版不一样：
      4.0.x  standard -> flash/basic/standard/advanced（那时没有独立的 advanced 上限）
      4.1.x  advanced -> flash/basic/standard/advanced（standard 只放到 standard）
    所以「全开」到底传 standard 还是 advanced，只能按上游映射表反查，不能写死。
    """
    try:
        from mineru.types import TIERS_BY_SERVER_TIER
    except Exception:  # noqa: BLE001
        return None
    wanted = tuple(tiers)
    for ceiling, covered in TIERS_BY_SERVER_TIER.items():
        if tuple(covered) == wanted:
            return ceiling
    return None


def webui_tier_names(*, want_all: bool) -> tuple[str, ...]:
    """界面里预计会出现的档位名（只给文案用）；探不到就按四档/两档兜底。"""
    ceiling = upstream_ceiling_for(TIER_ORDER if want_all else TIER_ORDER[:2])
    if ceiling is not None:
        try:
            from mineru.types import TIERS_BY_SERVER_TIER

            covered = TIERS_BY_SERVER_TIER.get(ceiling)
            if covered:
                return tuple(covered)
        except Exception:  # noqa: BLE001
            pass
    return TIER_ORDER if want_all else TIER_ORDER[:2]


def webui_tier_args(*, want_all: bool) -> list[str]:
    """拼出 WebUI 的档位上限参数；有一环拿不准就返回空列表，交给上游默认值。"""
    flag = upstream_webui_tier_flag()
    if flag is None:
        return []
    ceiling = upstream_ceiling_for(TIER_ORDER if want_all else TIER_ORDER[:2])
    if ceiling is None:
        return []
    return [flag, ceiling]


def everything_ready() -> bool:
    return deps_ready() and models_ready_for("standard")


def status_line() -> str:
    """一行摘要，给横幅用。"""
    if everything_ready():
        return "完整（依赖 + 全部模型就绪）"
    bits: list[str] = []
    missing = missing_modules()
    if missing:
        bits.append(f"缺依赖 {len(missing)} 个（{missing[0][0]} 等）")
    if webui_problems():
        bits.append("缺网页界面扩展（mineru-webui）")
    small, vlm = models_ready()
    if not small:
        bits.append("缺 ONNX 小模型")
    elif not vlm:
        bits.append("缺版面 VLM")
    return "需补齐：" + "，".join(bits) if bits else "完整"
