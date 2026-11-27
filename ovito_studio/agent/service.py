"""QProcess client for the isolated Pi SDK worker, plus local session storage."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from PySide6 import QtCore

_DATA_OVERRIDE = os.environ.get("OVITO_STUDIO_AGENT_DATA")
APP_DATA = (Path(_DATA_OVERRIDE) if _DATA_OVERRIDE else
            Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "OVITO Studio" / "agent")
SESSIONS_DIR = APP_DATA / "sessions"
# Point this at any checkout that has @earendil-works/pi-coding-agent installed,
# or set OVITO_AGENT_SDK_PATH. The SDK is not bundled with this repository.
DEFAULT_RED_MAPLE = os.environ.get("OVITO_AGENT_SDK_PATH", "")
# Any OpenAI-compatible Chat Completions endpoint works. Supply the key either
# as OVITO_AGENT_API_KEY or through an optional twin vault entry.
DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_CREDENTIAL = ""
API_KEY_ENV = "OVITO_AGENT_API_KEY"
SDK_PATH_ENV = "OVITO_AGENT_SDK_PATH"


def agent_resource(name: str) -> Path:
    """Locate a bundled agent file in both source and PyInstaller runs."""
    bundle = getattr(sys, "_MEIPASS", "")
    if bundle:
        candidate = Path(bundle) / "ovito_studio" / "agent" / name
        if candidate.is_file():
            return candidate
    return Path(__file__).with_name(name).resolve()


def default_config() -> dict:
    return {
        "redmaple_path": os.environ.get(SDK_PATH_ENV, DEFAULT_RED_MAPLE),
        "base_url": DEFAULT_BASE_URL,
        "model_id": DEFAULT_MODEL,
        "credential": DEFAULT_CREDENTIAL,
        "context_window": 128_000,
        "max_tokens": 8192,
        "supports_images": True,
    }


def system_prompt() -> str:
    return (
        "You are the built-in OVITO Studio assistant. Work in the user's language. "
        "OVITO Studio loads each file as an independent pipeline; the Display selection is the pipeline shown and edited. "
        "The command panel manages the data source, visual elements and the modifier stack; modifier parameters are reflected "
        "from the OVITO Python API. The frame bar controls trajectory frames and playback. Four viewports "
        "(Top, Front, Left, Perspective) support camera presets and fit. The Data Inspector shows particle properties, particle "
        "types, tables/plots, the simulation cell and global attributes. The app imports/exports common atomistic formats, "
        "renders images/animations, and saves/loads .ovito scene sessions. "
        "Use only the OVITO tools provided in this session; never request or execute arbitrary Python, shell, file or console "
        "commands. Invoke tools through the function-calling interface, never by printing tool-call markup or XML as text. "
        "Read the current scene/data before giving advice. Every mutation needs the user's explicit approval, and you "
        "must not claim success until the tool result confirms it. Keep changes minimal: avoid repeatedly re-tuning "
        "parameters. Do not build general memories: the user may explicitly save a "
        "confirmed operation recipe, which is the only durable experience asset."
    )


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                parts.append(str(part.get("text", "")))
            elif isinstance(part, dict) and part.get("type") == "image":
                parts.append("[image]")
        return " ".join(parts).strip()
    return ""


def list_sessions() -> list[dict]:
    """Index local Pi JSONL transcripts (titles only; no image payloads)."""
    if not SESSIONS_DIR.is_dir():
        return []
    result = []
    for path in SESSIONS_DIR.glob("*.jsonl"):
        try:
            stat = path.stat()
            title = ""
            messages = 0
            with path.open("r", encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    if not line.strip():
                        continue
                    if len(line) > 1_000_000:
                        # Image-bearing message lines can be tens of MB; count without
                        # parsing the base64 payload.
                        if '"type":"message"' in line[:200]:
                            messages += 1
                        continue
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if entry.get("type") != "message":
                        continue
                    message = entry.get("message") or {}
                    role = message.get("role")
                    if role not in ("user", "assistant"):
                        continue
                    messages += 1
                    if role == "user" and not title:
                        title = _message_text(message.get("content"))[:120]
            result.append({
                "path": str(path),
                "title": title or path.stem,
                "messages": messages,
                "modified": stat.st_mtime,
                "size": stat.st_size,
            })
        except OSError:
            continue
    return sorted(result, key=lambda item: item["modified"], reverse=True)


def delete_session(path: str) -> bool:
    target = Path(path).resolve()
    try:
        target.relative_to(SESSIONS_DIR.resolve())
    except ValueError:
        return False
    if target.suffix != ".jsonl" or not target.is_file():
        return False
    target.unlink()
    return True


def load_session_messages(path: str, limit: int = 200) -> list[dict]:
    """Read user/assistant text from a Pi JSONL transcript for UI replay."""
    target = Path(path)
    if not target.is_file():
        return []
    messages: list[dict] = []
    try:
        stream = target.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return []
    with stream:
        for line in stream:
            if not line.strip() or len(line) > 8_000_000:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("type") != "message":
                continue
            message = entry.get("message") or {}
            role = message.get("role")
            if role not in ("user", "assistant"):
                continue
            content = message.get("content")
            text_parts: list[str] = []
            images = 0
            if isinstance(content, str):
                text_parts.append(content)
            elif isinstance(content, list):
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "text":
                        text_parts.append(str(part.get("text", "")))
                    elif part.get("type") == "image":
                        images += 1
            text = "\n".join(part for part in text_parts if part).strip()
            if role == "assistant" and not text:
                continue
            if not text and not images:
                continue
            messages.append({"role": role, "text": text[:20000], "images": images})
    return messages[-limit:]


class AgentService(QtCore.QObject):
    ready = QtCore.Signal(dict)
    event = QtCore.Signal(dict)
    failed = QtCore.Signal(str)
    stopped = QtCore.Signal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QtCore.QProcess(self)
        self.process.setProcessChannelMode(QtCore.QProcess.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self._read_stdout)
        self.process.readyReadStandardError.connect(self._read_stderr)
        self.process.errorOccurred.connect(self._process_error)
        self.process.finished.connect(self._process_finished)
        self.process.started.connect(self._on_started)
        self._stdout = bytearray()
        self._stderr = bytearray()
        self._closing = False
        self._pending_config: dict | None = None
        self._pending_session = ""
        self._initialized = False
        self.session_path = ""
        self.session_id = ""
        self.node_path = shutil.which("node") or "node"
        self.last_error = ""

    # ------------------------------------------------------------------ lifecycle
    @property
    def running(self) -> bool:
        return self.process.state() != QtCore.QProcess.NotRunning

    @property
    def initialized(self) -> bool:
        return self._initialized and self.running

    def start(self, config: dict, session_path: str = "") -> None:
        if self.running:
            return
        redmaple = Path(str(config.get("redmaple_path") or os.environ.get(SDK_PATH_ENV, ""))).expanduser()
        bridge = agent_resource("bridge.mjs")
        if not str(redmaple) or not (redmaple / "node_modules" / "@earendil-works" / "pi-coding-agent" / "dist" / "index.js").is_file():
            self.failed.emit(
                "Pi SDK not found. Set the SDK path in Settings or via "
                f"{SDK_PATH_ENV} (a checkout with @earendil-works/pi-coding-agent installed)"
            )
            return
        if not bridge.is_file():
            self.failed.emit("Agent bridge file is missing from the installation")
            return
        self.node_path = shutil.which("node") or "node"
        env_key = os.environ.get(API_KEY_ENV, "").strip()
        credential = str(config.get("credential") or "").strip()
        if env_key:
            # Env mode: the caller already injected the key (CLI, CI or a frozen
            # build launched from a shell).  No vault and no launcher involved.
            program = self.node_path
            arguments = [str(bridge)]
        else:
            if not credential:
                self.failed.emit(
                    f"No API credential: set {API_KEY_ENV} or configure a twin entry (Settings)"
                )
                return
            twin = shutil.which("twin")
            if not twin:
                self.failed.emit(
                    f"twin is not on PATH; set {API_KEY_ENV} to use the worker without a vault"
                )
                return
            if not self._vault_ready(twin):
                return
            # Launch Node directly through twin.  A frozen exe cannot run a .py
            # launcher via sys.executable, so the key is injected here instead
            # and the worker's non-JSON stdout lines are ignored downstream.
            prefix = [twin, "inject", credential, "--env", API_KEY_ENV, "--", self.node_path, str(bridge)]
            if Path(twin).suffix.lower() in {".cmd", ".bat"}:
                program = os.environ.get("COMSPEC", "cmd.exe")
                arguments = ["/d", "/s", "/c", *prefix]
            else:
                program = twin
                arguments = prefix[1:]
        self._closing = False
        self._initialized = False
        self._stdout.clear()
        self._stderr.clear()
        self.last_error = ""
        self._pending_session = session_path
        self._pending_config = {
            "redmaplePath": str(redmaple.resolve()),
            "baseUrl": str(config.get("base_url") or "").strip(),
            "modelId": str(config.get("model_id") or "").strip(),
            "contextWindow": int(config.get("context_window") or 32768),
            "maxTokens": int(config.get("max_tokens") or 4096),
            "supportsImages": bool(config.get("supports_images")),
            "cwd": str(Path.cwd()),
            "dataDir": str(APP_DATA),
            "sessionPath": session_path,
            "systemPrompt": system_prompt(),
        }
        self.process.setProgram(program)
        self.process.setArguments(arguments)
        APP_DATA.mkdir(parents=True, exist_ok=True)
        self.process.start()

    def _vault_ready(self, twin: str) -> bool:
        """Probe the vault before attaching the protocol, so a locked vault does
        not consume the worker's stdin with an interactive prompt."""
        try:
            probe = subprocess.run(
                [twin, "list"], capture_output=True, timeout=30, text=True
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self.failed.emit(f"Could not run twin: {exc}")
            return False
        output = ((probe.stdout or "") + (probe.stderr or "")).lower()
        if probe.returncode != 0 or "locked" in output or "unlock" in output:
            self.failed.emit("The twin vault is locked; run 'twin unlock' and retry")
            return False
        return True

    def restart(self, config: dict, session_path: str = "") -> None:
        self.stop()
        self.start(config, session_path)

    def new_session(self) -> None:
        """Stop the worker and forget the current transcript."""
        if self.running:
            self.stop()
        self.session_path = ""
        self.session_id = ""

    def open_session(self, path: str, config: dict) -> None:
        """Restart the worker against an existing Pi JSONL session."""
        if self.running:
            self.stop()
        self.session_path = str(path)
        self.start(config, self.session_path)

    def _on_started(self) -> None:
        if self._pending_config:
            self.send({"type": "init", "config": self._pending_config})
            self._pending_config = None

    def stop(self) -> None:
        if not self.running:
            return
        self._closing = True
        self.send({"type": "close"})
        if not self.process.waitForFinished(1500):
            self.process.terminate()
            if not self.process.waitForFinished(1000):
                self.process.kill()
                self.process.waitForFinished(500)
        self._initialized = False

    # ------------------------------------------------------------------ protocol
    def send(self, message: dict) -> None:
        if not self.running:
            self.failed.emit("Agent process is not running")
            return
        try:
            raw = json.dumps(message, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
        except (TypeError, ValueError) as exc:
            self.failed.emit(f"Cannot encode Agent request: {exc}")
            return
        if len(raw) > 24_000_000:
            self.failed.emit("Agent request exceeds the 24 MB limit")
            return
        self.process.write(raw)

    def prompt(self, text: str, images: list[dict] | None = None) -> None:
        self.send({"type": "prompt", "text": text, "images": images or []})

    def test_connection(self, with_image: bool = False) -> None:
        self.send({"type": "test_connection", "image": bool(with_image)})

    def cancel(self) -> None:
        self.send({"type": "cancel"})

    def reply_host(self, request_id: str, result: Any = None, error: str = "") -> None:
        message = {"type": "host_result", "requestId": request_id}
        if error:
            message["error"] = str(error)[:2000]
        else:
            message["result"] = result
        self.send(message)

    # ------------------------------------------------------------------ process IO
    def _read_stdout(self) -> None:
        self._stdout.extend(bytes(self.process.readAllStandardOutput()))
        if len(self._stdout) > 32_000_000:
            self._stdout.clear()
            self.failed.emit("Agent output exceeded the buffer limit")
            return
        while b"\n" in self._stdout:
            line, _, rest = self._stdout.partition(b"\n")
            self._stdout = bytearray(rest)
            if not line.strip():
                continue
            try:
                event = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue  # ignore non-protocol noise from twin/node
            if not isinstance(event, dict) or not isinstance(event.get("type"), str):
                continue
            kind = event["type"]
            if kind == "ready":
                self._initialized = True
                self.session_path = str(event.get("sessionPath") or "")
                self.session_id = str(event.get("sessionId") or "")
                self.ready.emit(event)
            elif kind == "error":
                self.last_error = str(event.get("message", "Agent error"))[:3000]
                self.failed.emit(self.last_error)
            elif kind == "closed":
                continue
            else:
                self.event.emit(event)

    def _read_stderr(self) -> None:
        data = bytes(self.process.readAllStandardError())
        if data:
            self._stderr.extend(data)
            if len(self._stderr) > 8192:
                del self._stderr[:-8192]

    def _process_error(self, error) -> None:
        if error == QtCore.QProcess.FailedToStart:
            self.failed.emit("Could not start the Node worker; check that node is on PATH")

    def _process_finished(self, code: int, status) -> None:
        was_initialized = self._initialized
        self._initialized = False
        if not self._closing:
            detail = self._stderr.decode("utf-8", "replace").strip().splitlines()
            hint = f" — {detail[-1][:200]}" if detail else ""
            if was_initialized:
                self.failed.emit(f"Agent worker exited unexpectedly (code {code}){hint}")
            else:
                self.failed.emit(f"Agent worker could not start (code {code}){hint}")
        self.stopped.emit(code, str(status))
