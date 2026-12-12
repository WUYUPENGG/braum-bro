"""Export a local ZIP with redacted logs, system information and optional screenshots."""

from __future__ import annotations

import os
import platform
import re
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

from . import APP_SLUG, __version__, diagnostics, logupload
from .config import app_home, is_portable

LOG_PRIMARY_MAX = 2 * 1024 * 1024
LOG_TOTAL_MAX = 4 * 1024 * 1024
CRASH_LOG_MAX = 256 * 1024
MAX_SCREENSHOTS = 10
MAX_SCREENSHOT_BYTES = 5 * 1024 * 1024
MAX_SCREENSHOTS_TOTAL = 30 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 60 * 1024 * 1024


def default_filename(now: datetime | None = None) -> str:
    """Use a local timestamp in the archive filename."""
    dt = datetime.now() if now is None else now
    return f"{APP_SLUG}-diagnostics-{dt.strftime('%Y%m%d-%H%M%S')}.zip"


def default_dir() -> Path:
    """Prefer Downloads, then Desktop, then the home directory."""
    try:
        home = Path.home()
    except (OSError, RuntimeError):
        return Path.cwd()
    for name in ("Downloads", "Desktop"):
        candidate = home / name
        try:
            if candidate.is_dir():
                return candidate
        except OSError:
            continue
    return home


def _read_tail_bytes(path: Path, limit: int) -> bytes:
    """Read the last bytes, starting on a full line if possible."""
    if limit <= 0:
        return b""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        if size <= 0:
            return b""
        if size <= limit:
            f.seek(0)
            return f.read(size)
        start = size - limit
        f.seek(start - 1)
        previous = f.read(1)
        data = f.read(limit)
    if previous != b"\n" and b"\n" in data:
        data = data.partition(b"\n")[2]
    return data


def _trim_utf8_head_to_limit(data: bytes, limit: int) -> bytes:
    """Keep recent whole lines and avoid splitting UTF-8 characters."""
    if len(data) <= limit:
        return data
    if limit <= 0:
        return b""
    start = len(data) - limit
    if start > 0 and data[start - 1:start] == b"\n":
        return data[start:]
    tail = data[start:]
    if b"\n" in tail:
        return tail.partition(b"\n")[2]
    text = tail.decode("utf-8", errors="ignore")
    out = text.encode("utf-8")
    return out[-limit:] if len(out) > limit else out


def _redact_text(text: str, settings) -> str:
    """Apply the existing redactor and remove installation-specific identifiers."""
    riot_id = getattr(settings, "riot_id", "") if settings is not None else ""
    out = logupload.redact(text, riot_id or "")
    if settings is not None:
        for attr in ("install_id", "teammate_api_token"):
            secret = getattr(settings, attr, "")
            if isinstance(secret, str) and len(secret) >= 4:
                out = re.sub(re.escape(secret), "<已去掉>", out, flags=re.I)
    return out


def _read_redacted_log(path: Path, limit: int, settings) -> bytes:
    """Read and redact a bounded log excerpt."""
    raw = _read_tail_bytes(path, limit)
    if not raw:
        return b""
    text = raw.decode("utf-8", errors="replace")
    redacted = _redact_text(text, settings)
    encoded = redacted.encode("utf-8")
    return _trim_utf8_head_to_limit(encoded, limit)


def _collect_logs(home: Path, settings, warnings: list[str]) -> list[tuple[str, bytes]]:
    """Collect recent application and crash logs."""
    entries: list[tuple[str, bytes]] = []
    main_used = 0

    primary = home / "aramhex.log"
    if primary.is_file():
        try:
            data = _read_redacted_log(primary, LOG_PRIMARY_MAX, settings)
            if data:
                entries.append(("logs/aramhex.log", data))
                main_used = len(data)
        except OSError as e:
            warnings.append(f"读取日志 aramhex.log 失败，已跳过：{e}")

    older = home / "aramhex.log.1"
    remaining = LOG_TOTAL_MAX - main_used
    if remaining > 0 and older.is_file():
        try:
            data = _read_redacted_log(older, remaining, settings)
            if data:
                entries.append(("logs/aramhex.log.1", data))
        except OSError as e:
            warnings.append(f"读取日志 aramhex.log.1 失败，已跳过：{e}")

    crash = home / "crash.log"
    if crash.is_file():
        try:
            data = _read_redacted_log(crash, CRASH_LOG_MAX, settings)
            if data:
                entries.append(("logs/crash.log", data))
        except OSError as e:
            warnings.append(f"读取崩溃日志 crash.log 失败，已跳过：{e}")

    return entries


def _collect_screenshots(home: Path, warnings: list[str]) -> list[tuple[str, bytes]]:
    """Pick the newest PNG files without creating the screenshot directory."""
    shots_root = home / "screenshots"
    try:
        if not shots_root.is_dir():
            return []
        raw_items = list(shots_root.iterdir())
    except OSError as e:
        warnings.append(f"读取截图目录失败，已跳过：{e}")
        return []

    candidates: list[tuple[int, str, Path, int]] = []
    for item in raw_items:
        if item.suffix.lower() != ".png":
            continue
        try:
            if not item.is_file():
                continue
            st = item.stat()
        except OSError as e:
            warnings.append(f"读取截图信息 {item.name} 失败，已跳过：{e}")
            continue
        candidates.append((st.st_mtime_ns, item.name, item, st.st_size))

    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)

    selected: list[tuple[str, bytes]] = []
    total_bytes = 0
    for _mtime, name, path, size in candidates:
        if len(selected) >= MAX_SCREENSHOTS:
            break
        if size > MAX_SCREENSHOT_BYTES:
            warnings.append(f"截图 {name} 超过 5 MiB 上限，已跳过")
            continue
        if total_bytes + size > MAX_SCREENSHOTS_TOTAL:
            warnings.append(f"截图合计超过 30 MiB 上限，已跳过 {name}")
            continue
        try:
            data = path.read_bytes()
        except OSError as e:
            warnings.append(f"读取截图 {name} 失败，已跳过：{e}")
            continue
        if len(data) > MAX_SCREENSHOT_BYTES:
            warnings.append(f"截图 {name} 超过 5 MiB 上限，已跳过")
            continue
        if total_bytes + len(data) > MAX_SCREENSHOTS_TOTAL:
            warnings.append(f"截图合计超过 30 MiB 上限，已跳过 {name}")
            continue
        selected.append((f"screenshots/{name}", data))
        total_bytes += len(data)

    return selected


def _build_system_text(settings, now: datetime) -> str:
    """Describe the runtime using a fixed list of fields."""
    win_rel = diagnostics.windows_release()
    if win_rel:
        os_desc = f"Windows {win_rel}"
    else:
        os_desc = f"{platform.system()} {platform.release()}".strip() or "unknown"
    arch = platform.machine() or "unknown"

    cpu = diagnostics.cpu_name()
    cores = os.cpu_count()
    hybrid = diagnostics.core_classes() or "unknown"

    sys_mem = diagnostics._system_memory()
    sys_mem_txt = f"可用 {sys_mem[0]} MB / 总计 {sys_mem[1]} MB" if sys_mem else "unknown"
    proc_mem = diagnostics._process_memory()
    proc_mem_txt = (
        f"{proc_mem[0]} MB（峰值 {proc_mem[1]} MB，私有 {proc_mem[2]} MB）"
        if proc_mem
        else "unknown"
    )

    mode_txt = "便携版" if is_portable() else "安装版"
    if getattr(settings, "debug_mode", False):
        mode_txt += "（调试模式）"

    lang = getattr(settings, "game_lang", "unknown") if settings is not None else "unknown"
    speed = getattr(settings, "speed", "unknown") if settings is not None else "unknown"
    scan_ms = getattr(settings, "scan_interval_ms", "unknown") if settings is not None else "unknown"
    idle_ms = getattr(settings, "idle_scan_ms", "unknown") if settings is not None else "unknown"
    boot_s = getattr(settings, "bootstrap_interval_s", "unknown") if settings is not None else "unknown"
    low_power = "开启" if getattr(settings, "low_power_mode", False) else "关闭"
    theme_mode = getattr(settings, "theme_mode", "unknown") if settings is not None else "unknown"
    frame_style = getattr(settings, "frame_style", "unknown") if settings is not None else "unknown"
    data_band = (getattr(settings, "data_band", "") or "全体") if settings is not None else "全体"
    overlay_scale = getattr(settings, "overlay_scale", 1.0) if settings is not None else 1.0
    overlay_opacity = getattr(settings, "overlay_opacity", 85) if settings is not None else 85

    lines = [
        f"导出时间: {now.strftime('%Y-%m-%d %H:%M:%S')}",
        f"软件版本: {__version__}",
        f"运行模式: {mode_txt}",
        f"操作系统: {os_desc} ({arch})",
        f"Python 版本: {platform.python_version()}",
        f"处理器: {cpu}",
        f"逻辑核数: {cores if cores is not None else 'unknown'}",
        f"大小核: {hybrid}",
        f"系统内存: {sys_mem_txt}",
        f"本程序内存: {proc_mem_txt}",
        f"运行概况: {diagnostics.resource_summary()}",
        f"识别语言: {lang}",
        f"识别速度: {speed}",
        f"标题扫描间隔: {scan_ms} ms",
        f"空闲扫描间隔: {idle_ms} ms",
        f"启动扫描间隔: {boot_s} s",
        f"低配省电模式: {low_power}",
        f"外观主题: {theme_mode}",
        f"选取框风格: {frame_style}",
        f"参考分段: {data_band}",
        f"浮窗缩放: {overlay_scale}",
        f"浮窗不透明度: {overlay_opacity}%",
    ]
    return "\n".join(lines) + "\n"


def _build_readme_text(
    now: datetime,
    log_names: list[str],
    shot_names: list[str],
    include_screenshots: bool,
    warnings: list[str],
) -> str:
    """Describe the contents and how to report an issue."""
    lines = [
        f"{APP_SLUG} 诊断包说明",
        "==================",
        f"导出时间：{now.strftime('%Y-%m-%d %H:%M:%S')}",
        f"{APP_SLUG} 版本：{__version__}",
        "",
        "【重要声明】",
        "- 本诊断包只保存在你的本机，不会自动上传到任何服务器。",
        "- 本包不包含设置文件（config.json），也不包含任何本机匿名编号。",
        "- 全部文本日志在打包前已自动脱敏，去除了游戏账号名（名字#编号）、电脑用户名和计算机名。",
        "- 如包含截图，截图画面中可能仍含有游戏内玩家昵称或聊天信息，发送前请自行检查并遮挡敏感内容。",
        "",
        "【本次包含的内容】",
        "- README.txt：本说明文件",
        "- system.txt：软件版本、操作系统、处理器、内存、识别语言与速度等系统信息（不含账号）",
    ]

    if log_names:
        for name in log_names:
            lines.append(f"- {name}：已脱敏的运行/崩溃日志")
    else:
        lines.append("- 日志文件：本次未找到可用日志文件，已跳过")

    if not include_screenshots:
        lines.append("- 自动截图：导出时未勾选包含截图，未打包")
    elif shot_names:
        lines.append(f"- screenshots/*.png：共 {len(shot_names)} 张最近自动截图")
    else:
        lines.append("- 自动截图：未找到自动截图文件，已跳过")

    if warnings:
        lines.append("")
        lines.append("【打包提示】")
        for w in warnings:
            lines.append(f"- {logupload.redact(w)}")

    lines.extend([
        "",
        "【如何反馈 Bug】",
        "可将反馈摘要粘贴到官网「补充说明」，也可在支持「助手日志包」的页面手动选择此 ZIP。提交前请检查日志和截图中的个人信息。",
        "",
    ])
    return "\n".join(lines)


def _atomic_write_zip(dest: Path, entries: list[tuple[str, bytes]], now: datetime) -> None:
    """Write beside the destination and atomically replace it."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    zip_time = (
        max(1980, now.year),
        now.month,
        now.day,
        now.hour,
        now.minute,
        now.second,
    )
    temp_path: Path | None = None
    try:
        fd, raw_name = tempfile.mkstemp(
            dir=dest.parent,
            prefix=dest.name + ".",
            suffix=".tmp",
        )
        os.close(fd)
        temp_path = Path(raw_name)
        with zipfile.ZipFile(temp_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname, payload in entries:
                info = zipfile.ZipInfo(filename=arcname, date_time=zip_time)
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, payload)
        for attempt in range(4):
            try:
                os.replace(temp_path, dest)
                temp_path = None
                return
            except PermissionError:
                if sys.platform != "win32" or attempt == 3:
                    raise
                time.sleep(0.02 * (attempt + 1))
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


def build(
    dest: str | os.PathLike[str],
    settings,
    *,
    home: str | os.PathLike[str] | None = None,
    include_screenshots: bool = True,
    now: datetime | None = None,
) -> dict:
    """Build the local archive and return its metadata and a short report."""
    dt = datetime.now() if now is None else now
    dest_path = Path(dest)
    home_path = Path(home) if home is not None else app_home()
    warnings: list[str] = []

    system_bytes = _build_system_text(settings, dt).encode("utf-8")
    log_entries = _collect_logs(home_path, settings, warnings)
    shot_entries = _collect_screenshots(home_path, warnings) if include_screenshots else []

    dropped_shots = 0
    while True:
        readme_bytes = _build_readme_text(
            dt,
            [name for name, _ in log_entries],
            [name for name, _ in shot_entries],
            include_screenshots,
            warnings,
        ).encode("utf-8")
        total = (
            len(readme_bytes)
            + len(system_bytes)
            + sum(len(data) for _, data in log_entries)
            + sum(len(data) for _, data in shot_entries)
        )
        if total <= MAX_UNCOMPRESSED_BYTES:
            break
        if shot_entries:
            shot_entries.pop()
            dropped_shots += 1
            continue
        break

    if dropped_shots:
        warnings.append(f"诊断包总大小超过 60 MiB 上限，已移除 {dropped_shots} 张较早的截图")

    readme_bytes = _build_readme_text(
        dt,
        [name for name, _ in log_entries],
        [name for name, _ in shot_entries],
        include_screenshots,
        warnings,
    ).encode("utf-8")
    total = (
        len(readme_bytes)
        + len(system_bytes)
        + sum(len(data) for _, data in log_entries)
        + sum(len(data) for _, data in shot_entries)
    )
    if total > MAX_UNCOMPRESSED_BYTES and log_entries:
        trimmed_logs = False
        while total > MAX_UNCOMPRESSED_BYTES and log_entries:
            overflow = total - MAX_UNCOMPRESSED_BYTES
            name, payload = log_entries[-1]
            if len(payload) <= overflow:
                log_entries.pop()
                total -= len(payload)
            else:
                new_payload = _trim_utf8_head_to_limit(payload, len(payload) - overflow)
                total -= len(payload) - len(new_payload)
                if new_payload:
                    log_entries[-1] = (name, new_payload)
                else:
                    log_entries.pop()
            trimmed_logs = True
        if trimmed_logs:
            warnings.append("诊断包总大小超过 60 MiB 上限，已截断部分日志")
        readme_bytes = _build_readme_text(
            dt,
            [name for name, _ in log_entries],
            [name for name, _ in shot_entries],
            include_screenshots,
            warnings,
        ).encode("utf-8")

    entries: list[tuple[str, bytes]] = [
        ("README.txt", readme_bytes),
        ("system.txt", system_bytes),
        *log_entries,
        *shot_entries,
    ]
    _atomic_write_zip(dest_path, entries, dt)

    # Leave room for the reproduction steps in the 2,000-character web form.
    summary = f"{APP_SLUG} {__version__} · {dt:%Y-%m-%d %H:%M:%S} 导出"
    if log_entries:
        name, data = log_entries[0]
        excerpt = _trim_utf8_head_to_limit(data.rstrip(), 1200).decode("utf-8")
        summary += f"\n{name}（最近片段）\n{excerpt}"
    else:
        summary += "\n未找到可用日志"

    return {
        "summary": summary,
        "path": str(dest_path),
        "size": dest_path.stat().st_size,
        "log_files": len(log_entries),
        "screenshots": len(shot_entries),
        "warnings": warnings,
    }
