"""Binary builder for RAPHAEL (M4 milestone).

Builds a standalone, distributable binary for the current platform:

    python scripts/build_binary.py [--platform windows-x64|macos-arm64|linux-x64|...]
    python scripts/build_binary.py --current-platform

Default builder: PyInstaller (fast, ~minutes).
Optional: --builder nuitka (slow, ~hours, smaller binary size).

Output: dist/rph-<platform> (or .exe on Windows)

PyInstaller flags used:
  --onefile            Bundle all dependencies into one executable
  --windowed           Windows: no console window (GUI mode)
  --add-data           Include plugin manifests, schemas, themes, locales
  --hidden-import      Include modules that PyInstaller might miss

Nuitka flags used (optional, slower but smaller binary size):
  --standalone --onefile --lto=yes --strip

Example:
    python scripts/build_binary.py --platform windows-x64 --builder pyinstaller
    python scripts/build_binary.py --current-platform --builder nuitka
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Platform configurations
# ---------------------------------------------------------------------------

PLATFORMS = {
    "linux-x64": {
        "output_name": "rph-linux-x64",
        "extra_args": [],
    },
    "linux-arm64": {
        "output_name": "rph-linux-arm64",
        "extra_args": [],
    },
    "macos-x64": {
        "output_name": "rph-macos-x64",
        "extra_args": [],
    },
    "macos-arm64": {
        "output_name": "rph-macos-arm64",
        "extra_args": [],
    },
    "windows-x64": {
        "output_name": "rph-windows-x64.exe",
        "extra_args": ["--windowed"],
    },
}

# Data files that must be bundled with the binary
DATA_FILES = [
    "pdk/raphael-plugin-schema.json",
    "docs/adr/ADR-001-plugin-architecture.md",
    "plugins/",       # Core plugin pack (zotero, obsidian, scrivener, academic-cite, screenplay, export, git-sync)
    "src/raphael/themes/",       # TUI themes (if any)
    "src/raphael/locales/",      # Fluent i18n files (if any)
]

# Modules that PyInstaller/Nuitka sometimes misses
INCLUDE_MODULES = [
    "raphael",
    "typer",
    "rich",
    "textual",
    "pydantic",
    "cryptography",
    "jsonschema",
    "httpx",
]

# Modules to exclude (reduce binary size, avoid problematic imports)
EXCLUDE_MODULES = [
    "tests",
    "unittest",
    "pdb",
]

# Modules for Nuitka only
INCLUDE_PACKAGES = [
    "raphael",
    "typer",
    "rich",
    "textual",
    "pydantic",
    "cryptography",
    "jsonschema",
    "httpx",
    "sqlite-vec",  # optional - only if installed
]


def _add_data_arg(src: str, dest_dir: Path) -> str:
    """Build --add-data argument for PyInstaller/Nuitka.
    
    On Windows: source;dest
    On Linux/macOS: source:dest
    """
    sep = ";" if os.name == "nt" else ":"
    src_path = Path(src)
    dest = str(src_path.parent)  # destination directory relative to bundle root
    return f"{src}{sep}{dest}"


def build_pyinstaller_cmd(
    platform: str,
    output_dir: Path = Path("dist"),
) -> list[str]:
    """Build the PyInstaller command line for the given platform."""
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform: {platform}. Options: {list(PLATFORMS)}")

    cfg = PLATFORMS[platform]
    output_name = cfg["output_name"]
    extra_args = cfg["extra_args"]

    # Remove .exe from name for PyInstaller (it adds .exe automatically on Windows)
    name_for_pyinstaller = output_name.replace(".exe", "")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--noconsole" if sys.platform == "win32" else "",
        f"--distpath={output_dir}",
        f"--workpath={output_dir / 'build'}",
        f"--specpath={output_dir / 'spec'}",
        f"--name={name_for_pyinstaller}",
    ]

    # Add data files
    for df in DATA_FILES:
        df_path = Path(df)
        if df_path.exists():
            cmd.append(_add_data_arg(df, df_path.parent))

    # Include hidden imports
    for mod in INCLUDE_MODULES:
        cmd.append(f"--hidden-import={mod}")

    # Exclude modules
    for mod in EXCLUDE_MODULES:
        cmd.append(f"--exclude-module={mod}")

    # Platform-specific args
    cmd.extend(extra_args)

    # Entry point (must be last)
    cmd.append("src/raphael/cli.py")

    return cmd


def build_nuitka_cmd(
    platform: str,
    output_dir: Path = Path("dist"),
) -> list[str]:
    """Build the Nuitka command line for the given platform (slower, smaller binary)."""
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform: {platform}. Options: {list(PLATFORMS)}")

    cfg = PLATFORMS[platform]
    output_name = cfg["output_name"]
    extra_args = cfg["extra_args"]

    cmd = [
        sys.executable,
        "-m",
        "nuitka",
        "--standalone",
        "--onefile",
        "--lto=yes",
        "--assume-yes-for-downloads",
        f"--output-dir={output_dir}",
        f"--output-filename={output_name}",
    ]

    # Include packages
    for pkg in INCLUDE_PACKAGES:
        cmd.append(f"--include-package={pkg}")

    # Data files
    for df in DATA_FILES:
        df_path = Path(df)
        if df_path.exists():
            if df_path.is_dir():
                cmd.append(f"--include-data-dir={df}={df}")
            else:
                cmd.append(f"--include-data-file={df}={df}")

    # Platform-specific args
    cmd.extend(extra_args)

    # Entry point
    cmd.append("src/raphael/cli.py")

    return cmd


def run_build(platform: str, builder: str, output_dir: Path = Path("dist")) -> int:
    """Run builder for the given platform. Returns exit code."""

    if builder == "pyinstaller":
        cmd = build_pyinstaller_cmd(platform, output_dir)
    elif builder == "nuitka":
        cmd = build_nuitka_cmd(platform, output_dir)
    else:
        raise ValueError(f"unknown builder: {builder}. Use 'pyinstaller' or 'nuitka'.")

    print(f"[build] Platform: {platform}")
    print(f"[build] Builder: {builder}")
    print(f"[build] Output dir: {output_dir}")
    print(f"[build] Command: {' '.join(cmd)}")
    print()

    try:
        result = subprocess.run(cmd, check=False)
        return result.returncode
    except FileNotFoundError:
        print(f"[error] {builder} not found. Install with: uv sync --group dev")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"[error] Build failed: {exc}")
        return 1


def verify_binary(platform: str, output_dir: Path = Path("dist")) -> bool:
    """Verify the built binary runs and reports version."""

    cfg = PLATFORMS[platform]
    output_name = cfg["output_name"]
    binary_path = output_dir / output_name

    if not binary_path.exists():
        print(f"[verify] Binary not found: {binary_path}")
        return False

    print(f"[verify] Running: {binary_path} --version")
    try:
        result = subprocess.run(
            [str(binary_path), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        print(f"[verify] stdout: {result.stdout.strip()}")
        if result.stderr.strip():
            print(f"[verify] stderr: {result.stderr.strip()}")
        return result.returncode == 0 and "RAPHAEL" in result.stdout
    except subprocess.TimeoutExpired:
        print("[verify] Binary timed out (>30s)")
        return False
    except Exception as exc:  # noqa: BLE001
        print(f"[verify] Failed to run binary: {exc}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Build RAPHAEL single binary")
    parser.add_argument(
        "--platform",
        choices=list(PLATFORMS.keys()),
        default="current",
        help="Target platform (default: auto-detect current)",
    )
    parser.add_argument(
        "--builder",
        choices=["pyinstaller", "nuitka"],
        default="pyinstaller",
        help="Binary builder (default: pyinstaller)",
    )
    parser.add_argument(
        "--output-dir",
        default="dist",
        help="Output directory (default: dist)",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip binary verification after build",
    )
    args = parser.parse_args()

    platform = args.platform
    if platform == "current":
        import platform as _platform

        system = _platform.system().lower()
        machine = _platform.machine().lower()
        if system == "windows":
            platform = "windows-x64"
        elif system == "darwin":
            platform = "macos-arm64" if machine in ("arm64", "aarch64") else "macos-x64"
        elif system == "linux":
            platform = "linux-arm64" if machine in ("arm64", "aarch64") else "linux-x64"
        else:
            print(f"[error] Cannot auto-detect platform: {system} {machine}")
            return 1

    print(f"[build] Target platform: {platform}")
    print(f"[build] Builder: {args.builder}")
    print()

    exit_code = run_build(platform, args.builder, Path(args.output_dir))
    if exit_code != 0:
        print(f"[build] Build exited with code {exit_code}")
        return exit_code

    print("[build] Build succeeded!")
    if not args.no_verify:
        print()
        if verify_binary(platform, Path(args.output_dir)):
            print("[verify] Binary verification PASSED")
        else:
            print("[verify] Binary verification FAILED")
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())