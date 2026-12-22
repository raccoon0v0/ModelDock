"""Publish ModelDock to GitHub through the REST API.

The network in this environment reaches api.github.com reliably but drops direct
git protocol connections, so this script builds a Git tree with the Git Data API.
It never accepts a token on the command line; set GH_TOKEN in the environment.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import time

import requests

OWNER = "raccoon0v0"
REPO = "ModelDock"
BRANCH = "main"
VERSION = "1.1.1"
TAG = f"v{VERSION}"
ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "release" / f"ModelDock-{TAG}-win64.zip"
API = f"https://api.github.com/repos/{OWNER}/{REPO}"
DESCRIPTION = "ModelDock · 轻量、可移植的本地大模型桌面管家。管理多个 GGUF 模型的启停、切换、显存监控、日志与 OpenAI 兼容接口。"

# Explicit allowlist: never publish local registries, logs, build directories or secrets.
FILES = [
    ".gitignore",
    "LICENSE",
    "README.md",
    "THIRD_PARTY_NOTICES.txt",
    "main.py",
    "build_icon.py",
    "modeldock/__init__.py",
    "modeldock/__main__.py",
    "modeldock/backend.py",
    "modeldock/dialogs.py",
    "modeldock/shortcut.py",
    "modeldock/theme.py",
    "modeldock/widgets.py",
    "modeldock/window.py",
    "tests/test_control.py",
    "scripts/build_release.ps1",
    "scripts/publish_github.py",
    "docs/preview.webp",
    "docs/VERIFICATION.md",
    "licenses/GPL-3.0.txt",
    "licenses/LGPL-3.0.txt",
    "licenses/psutil-BSD-3-Clause.txt",
]

COMMIT_MESSAGE = """fix: ModelDock v1.1.1 portable startup and shortcut reliability

- create the desktop shortcut asynchronously so Windows startup stays responsive
- keep Unicode desktop and executable paths intact in shortcut diagnostics
- prefer built-in Windows PowerShell and allow isolated shortcut target overrides
- expand first-run, read-only fallback, Unicode shortcut and folder-move tests
"""

RELEASE_NOTES = f"""## ModelDock {TAG} · Windows x64 可移植版

一个本地大模型桌面管家：配置自己的 `llama-server.exe` 与 GGUF 权重，在界面里启停、切换、看显存、看日志。

### 下载

下载 **`ModelDock-{TAG}-win64.zip`**，解压后保留整个 `ModelDock` 文件夹并双击 `ModelDock.exe`。

- 首次启动自动在桌面创建 `ModelDock.lnk`。
- 发布包只含应用和运行环境，**不含模型权重、llama.cpp 或 CUDA 运行库**。
- 首次打开是空状态；用「＋ 添加模型」选择本机的推理引擎与 GGUF。
- GLM-4.7-Flash 与 Gemma 4 12B 的配置示例、DSH/OpenAI 接入方法见仓库 [README](https://github.com/{OWNER}/{REPO}#readme)。

### 本版本亮点

- 动态模型卡片、添加/编辑表单、空状态引导和内置通用确认框，不再依赖固定 PowerShell 脚本或固定文件路径。
- 直接管理原生 `llama-server`：启动、健康检查、PID/路径/端口校验、停止和日志。
- 真实显存、系统内存、GPU 利用率与温度监控；双日志弹窗。
- 单模型保护，确认后先停旧模型再启新模型；关闭窗口保留模型服务。
- 源码 MIT；PySide6/psutil/Python/PyInstaller 的许可与声明随包附带。

### 验证摘要

- 18 项自动化单元/离屏界面测试通过，新增首次启动数据位置、只读回退、Unicode 桌面路径、移动目录后的快捷方式修复与版本一致性测试。
- 发布包从干净目录首次启动：无需预置配置即可进入空状态，自动创建本机 `data` 目录，并在后台为当前 Windows 用户创建桌面快捷方式。
- 打包版实测保持模型添加/编辑、重复端口拦截、真实启动/切换/停止、日志、复制 API、配置持久化与重开接管。
- v1.1.1 重点修复启动期快捷方式创建的阻塞与 Unicode 路径显示；详细范围、硬件和限制见发布包或仓库中的 `docs/VERIFICATION.md`。
"""

TOKEN = os.environ.get("GH_TOKEN", "").strip()
if not TOKEN:
    raise SystemExit("GH_TOKEN is required in the environment")
S = requests.Session()
S.headers.update({
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "ModelDock-release-publisher",
})


def call(method: str, url: str, *, retries: int = 8, timeout: int = 60, **kw):
    last = None
    for attempt in range(retries):
        try:
            r = S.request(method, url, timeout=timeout, **kw)
        except requests.RequestException as exc:
            last = str(exc)
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code < 300:
            return r
        transient_html = r.status_code == 400 and "text/html" in r.headers.get("Content-Type", "")
        if r.status_code in (429, 500, 502, 503, 504) or transient_html:
            last = f"{r.status_code}: {r.text[:300]}"
            time.sleep(min(8, 0.8 * (attempt + 1)))
            continue
        raise RuntimeError(f"{method} {url} -> {r.status_code}: {r.text[:700]}")
    raise RuntimeError(f"{method} {url} failed after {retries} attempts: {last}")


def main() -> None:
    me = call("GET", "https://api.github.com/user", timeout=30).json()
    if me.get("login") != OWNER:
        raise RuntimeError(f"token belongs to {me.get('login')!r}, expected {OWNER!r}")
    print(f"authenticated: {OWNER}")

    for rel in FILES:
        src = ROOT / rel
        if not src.is_file():
            raise FileNotFoundError(src)
        if TOKEN.encode() in src.read_bytes():
            raise RuntimeError(f"refusing to publish secret found in {rel}")
    blobs = {rel: (ROOT / rel).read_bytes() for rel in FILES}
    print(f"source files: {len(blobs)}, bytes: {sum(map(len, blobs.values()))}")

    if not ARCHIVE.is_file():
        raise FileNotFoundError(ARCHIVE)
    archive_bytes = ARCHIVE.read_bytes()
    archive_sha = hashlib.sha256(archive_bytes).hexdigest()
    release_body = RELEASE_NOTES + (
        "\n### 发布文件校验\n\n"
        f"- 文件：`{ARCHIVE.name}`\n"
        f"- 大小：{len(archive_bytes):,} bytes（{len(archive_bytes) / (1024 * 1024):.2f} MiB）\n"
        f"- SHA-256：`{archive_sha.upper()}`\n"
    )
    print(f"release asset: {ARCHIVE.name} ({len(archive_bytes)} bytes), sha256={archive_sha}")

    repo = S.get(API, timeout=30)
    if repo.status_code == 404:
        created = call("POST", "https://api.github.com/user/repos", json={
            "name": REPO,
            "description": DESCRIPTION,
            "private": False,
            "auto_init": False,
            "has_issues": True,
            "has_projects": False,
            "has_wiki": False,
            "has_downloads": True,
            "is_template": False,
        })
        repo = call("GET", API, timeout=30)
        print("created repository:", repo.json()["html_url"])
    elif repo.status_code == 200:
        print("repository already exists:", repo.json()["html_url"])
    else:
        raise RuntimeError(f"GET repo -> {repo.status_code}: {repo.text[:500]}")

    ref_response = S.get(f"{API}/git/ref/heads/{BRANCH}", timeout=30)
    if ref_response.status_code in (404, 409):
        # Git Data API rejects blob creation in a completely empty repository.
        # Seed through the Contents API to create the initial branch and commit.
        seed = call("PUT", f"{API}/contents/README.md", json={
            "message": "chore: initialize repository",
            # A tiny ASCII seed is enough; the complete file is attached to the next tree.
            "content": blobs["LICENSE"].decode("utf-8")[:200],
            "branch": BRANCH,
        }).json()
        base_commit = seed["commit"]["sha"]
        base_tree = seed["commit"]["tree"]["sha"]
        print("seeded:", base_commit[:8])
    elif ref_response.status_code == 200:
        base_commit = ref_response.json()["object"]["sha"]
        base_tree = call("GET", f"{API}/git/commits/{base_commit}").json()["tree"]["sha"]
    else:
        raise RuntimeError(f"GET branch -> {ref_response.status_code}: {ref_response.text[:500]}")

    tree_items = []
    for rel in FILES:
        data = blobs[rel]
        try:
            payload = {"content": data.decode("utf-8"), "encoding": "utf-8"}
        except UnicodeDecodeError:
            import base64
            payload = {"content": base64.b64encode(data).decode("ascii"), "encoding": "base64"}
        blob = call("POST", f"{API}/git/blobs", json=payload).json()
        tree_items.append({"path": rel, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"  blob {rel:36s} {len(data):8d} B  {blob['sha'][:8]}")

    tree_sha = call("POST", f"{API}/git/trees", json={"base_tree": base_tree, "tree": tree_items}).json()["sha"]
    commit_sha = call("POST", f"{API}/git/commits", json={
        "message": COMMIT_MESSAGE,
        "tree": tree_sha,
        "parents": [base_commit],
        "author": {"name": OWNER, "email": f"{OWNER}@users.noreply.github.com"},
        "committer": {"name": OWNER, "email": f"{OWNER}@users.noreply.github.com"},
    }).json()["sha"]
    call("PATCH", f"{API}/git/refs/heads/{BRANCH}", json={"sha": commit_sha, "force": False})
    print("commit:", commit_sha)

    # Repository metadata is best-effort: a successful push must not be reported as failed for a cosmetic setting.
    try:
        call("PATCH", API, json={
            "description": DESCRIPTION,
            "homepage": f"https://github.com/{OWNER}/{REPO}/releases/tag/{TAG}",
            "has_wiki": False,
            "has_projects": False,
        })
        call("PUT", f"{API}/topics", json={
            "names": ["local-llm", "llama-cpp", "gguf", "windows", "desktop-app", "pyside6", "model-manager", "python"],
        }, headers={"Accept": "application/vnd.github+json"})
    except Exception as exc:
        print("metadata warning:", str(exc)[:240])

    # Verify committed tree paths from the server, not from local intent.
    remote_tree = call("GET", f"{API}/git/trees/{commit_sha}?recursive=1").json()
    remote_paths = {item["path"] for item in remote_tree.get("tree", []) if item.get("type") == "blob"}
    missing = sorted(set(FILES) - remote_paths)
    if missing:
        raise RuntimeError(f"remote tree is missing: {missing}")
    print(f"verified remote blobs: {len(remote_paths)}")

    tag_ref = S.get(f"{API}/git/ref/tags/{TAG}", timeout=30)
    if tag_ref.status_code == 404:
        call("POST", f"{API}/git/refs", json={"ref": f"refs/tags/{TAG}", "sha": commit_sha})
    elif tag_ref.status_code != 200:
        raise RuntimeError(f"GET tag -> {tag_ref.status_code}: {tag_ref.text[:400]}")

    rel = S.get(f"{API}/releases/tags/{TAG}", timeout=30)
    if rel.status_code == 404:
        release = call("POST", f"{API}/releases", json={
            "tag_name": TAG,
            "target_commitish": commit_sha,
            "name": f"ModelDock {TAG} · 可移植本地模型管家",
            "body": release_body,
            "draft": False,
            "prerelease": False,
            "make_latest": "true",
        }).json()
    elif rel.status_code == 200:
        release = rel.json()
        release = call("PATCH", f"{API}/releases/{release['id']}", json={
            "body": release_body,
            "make_latest": "true",
        }).json()
    else:
        raise RuntimeError(f"GET release -> {rel.status_code}: {rel.text[:400]}")
    print("release:", release["html_url"])

    asset_name = ARCHIVE.name
    existing = next((a for a in release.get("assets", []) if a["name"] == asset_name), None)
    same_uploaded_asset = (
        existing is not None
        and existing.get("state") == "uploaded"
        and existing.get("size") == len(archive_bytes)
        and (
            not existing.get("digest")
            or existing["digest"].lower() == f"sha256:{archive_sha.lower()}"
        )
    )
    if same_uploaded_asset:
        asset = existing
        print("asset already uploaded:", asset["browser_download_url"])
    else:
        if existing is not None:
            call("DELETE", f"{API}/releases/assets/{existing['id']}")
        upload_base = release["upload_url"].split("{", 1)[0]
        uploaded = call("POST", upload_base, params={"name": asset_name}, data=archive_bytes,
                        headers={"Content-Type": "application/zip", "Content-Length": str(len(archive_bytes))},
                        timeout=240, retries=3)
        asset = uploaded.json()
        print("uploaded asset:", asset["browser_download_url"])

    # Re-read release metadata from the API; GitHub reports the digest of the stored bytes.
    fresh_release = call("GET", f"{API}/releases/tags/{TAG}").json()
    fresh_asset = next((a for a in fresh_release.get("assets", []) if a["id"] == asset["id"]), None)
    if fresh_asset is None or fresh_asset.get("state") != "uploaded" or fresh_asset.get("size") != len(archive_bytes):
        raise RuntimeError("release asset metadata does not match the local artifact after upload")
    remote_digest = fresh_asset.get("digest")
    if remote_digest and remote_digest.lower() != f"sha256:{archive_sha.lower()}":
        raise RuntimeError("GitHub's recorded asset digest differs from the local SHA-256")
    print(f"asset metadata verified: {fresh_asset['size']} bytes, digest={remote_digest}")

    # Try a public end-to-end download as an extra check. Some networks block the
    # release CDN after redirect; the API metadata/digest above is authoritative.
    try:
        public = S.get(fresh_asset["browser_download_url"], stream=True, timeout=(8, 30), allow_redirects=True)
        public.raise_for_status()
        digest = hashlib.sha256()
        received = 0
        for chunk in public.iter_content(1024 * 1024):
            if chunk:
                digest.update(chunk)
                received += len(chunk)
        if received != len(archive_bytes) or digest.hexdigest().lower() != archive_sha:
            raise RuntimeError("public download did not match the local release archive")
        print(f"public download verified: {received} bytes, sha256={digest.hexdigest().upper()}")
    except requests.RequestException as exc:
        print(f"public CDN probe skipped ({type(exc).__name__}); asset was verified through GitHub API metadata")
    asset = fresh_asset
    print("REPO_URL=https://github.com/" + OWNER + "/" + REPO)
    print("RELEASE_URL=" + release["html_url"])
    print("ASSET_URL=" + asset["browser_download_url"])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"PUBLISH_ERROR: {exc}", file=sys.stderr)
        raise
