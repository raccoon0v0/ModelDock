"""Portable model registry and native llama.cpp process management.

ModelDock v1.1 no longer calls personal PowerShell scripts.  Each configured
model is described by ordinary paths and launch options in a per-user JSON
file, and is started directly with ``llama-server``.  This keeps the packaged
application usable on other Windows machines and in folders other than D:\\.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import psutil

APP_VERSION = "1.1.0"
SCHEMA_VERSION = 2
LOG_ROTATE_BYTES = 8 * 1024 * 1024

# Each preset gives a newly added model a distinct, calm accent in the UI.
_ACCENTS: tuple[dict[str, Any], ...] = (
    {"accent": "#2DD4BF", "accent_hover": "#5EEAD4", "accent_pressed": "#14B8A6", "badge_gradient": ("#34D399", "#0D9488")},
    {"accent": "#F6BC57", "accent_hover": "#FFD080", "accent_pressed": "#E2A43C", "badge_gradient": ("#FBBF24", "#F97316")},
    {"accent": "#72B8FF", "accent_hover": "#9BD1FF", "accent_pressed": "#4C99EC", "badge_gradient": ("#60A5FA", "#6366F1")},
    {"accent": "#F49ED1", "accent_hover": "#FFBDDE", "accent_pressed": "#DD76B6", "badge_gradient": ("#F472B6", "#A855F7")},
)


def runtime_root() -> Path:
    """Return the source/resource directory in both source and frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def default_data_dir() -> Path:
    """Choose a writable data directory that travels with the app when possible.

    Priority: explicit environment override → ``data`` beside the packaged exe
    (if writable) → ``%LOCALAPPDATA%/ModelDock``.  Source runs keep their data
    under the project directory.  No machine-specific path is hard-coded.
    """
    override = os.environ.get("MODELDOCK_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        beside = Path(sys.executable).resolve().parent / "data"
        try:
            beside.mkdir(parents=True, exist_ok=True)
            probe = beside / f".write-test-{os.getpid()}"
            probe.write_text("ok", encoding="ascii")
            probe.unlink()
            return beside
        except OSError:
            pass
        local = os.environ.get("LOCALAPPDATA")
        if local:
            return Path(local) / "ModelDock"
        return Path.home() / ".modeldock"
    return runtime_root() / "data"


def _expand_path(value: str | Path) -> Path:
    text = os.path.expandvars(str(value).strip())
    if text.startswith("~"):
        text = os.path.expanduser(text)
    return Path(text).expanduser()


def infer_quantization(model_name: str) -> str:
    """Extract a human-friendly quantization label from a GGUF filename."""
    upper = model_name.upper()
    patterns = (
        r"UD-(?:I?Q\d(?:_[A-Z0-9]+)*)",
        r"(?:I?Q\d(?:_[A-Z0-9]+)+)",
        r"Q\d_K",
        r"BF16|FP16|F16|F32|Q\d",
    )
    for pattern in patterns:
        match = re.search(pattern, upper)
        if match:
            return match.group(0)
    return "GGUF"


def pretty_path_tail(path: Path, parts: int = 2) -> str:
    """Shorten a path for logs without assuming it lies on a particular drive."""
    try:
        tail = path.parts[-parts:]
        return "…\\" + "\\".join(tail) if tail else str(path)
    except Exception:
        return str(path)


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    subtitle: str
    description: str
    badge_top: str
    badge_bottom: str
    accent: str
    accent_hover: str
    accent_pressed: str
    badge_gradient: tuple[str, str]
    port: int
    api_model: str
    executable: Path
    model_path: Path
    mmproj_path: Path | None
    ctx_size: int
    gpu_layers: str
    extra_args: tuple[str, ...]
    base_dir: Path
    startup_timeout: int = 180

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def api_url(self) -> str:
        return f"{self.base_url}/v1"

    @property
    def health_url(self) -> str:
        return f"{self.base_url}/health"

    @property
    def root(self) -> Path:
        return self.base_dir / "servers" / self.id

    @property
    def pid_file(self) -> Path:
        return self.root / "server.pid"

    @property
    def log_file(self) -> Path:
        return self.root / "logs" / "server.err.log"

    @property
    def out_log_file(self) -> Path:
        return self.root / "logs" / "server.out.log"

    @property
    def metrics(self) -> tuple[tuple[str, str], ...]:
        if self.gpu_layers.lower() == "auto":
            infer = "GPU 自动适配"
        elif self.gpu_layers.strip() in {"0"}:
            infer = "仅 CPU 推理"
        else:
            infer = f"GPU {self.gpu_layers.strip()} 层"
        return (
            ("量化格式", infer_quantization(self.model_path.name)),
            ("上下文窗口", f"{self.ctx_size:,} tokens"),
            ("推理配置", infer),
            ("本地端口", str(self.port)),
        )

    @property
    def start_timeout(self) -> int:
        """Compatibility alias used by older callers."""
        return self.startup_timeout

    def command(self) -> list[str]:
        """Build the argv passed directly to llama-server (never via a shell)."""
        command: list[str] = [
            str(self.executable),
            "-m", str(self.model_path),
            "--alias", self.api_model,
            "--host", "127.0.0.1",
            "--port", str(self.port),
            "--ctx-size", str(self.ctx_size),
        ]
        if self.mmproj_path is not None:
            command.extend(["--mmproj", str(self.mmproj_path)])
        if self.gpu_layers.strip():
            command.extend(["--gpu-layers", self.gpu_layers.strip()])
        command.extend(self.extra_args)
        return command

    def validation_errors(self, require_files: bool = True) -> list[str]:
        errors: list[str] = []
        if not self.name.strip():
            errors.append("模型名称不能为空")
        if len(self.name) > 60:
            errors.append("模型名称请控制在 60 个字符以内")
        if not 1024 <= int(self.port) <= 65535:
            errors.append("端口应在 1024–65535 之间")
        if not 256 <= int(self.ctx_size) <= 2_097_152:
            errors.append("上下文长度应在 256–2097152 之间")
        if not re.fullmatch(r"[A-Za-z0-9._:/-]+", self.api_model or ""):
            errors.append("模型别名只能包含字母、数字及 . _ : / -")
        if require_files:
            if not str(self.executable).strip() or not self.executable.is_file():
                errors.append("找不到 llama-server 可执行文件，请检查推理引擎路径")
            if not str(self.model_path).strip() or not self.model_path.is_file():
                errors.append("找不到 GGUF 模型文件，请检查模型路径")
            if self.mmproj_path is not None and not self.mmproj_path.is_file():
                errors.append("找不到视觉投影文件（mmproj），请检查路径或留空")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "subtitle": self.subtitle,
            "description": self.description,
            "badge_top": self.badge_top,
            "badge_bottom": self.badge_bottom,
            "accent": self.accent,
            "accent_hover": self.accent_hover,
            "accent_pressed": self.accent_pressed,
            "badge_gradient": list(self.badge_gradient),
            "port": self.port,
            "api_model": self.api_model,
            "executable": str(self.executable),
            "model_path": str(self.model_path),
            "mmproj_path": str(self.mmproj_path) if self.mmproj_path is not None else None,
            "ctx_size": self.ctx_size,
            "gpu_layers": self.gpu_layers,
            "extra_args": list(self.extra_args),
            "startup_timeout": self.startup_timeout,
        }


@dataclass
class ActionResult:
    ok: bool
    model_id: str
    action: str
    message: str
    output: str = ""
    elapsed: float = 0.0


class ModelRegistry:
    """Read, validate and atomically save a portable model manifest."""

    def __init__(self, config_path: Path | None = None, data_dir: Path | None = None) -> None:
        if config_path is None:
            self.runtime_dir = Path(data_dir) if data_dir is not None else default_data_dir()
            self.config_path = self.runtime_dir / "models.json"
        else:
            self.config_path = Path(config_path)
            self.runtime_dir = Path(data_dir) if data_dir is not None else self.config_path.parent
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.app_name = "ModelDock"
        self.tagline = "本地模型管家"
        self.models: list[ModelSpec] = []
        if self.config_path.is_file():
            self._load()
        else:
            self.save()

    def _load(self) -> None:
        with self.config_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        items = raw.get("models", []) if isinstance(raw, dict) else []
        seen_ports: set[int] = set()
        for index, item in enumerate(items):
            if "executable" not in item:
                raise ValueError("配置是旧版格式，请删除旧配置后通过界面重新添加模型")
            accent = _ACCENTS[index % len(_ACCENTS)]
            gradient = item.get("badge_gradient") or accent["badge_gradient"]
            mmproj = str(item.get("mmproj_path") or "").strip()
            spec = ModelSpec(
                id=str(item["id"]),
                name=str(item["name"]).strip(),
                subtitle=str(item.get("subtitle", "本地 GGUF 模型")),
                description=str(item.get("description", "由本机 llama.cpp 提供服务的 GGUF 模型。")),
                badge_top=str(item.get("badge_top") or _monogram(item["name"])),
                badge_bottom=str(item.get("badge_bottom", "GGUF")),
                accent=str(item.get("accent", accent["accent"])),
                accent_hover=str(item.get("accent_hover", accent["accent_hover"])),
                accent_pressed=str(item.get("accent_pressed", accent["accent_pressed"])),
                badge_gradient=(str(gradient[0]), str(gradient[1])),
                port=int(item["port"]),
                api_model=str(item["api_model"]),
                executable=_expand_path(item["executable"]),
                model_path=_expand_path(item["model_path"]),
                mmproj_path=_expand_path(mmproj) if mmproj else None,
                ctx_size=int(item.get("ctx_size", 8192)),
                gpu_layers=str(item.get("gpu_layers", "auto")),
                extra_args=tuple(str(arg) for arg in item.get("extra_args", [])),
                base_dir=self.runtime_dir,
                startup_timeout=int(item.get("startup_timeout", 180)),
            )
            if spec.id in {m.id for m in self.models}:
                raise ValueError(f"models.json 中存在重复的模型 id：{spec.id}")
            if spec.port in seen_ports:
                raise ValueError(f"端口 {spec.port} 被多个模型重复使用")
            seen_ports.add(spec.port)
            self.models.append(spec)

    def save(self) -> None:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "app_version": APP_VERSION,
            "models": [model.to_dict() for model in self.models],
        }
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.config_path.with_suffix(".json.tmp")
        with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_path, self.config_path)

    def by_id(self, model_id: str) -> ModelSpec:
        for model in self.models:
            if model.id == model_id:
                return model
        raise KeyError(model_id)

    def next_id(self, name: str, ignore_id: str | None = None) -> str:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32]
        if not base:
            base = "model-" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
        used = {m.id for m in self.models if m.id != ignore_id}
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}-{suffix}"
            suffix += 1
        return candidate

    def upsert(self, spec: ModelSpec) -> None:
        errors = spec.validation_errors(require_files=False)
        if errors:
            raise ValueError("；".join(errors))
        for other in self.models:
            if other.id != spec.id and other.port == spec.port:
                raise ValueError(f"端口 {spec.port} 已被模型「{other.name}」使用")
        for index, existing in enumerate(self.models):
            if existing.id == spec.id:
                self.models[index] = spec
                break
        else:
            self.models.append(spec)
        self.save()

    def remove(self, model_id: str) -> None:
        self.models = [m for m in self.models if m.id != model_id]
        self.save()


def _monogram(name: str) -> str:
    words = [word for word in re.findall(r"[A-Za-z0-9]+", name) if word]
    if words:
        letters = "".join(word[0] for word in words[:3]).upper()
        if len(letters) >= 2:
            return letters
        return words[0][:4].upper()
    compact = "".join(name.split())
    return compact[:2] or "AI"


def _palette(index: int) -> dict[str, Any]:
    return _ACCENTS[index % len(_ACCENTS)]


class ModelBackend:
    """Thread-safe health checks, process lifecycle, telemetry and logs."""

    def __init__(self, registry: ModelRegistry) -> None:
        self.registry = registry
        self.runtime_dir = registry.runtime_dir
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.activity_log = self.runtime_dir / "activity.log"
        self._log_lock = threading.Lock()
        self._action_lock = threading.Lock()

    # ------------------------------------------------------------------ health
    def is_healthy(self, spec: ModelSpec, timeout: float = 0.45) -> bool:
        """Ask llama-server's /health endpoint directly, ignoring any proxy."""
        connection = http.client.HTTPConnection("127.0.0.1", spec.port, timeout=timeout)
        try:
            connection.request("GET", "/health", headers={"Connection": "close"})
            response = connection.getresponse()
            payload = response.read(4096)
            if response.status != 200:
                return False
            return json.loads(payload.decode("utf-8", "replace")).get("status") == "ok"
        except (OSError, ValueError, http.client.HTTPException):
            return False
        finally:
            connection.close()

    def _managed_process(self, spec: ModelSpec) -> psutil.Process | None:
        """Accept a PID only if it still is the configured llama-server process."""
        try:
            pid = int(spec.pid_file.read_text(encoding="ascii").strip())
            proc = psutil.Process(pid)
            if not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
                return None
            if proc.name().lower() != spec.executable.name.lower():
                return None
            try:
                actual = Path(proc.exe()).resolve()
                if os.path.normcase(str(actual)) != os.path.normcase(str(spec.executable.resolve())):
                    return None
            except (OSError, psutil.Error):
                return None
            cmd = proc.cmdline()
            if not self._command_uses_port(cmd, spec.port):
                return None
            if str(spec.model_path) not in cmd and str(spec.model_path.resolve()) not in cmd:
                return None
            return proc
        except (OSError, ValueError, psutil.Error):
            return None

    @staticmethod
    def _command_uses_port(command: list[str], port: int) -> bool:
        expected = str(port)
        for index, token in enumerate(command):
            lowered = token.lower()
            if lowered == "--port" and index + 1 < len(command):
                if command[index + 1] == expected:
                    return True
            if lowered.startswith("--port=") and token.split("=", 1)[1] == expected:
                return True
        return False

    def inspect(self, spec: ModelSpec) -> dict[str, Any]:
        healthy = self.is_healthy(spec)
        proc = self._managed_process(spec)
        rss = 0
        pid: int | None = None
        if proc is not None:
            pid = proc.pid
            try:
                rss = int(proc.memory_info().rss)
            except psutil.Error:
                proc = None
        if healthy and proc is not None:
            state = "running"
        elif proc is not None:
            state = "loading"
        elif healthy:
            state = "running"
        else:
            state = "stopped"
        return {
            "id": spec.id,
            "state": state,
            "healthy": healthy,
            "pid": pid,
            "rss_bytes": rss,
            "managed": proc is not None,
            "checked_at": time.time(),
        }

    # --------------------------------------------------------------- resources
    def resources(self) -> dict[str, Any]:
        """Read host RAM and NVIDIA telemetry; partial data is always tolerated."""
        result: dict[str, Any] = {"ram_used": 0, "ram_total": 0, "gpu": None, "timestamp": time.time()}
        try:
            vm = psutil.virtual_memory()
            result["ram_used"] = int(vm.total - vm.available)
            result["ram_total"] = int(vm.total)
        except (OSError, psutil.Error):
            pass
        exe = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
        command = [exe, "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"]
        try:
            kwargs: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 2.5, "check": True}
            if sys.platform == "win32":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            raw = subprocess.run(command, **kwargs).stdout.splitlines()[0]
            name, used, total, utilization, temperature = [part.strip() for part in raw.split(",")]
            result["gpu"] = {
                "name": name,
                "used_mib": float(used),
                "total_mib": float(total),
                "utilization": float(utilization),
                "temperature": float(temperature),
            }
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            result["gpu"] = None
        return result

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _decode(raw: bytes | None) -> str:
        if not raw:
            return ""
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            return raw.decode("utf-16", "replace")
        return raw.decode("utf-8", "replace")

    @staticmethod
    def _clean_error(output: str) -> str:
        """Make engine stderr compact enough for a UI banner."""
        text = output.replace("#< CLIXML", " ")
        text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
        text = re.sub(r"\x00", "", text)
        lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            return "操作未完成，请查看模型日志。"
        for line in reversed(lines):
            if any(key in line.lower() for key in ("exception", "error", "missing", "occupied", "refused", "failed", "denied", "failed to", "invalid", "out of memory", "失败", "超时")):
                return line[:320]
        return lines[-1][:320]

    def _write_activity(self, model: str, text: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean = " ".join(text.split())
        try:
            with self._log_lock:
                with self.activity_log.open("a", encoding="utf-8") as handle:
                    handle.write(f"[{timestamp}] [{model}] {clean}\n")
        except OSError:
            pass

    def record_activity(self, model: str, text: str) -> None:
        """Public journal helper used for startup/shortcut notices."""
        self._write_activity(model, text)

    def _rotate_log(self, path: Path) -> None:
        try:
            if path.exists() and path.stat().st_size > LOG_ROTATE_BYTES:
                old = path.with_name(path.name + ".1")
                old.unlink(missing_ok=True)
                path.replace(old)
        except OSError:
            pass

    def _remove_pid(self, spec: ModelSpec) -> None:
        try:
            spec.pid_file.unlink(missing_ok=True)
        except OSError:
            pass

    def _recent_log_tail(self, spec: ModelSpec, limit: int = 1800) -> str:
        return self.read_log_tail(spec.log_file, max_bytes=limit, max_lines=30)

    @staticmethod
    def _port_in_use(port: int) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.35):
                return True
        except OSError:
            return False

    @staticmethod
    def _terminate_process(proc: subprocess.Popen | psutil.Process, timeout: float = 4.0) -> bool:
        """Stop the engine and any children; return True when it is gone."""
        try:
            children = proc.children(recursive=True) if isinstance(proc, psutil.Process) else []
        except (psutil.Error, AttributeError):
            children = []
        try:
            if isinstance(proc, subprocess.Popen):
                proc.terminate()
            else:
                for child in children:
                    try:
                        child.kill()
                    except psutil.Error:
                        pass
                proc.kill()
                _, alive = psutil.wait_procs([proc], timeout=timeout)
                return not alive
        except (OSError, psutil.Error):
            pass
        try:
            if isinstance(proc, subprocess.Popen):
                proc.wait(timeout=timeout)
                return proc.poll() is not None
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            proc.kill()
            if isinstance(proc, subprocess.Popen):
                proc.wait(timeout=2.0)
                return proc.poll() is not None
            return not proc.is_running()
        except (OSError, subprocess.SubprocessError, psutil.Error):
            return False

    # ------------------------------------------------------------------ actions
    def run_action(self, spec: ModelSpec, action: str) -> ActionResult:
        if action not in {"start", "stop"}:
            raise ValueError(action)
        with self._action_lock:
            return self.start(spec) if action == "start" else self.stop(spec)

    def start(self, spec: ModelSpec) -> ActionResult:
        started = time.perf_counter()
        self._write_activity(spec.name, f"启动请求 → {pretty_path_tail(spec.executable)}")
        errors = spec.validation_errors(require_files=True)
        if errors:
            message = "；".join(errors)
            self._write_activity(spec.name, f"失败：{message}")
            return ActionResult(False, spec.id, "start", message, elapsed=time.perf_counter() - started)
        if self.is_healthy(spec):
            return ActionResult(True, spec.id, "start", "服务已在运行，可直接使用。", elapsed=time.perf_counter() - started)
        if self._port_in_use(spec.port):
            message = f"端口 {spec.port} 已被其他程序占用，请在模型配置中更换端口。"
            self._write_activity(spec.name, f"失败：{message}")
            return ActionResult(False, spec.id, "start", message, elapsed=time.perf_counter() - started)

        spec.root.mkdir(parents=True, exist_ok=True)
        spec.log_file.parent.mkdir(parents=True, exist_ok=True)
        self._rotate_log(spec.log_file)
        self._remove_pid(spec)
        command = spec.command()
        self._write_activity(spec.name, "引擎参数 → " + subprocess.list2cmdline(command[1:]))
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        try:
            with spec.out_log_file.open("ab") as stdout_handle, spec.log_file.open("ab") as stderr_handle:
                stdout_handle.write(f"\n===== ModelDock start {datetime.now().isoformat(timespec='seconds')} =====\n".encode("utf-8"))
                stderr_handle.write(f"\n===== ModelDock start {datetime.now().isoformat(timespec='seconds')} =====\n".encode("utf-8"))
                stdout_handle.flush()
                stderr_handle.flush()
                process = subprocess.Popen(
                    command,
                    cwd=str(spec.root),
                    stdin=subprocess.DEVNULL,
                    stdout=stdout_handle,
                    stderr=stderr_handle,
                    creationflags=flags,
                    close_fds=True,
                )
        except OSError as exc:
            message = f"无法启动推理引擎：{exc}"
            self._write_activity(spec.name, f"失败：{message}")
            return ActionResult(False, spec.id, "start", message, elapsed=time.perf_counter() - started)
        try:
            spec.pid_file.write_text(str(process.pid), encoding="ascii")
        except OSError:
            pass

        deadline = time.monotonic() + max(5, int(spec.startup_timeout))
        while time.monotonic() < deadline:
            return_code = process.poll()
            if return_code is not None:
                elapsed = time.perf_counter() - started
                detail = self._clean_error(self._recent_log_tail(spec))
                message = f"引擎提前退出（退出码 {return_code}）：{detail}"
                self._remove_pid(spec)
                self._write_activity(spec.name, f"失败：{message} ({elapsed:.1f}s)")
                return ActionResult(False, spec.id, "start", message, self._recent_log_tail(spec), elapsed)
            if self.is_healthy(spec, timeout=0.35):
                elapsed = time.perf_counter() - started
                message = f"模型已就绪（PID {process.pid}）。"
                self._write_activity(spec.name, f"{message} ({elapsed:.1f}s)")
                return ActionResult(True, spec.id, "start", message, elapsed=elapsed)
            time.sleep(0.28)

        elapsed = time.perf_counter() - started
        self._terminate_process(process)
        self._remove_pid(spec)
        tail = self._recent_log_tail(spec)
        detail = self._clean_error(tail)
        message = f"启动超过 {spec.startup_timeout} 秒仍未通过健康检查：{detail}"
        self._write_activity(spec.name, f"超时：start ({elapsed:.1f}s)")
        return ActionResult(False, spec.id, "start", message, tail, elapsed)

    def stop(self, spec: ModelSpec) -> ActionResult:
        started = time.perf_counter()
        self._write_activity(spec.name, "停止请求")
        proc = self._managed_process(spec)
        if proc is None:
            if self.is_healthy(spec):
                message = "服务在线，但未找到由 ModelDock 管理的进程记录。请到启动它的程序中停止。"
                self._write_activity(spec.name, f"失败：{message}")
                return ActionResult(False, spec.id, "stop", message, elapsed=time.perf_counter() - started)
            self._remove_pid(spec)
            message = "模型当前未运行，无需停止。"
            self._write_activity(spec.name, f"{message} ({time.perf_counter() - started:.1f}s)")
            return ActionResult(True, spec.id, "stop", message, elapsed=time.perf_counter() - started)
        stopped = self._terminate_process(proc, timeout=4.0)
        elapsed = time.perf_counter() - started
        if not stopped:
            message = f"未能在 {elapsed:.1f} 秒内停止 PID {proc.pid}，请查看模型日志或任务管理器。"
            self._write_activity(spec.name, f"失败：{message}")
            return ActionResult(False, spec.id, "stop", message, elapsed=elapsed)
        self._remove_pid(spec)
        message = "模型已停止，资源已释放。"
        self._write_activity(spec.name, f"{message} ({elapsed:.1f}s)")
        return ActionResult(True, spec.id, "stop", message, elapsed=elapsed)

    # --------------------------------------------------------------------- logs
    @staticmethod
    def read_log_tail(path: Path, max_bytes: int = 192 * 1024, max_lines: int = 800) -> str:
        if not path.is_file():
            return ""
        try:
            with path.open("rb") as handle:
                handle.seek(0, os.SEEK_END)
                size = handle.tell()
                handle.seek(max(0, size - max_bytes))
                raw = handle.read()
            text = raw.decode("utf-8", "replace").replace("\x00", "")
            text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
            return "\n".join(text.splitlines()[-max_lines:])
        except OSError as exc:
            return f"日志读取失败：{exc}"

    def read_activity(self, max_lines: int = 300) -> str:
        return self.read_log_tail(self.activity_log, 96 * 1024, max_lines)
