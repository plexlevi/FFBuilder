#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the FFBuilder Windows application and Inno Setup installer.

Run on Windows via ``installers\\build_windows.bat`` or directly:

    python installers\\windows\\build_installer.py

Environment variables:
    VERSION            Override app version (default: read from version.py)
    APP_NAME           Override application name (default: FFBuilder)
    PYTHON_EXE         Python executable used for the PyInstaller build
    SKIP_PIP=1         Skip pip install of requirements / PyInstaller
    AUTO_INSTALL_INNO=1  Try winget/choco automatically if ISCC is missing
    ISCC               Explicit path to Inno Setup's ISCC.exe
    SKIP_README_UPDATE=1  Do not update/commit/push README download links after build
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLER_DIR = Path(__file__).resolve().parent
VERSION_FILE = ROOT / "app" / "shared" / "version.py"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
ICONSET_DIR = ROOT / "assets" / "icons" / "app.iconset"
ICON_PATH = ROOT / "assets" / "icons" / "app.ico"

EXCLUDED_MODULES = [
    # QML / Quick stack – not used
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.QtQmlModels",
    "PySide6.QtQmlWorkerScript",
    "PySide6.QtQmlMeta",
    # Large optional Qt modules – not used
    "PySide6.QtPdf",
    "PySide6.QtVirtualKeyboard",
    "PySide6.QtBluetooth",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtSerialPort",
    "PySide6.QtSerialBus",
    "PySide6.QtTextToSpeech",
    "PySide6.QtSensors",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtRemoteObjects",
    "PySide6.QtStateMachine",
    "PySide6.QtConcurrent",
    # Unused stdlib heavyweights
    "tkinter",
    "unittest",
    "xmlrpc",
    "pydoc",
    "doctest",
    # Removed dependencies (replaced by native Qt drawing)
    "matplotlib",
    "numpy",
    "PIL",
    "contourpy",
    "cycler",
    "kiwisolver",
]


def read_version() -> str:
    raw = os.environ.get("VERSION", "").strip()
    if not raw and VERSION_FILE.exists():
        text = VERSION_FILE.read_text(encoding="utf-8")
        match = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if match:
            raw = match.group(1).strip()
    raw = raw.lstrip("vV")
    if not raw:
        raise SystemExit("Could not determine app version (set VERSION or check version.py).")
    return raw


def version_tuple(version: str) -> tuple[int, int, int, int]:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        return (0, 0, 0, 0)
    major, minor, patch = (int(x) for x in match.groups())
    return (major, minor, patch, 0)


def generate_ico_from_iconset(out_path: Path) -> bool:
    """Create a PNG-compressed multi-size .ico from assets/icons/app.iconset."""
    if not ICONSET_DIR.exists():
        return False
    best: dict[int, bytes] = {}
    for png in sorted(ICONSET_DIR.glob("*.png")):
        data = png.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            continue
        width, height = struct.unpack(">II", data[16:24])
        if width != height or width not in (16, 32, 48, 64, 128, 256):
            continue
        if width not in best or len(data) > len(best[width]):
            best[width] = data
    if not best:
        return False
    entries = sorted(best.items())
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dir_entries = b""
    blobs = b""
    for size, data in entries:
        size_byte = 0 if size >= 256 else size
        dir_entries += struct.pack(
            "<BBBBHHII", size_byte, size_byte, 0, 0, 1, 32, len(data), offset
        )
        blobs += data
        offset += len(data)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + dir_entries + blobs)
    return True


def write_version_info(path: Path, app_name: str, version: str) -> None:
    vt = version_tuple(version)
    version_str = ".".join(str(x) for x in vt)
    def esc(text: str) -> str:
        return str(text).replace("\\", "\\\\").replace("'", "\\'")
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={vt},
    prodvers={vt},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '{esc(app_name)}'),
        StringStruct('FileDescription', '{esc(app_name)}'),
        StringStruct('FileVersion', '{version_str}'),
        StringStruct('InternalName', '{esc(app_name)}'),
        StringStruct('OriginalFilename', '{esc(app_name)}.exe'),
        StringStruct('ProductName', '{esc(app_name)}'),
        StringStruct('ProductVersion', '{esc(app_name)} {version_str}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    path.write_text(content, encoding="utf-8")


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print(">", subprocess.list2cmdline(cmd), flush=True)
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    if result.returncode != 0:
        raise SystemExit(f"Command failed with exit code {result.returncode}")


def find_iscc() -> Path | None:
    explicit = os.environ.get("ISCC", "").strip()
    if explicit:
        candidate = Path(explicit)
        if candidate.is_file():
            return candidate
    for name in ("ISCC", "iscc"):
        found = shutil.which(name)
        if found:
            return Path(found)
    bases = [
        os.environ.get("ProgramFiles(x86)", ""),
        os.environ.get("ProgramFiles", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    for base in bases:
        if not base:
            continue
        for rel in (
            Path("Inno Setup 6") / "ISCC.exe",
            Path("Programs") / "Inno Setup 6" / "ISCC.exe",
        ):
            candidate = Path(base) / rel
            if candidate.is_file():
                return candidate
    return None


def try_install_inno() -> bool:
    winget = shutil.which("winget")
    if winget:
        print("Inno Setup not found – trying winget install JRSoftware.InnoSetup...")
        result = subprocess.run([
            winget, "install", "--id", "JRSoftware.InnoSetup", "-e",
            "--silent", "--accept-package-agreements", "--accept-source-agreements",
        ])
        if result.returncode == 0:
            return True
    choco = shutil.which("choco")
    if choco:
        print("Inno Setup not found – trying choco install innosetup...")
        result = subprocess.run([choco, "install", "innosetup", "-y", "--no-progress"])
        if result.returncode == 0:
            return True
    return False


def update_readme_links_after_build(version: str) -> None:
    """Update README download links and commit/push them for local builds.

    Skipped automatically in CI (GITHUB_ACTIONS/CI) and when
    SKIP_README_UPDATE=1, so automated installer builds stay side-effect free.
    """
    if os.environ.get("GITHUB_ACTIONS", "").strip() or os.environ.get("CI", "").strip():
        return
    if os.environ.get("SKIP_README_UPDATE", "0").strip() == "1":
        return
    git = shutil.which("git")
    if not git:
        return
    try:
        inside = subprocess.run(
            [git, "rev-parse", "--is-inside-work-tree"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip().lower() != "true":
            return
        branch = subprocess.run(
            [git, "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        if branch.returncode != 0 or branch.stdout.strip() in ("", "HEAD"):
            return
    except Exception:
        return

    tag = version if str(version).lower().startswith("v") else f"v{version}"
    updater = ROOT / "tools" / "update_readme_links.py"
    if not updater.is_file():
        return
    update = subprocess.run(
        [sys.executable, str(updater), "--tag", tag],
        cwd=str(ROOT), check=False,
    )
    if update.returncode != 0:
        raise SystemExit("Failed to update README download links.")

    status = subprocess.run(
        [git, "status", "--porcelain", "README.md"],
        cwd=str(ROOT), capture_output=True, text=True, check=False,
    )
    if not status.stdout.strip():
        print(f"README download links already point to {tag}.")
        return

    subprocess.run([git, "add", "README.md"], cwd=str(ROOT), check=True)
    committed = subprocess.run(
        [git, "commit", "-m", f"docs: update download links to {tag}", "--", "README.md"],
        cwd=str(ROOT), check=False,
    )
    if committed.returncode != 0:
        raise SystemExit("Failed to commit README download link update.")

    remote = subprocess.run(
        [git, "remote", "get-url", "origin"],
        cwd=str(ROOT), capture_output=True, text=True, check=False,
    )
    if remote.returncode != 0:
        print("No git origin remote; README update committed locally.")
        return
    pushed = subprocess.run(
        [git, "push", "origin", "HEAD"],
        cwd=str(ROOT), check=False,
    )
    if pushed.returncode != 0:
        raise SystemExit("Failed to push README download link update.")
    print(f"README download links updated, committed and pushed for {tag}.")


def main() -> int:
    app_name = os.environ.get("APP_NAME", "").strip() or "FFBuilder"
    version = read_version()
    vt = version_tuple(version)

    print(f"Building {app_name} {version} for Windows...")
    print(f"Python: {sys.executable}")

    if os.environ.get("SKIP_PIP", "0") != "1":
        run([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "pyinstaller>=6.0"])
        run([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")])

    # Icon for the exe / installer
    if not ICON_PATH.exists():
        if generate_ico_from_iconset(ICON_PATH):
            print(f"Generated icon: {ICON_PATH}")

    # Clean previous outputs (keep dist/ other artifacts).
    shutil.rmtree(BUILD_DIR, ignore_errors=True)
    app_dist_dir = DIST_DIR / app_name
    shutil.rmtree(app_dist_dir, ignore_errors=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    version_info_path = BUILD_DIR / "version_info.txt"
    write_version_info(version_info_path, app_name, version)

    entrypoint = ROOT / "main.py"
    if not entrypoint.exists():
        if (ROOT / "__main__.py").exists():
            entrypoint = ROOT / "__main__.py"
        else:
            raise SystemExit("Build failed: neither main.py nor __main__.py was found.")

    data_sep = os.pathsep
    pyinstaller_cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", app_name,
        "--workpath", str(BUILD_DIR / "pyinstaller"),
        "--distpath", str(DIST_DIR),
        "--specpath", str(BUILD_DIR),
        "--add-data", f"{ROOT / 'assets'}{data_sep}assets",
        "--add-data", f"{ROOT / 'app' / 'gui_qt' / 'ui'}{data_sep}app/gui_qt/ui",
        "--add-data", f"{ROOT / 'app' / 'templates' / 'default_templates'}{data_sep}app/templates/default_templates",
        "--version-file", str(version_info_path),
    ]
    if ICON_PATH.exists():
        pyinstaller_cmd += ["--icon", str(ICON_PATH)]
    for module in EXCLUDED_MODULES:
        pyinstaller_cmd += ["--exclude-module", module]
    pyinstaller_cmd.append(str(entrypoint))

    run(pyinstaller_cmd, cwd=ROOT)

    exe_path = app_dist_dir / f"{app_name}.exe"
    if not exe_path.is_file():
        raise SystemExit(f"Build failed: {exe_path} not found")

    # Build the Inno Setup installer
    iscc = find_iscc()
    if iscc is None and os.environ.get("AUTO_INSTALL_INNO", "1") == "1":
        try_install_inno()
        iscc = find_iscc()
    if iscc is None:
        print()
        print("Inno Setup compiler (ISCC.exe) not found.")
        print("Install Inno Setup 6 from https://jrsoftware.org/isdl.php")
        print("(or run: winget install --id JRSoftware.InnoSetup -e)")
        print(f"The application folder was built: {app_dist_dir}")
        return 1

    iss_path = INSTALLER_DIR / "installer.iss"
    iscc_cmd = [
        str(iscc),
        str(iss_path),
        f"/DAppName={app_name}",
        f"/DAppVersion={version}",
        f"/DAppVersionNumeric={'.'.join(str(x) for x in vt)}",
    ]
    run(iscc_cmd, cwd=ROOT)

    setup_path = DIST_DIR / f"{app_name}-{version}-windows-setup.exe"
    if not setup_path.is_file():
        # Inno may still have produced it under a slightly different name.
        candidates = sorted(DIST_DIR.glob(f"{app_name}-*-windows-setup.exe"))
        if not candidates:
            raise SystemExit("Build failed: Windows installer EXE was not created.")
        setup_path = candidates[-1]

    print()
    print("Done.")
    print(f"App folder:  {app_dist_dir}")
    print(f"Installer:   {setup_path}")
    update_readme_links_after_build(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
