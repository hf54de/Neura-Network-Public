"""Build the Windows training DLL with the documented Rust toolchain."""
import os
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

TOOLCHAIN = "1.100.0-x86_64-pc-windows-gnu"
ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("libraries", nargs="*", choices=("training", "analysis"))
    names = parser.parse_args().libraries or ["training", "analysis"]
    compiler = os.environ.get("NEURONNET_RUSTC")
    rustc = [compiler] if compiler else ["rustup", "run", TOOLCHAIN, "rustc"]
    linker_flags = []
    if compiler:
        linker = (Path(compiler).resolve().parent.parent / "lib" / "rustlib" /
                  "x86_64-pc-windows-gnu" / "bin" / "self-contained" / "x86_64-w64-mingw32-gcc.exe")
        if linker.is_file():
            linker_flags = ["-C", f"linker={linker}"]
    try:
        info = subprocess.check_output([*rustc, "-vV"], encoding="utf-8")
        if "release: 1.100.0" not in info.splitlines() or "host: x86_64-pc-windows-gnu" not in info.splitlines():
            raise SystemExit(f"Rust-Toolchain {TOOLCHAIN} wird benoetigt.")
        for name in names:
            with TemporaryDirectory(prefix=f".{name}-", dir=ROOT / "rust") as temp:
                dll = Path(temp) / f"{name}.dll"
                subprocess.run([
                    *rustc, "--edition=2024", "--crate-type=cdylib", "-C", "opt-level=3", *linker_flags,
                    str(ROOT / "rust" / f"{name}.rs"), "-o", str(dll),
                ], check=True)
                dll.replace(ROOT / "rust" / f"{name}.dll")
    except FileNotFoundError:
        raise SystemExit(f"Rust fehlt. Toolchain installieren: rustup toolchain install {TOOLCHAIN}")


if __name__ == "__main__":
    main()
