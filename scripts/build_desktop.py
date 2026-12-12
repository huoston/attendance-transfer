"""Build a portable native application using the current OS and architecture."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
from attendance_transfer import __version__


def prepare_icons():
    resources = ROOT / "src/attendance_transfer/resources"
    if all((resources / name).is_file() for name in ["icon.png", "icon.ico", "icon.icns"]):
        return
    from PIL import Image
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    resources = ROOT / "src/attendance_transfer/resources"
    renderer = QSvgRenderer(str(resources / "icon.svg"))
    image = QImage(1024, 1024, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, 1024, 1024))
    painter.end()
    image.save(str(resources / "icon.png"))
    with Image.open(resources / "icon.png") as icon:
        icon.save(resources / "icon.ico", sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])
        icon.save(resources / "icon.icns")


def collect_licenses():
    import importlib.metadata
    folder = ROOT / "src/attendance_transfer/resources/licenses"
    folder.mkdir(parents=True, exist_ok=True)
    dependencies = ["PySide6-Essentials", "shiboken6", "openpyxl", "et-xmlfile", "xlrd", "olefile"]
    manifest = []
    for name in dependencies:
        package = importlib.metadata.distribution(name)
        manifest.append({"name": name, "version": package.version, "license": package.metadata.get("License-Expression") or package.metadata.get("License", "See bundled license texts"), "source": package.metadata.get("Home-page", "See docs/third-party.md")})
        for path in package.files or []:
            text = str(path).lower()
            if (".dist-info/licenses/" in text or (".dist-info/" in text and any(word in Path(text).name for word in ["license", "licence", "copying"]))) and package.locate_file(path).is_file():
                shutil.copyfile(package.locate_file(path), folder / f"{name}-{Path(path).name}")
            if ".dist-info/sboms/" in text and text.endswith(".spdx.json"):
                shutil.copyfile(package.locate_file(path), folder / f"{name}-{Path(path).name}")
    (folder / "dependencies.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    shutil.copyfile(ROOT / "LICENSE", folder / "AttendanceTransfer-MIT.txt")
    shutil.copyfile(ROOT / "docs/third-party.md", folder / "THIRD-PARTY-NOTICES.md")
    # The upstream CPython license is committed explicitly. An environment's
    # top-level LICENSE may belong to its distributor or another installed tool.
    python_license = folder / "Python-LICENSE.txt"
    if "PYTHON SOFTWARE FOUNDATION LICENSE" not in python_license.read_text(encoding="utf-8"):
        raise RuntimeError("Missing verified CPython/PSF license text.")
    for file in importlib.metadata.distribution("pyinstaller").files or []:
        if str(file).lower().endswith("copying.txt"):
            source = importlib.metadata.distribution("pyinstaller").locate_file(file)
            shutil.copyfile(source, folder / "PyInstaller-COPYING.txt")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    output, work = args.output.resolve(), args.work.resolve()
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    system = platform.system()
    if system not in {"Windows", "Darwin"}:
        raise SystemExit("Build on native Windows x64 or macOS arm64.")
    if system == "Darwin" and platform.machine() != "arm64":
        raise SystemExit("The macOS build must run natively on Apple Silicon arm64.")
    if system == "Windows" and platform.machine().lower() not in {"amd64", "x86_64"}:
        raise SystemExit("The Windows build requires an x64 Python interpreter.")
    prepare_icons()
    collect_licenses()
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--name", "AttendanceTransfer" if system == "Windows" else "Attendance Transfer", "--paths", str(ROOT / "src"), "--distpath", str(output), "--workpath", str(work / "pyinstaller"), "--specpath", str(work), "--collect-data", "attendance_transfer", "--hidden-import", "PySide6.QtSvg", "--exclude-module", "pandas", "--exclude-module", "numpy", "--exclude-module", "PySide6.QtWebEngineCore", "--exclude-module", "PySide6.QtWebEngineWidgets", "--icon", str(ROOT / "src/attendance_transfer/resources" / ("icon.ico" if system == "Windows" else "icon.icns"))]
    if system == "Darwin":
        command += ["--target-arch", "arm64", "--osx-bundle-identifier", "org.attendancetransfer.desktop"]
    else:
        command += ["--version-file", str(ROOT / "scripts/windows_version.txt")]
    command.append(str(ROOT / "scripts/desktop_entry.py"))
    subprocess.run(command, check=True)
    if system == "Darwin":
        import plistlib
        plist_path = output / "Attendance Transfer.app/Contents/Info.plist"
        info = plistlib.loads(plist_path.read_bytes())
        info.update(CFBundleShortVersionString=__version__, CFBundleVersion=__version__, NSHighResolutionCapable=True, NSHumanReadableCopyright="Copyright Dr. Huoston Rodrigues. MIT License.")
        plist_path.write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(output / "Attendance Transfer.app")], check=True)
        subprocess.run(["file", str(output / "Attendance Transfer.app/Contents/MacOS/Attendance Transfer")], check=True)
    commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    (output / "build-platform.json").write_text(json.dumps({"os": system, "architecture": platform.machine(), "python": platform.python_version(), "version": __version__, "git_commit": commit, "commercial_signature": False, "notarized": False}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
