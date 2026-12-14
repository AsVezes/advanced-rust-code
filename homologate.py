"""Run the native qualification matrix from an Advanced Rust Git checkout."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from study import ROOT, STAGES, apply_checkpoint


def run(args, *, cwd=ROOT, env=None, timeout=900):
    return subprocess.run(args, cwd=cwd, env=env, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace", check=False)


class Qualification:
    def __init__(self, log):
        self.log = log

    def record(self, text):
        print(text, file=self.log, flush=True)
        if text.startswith(("PASS ", "FAIL ", "PENDING ")):
            print(text, flush=True)

    def step(self, name, args, **kwargs):
        self.record(f"\n[{name}] {args!r}")
        result = run(args, **kwargs)
        self.record(result.stdout)
        self.record(f"{name}: exit={result.returncode}")
        if result.returncode != 0:
            raise RuntimeError(f"{name} returned {result.returncode}")
        return result.stdout.strip()


def native_target(system):
    cpu = platform.machine().lower()
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(cpu)
    suffix = {"windows": "pc-windows-msvc", "darwin": "apple-darwin", "linux": "unknown-linux-gnu"}
    if not arch or system not in suffix:
        raise ValueError(f"no qualification route for {system}/{cpu}")
    return f"{arch}-{suffix[system]}"


def source_files(project):
    return {p.relative_to(project).as_posix(): p.read_bytes()
            for p in project.rglob("*") if p.is_file()}


def direct_entries(qualification, scratch, env):
    cumulative = scratch / "linear"
    shutil.copytree(ROOT / "checkpoints/cp00", cumulative)
    for stage in STAGES:
        if stage != "CP00":
            apply_checkpoint(cumulative, stage)
        direct = scratch / stage
        qualification.step(f"direct {stage}", [sys.executable, str(ROOT / "study.py"),
                                               "checkout", stage, str(direct)], env=env)
        if source_files(direct) != source_files(cumulative):
            raise RuntimeError(f"{stage}: direct and cumulative source trees differ")
    qualification.record("PASS CP00–CP14 direct trees equal the cumulative reconstruction")


def line_endings(qualification, scratch, env):
    # Exercise Git's repository discovery with Windows-style checkout settings.
    qualification.step("fixture Git init", ["git", "init", "-q", str(scratch)], env=env)
    qualification.step("fixture autocrlf", ["git", "config", "--local", "core.autocrlf", "true"],
                       cwd=scratch, env=env)
    project = scratch / "leitura nativa"
    study = [sys.executable, str(ROOT / "study.py")]
    qualification.step("study CP00", [*study, "checkout", "CP00", str(project)], env=env)
    qualification.step("study CP01", [*study, "advance", "CP01", str(project)], env=env)
    if b"\r" in (project / "src/decoder.rs").read_bytes():
        raise RuntimeError("patch did not preserve LF source")
    source = ('use sensor_ingest::Decoder;\n'
              'fn main() {\n'
              '    let bytes: &[u8] = &[0, 1, 42];\n'
              '    let mut frame = Decoder::new(bytes, 1);\n'
              '    assert_eq!(frame.next_frame().unwrap(), Some(&[42][..]));\n'
              '    println!("qualified");\n'
              '}\n')
    for label, newline in (("LF", "\n"), ("CRLF", "\r\n")):
        path = project / f"listing-{label}.rs"
        path.write_bytes(source.replace("\n", newline).encode("utf-8"))
        result = qualification.step(
            f"study listing {label}", [*study, "listing", str(path), "--project", str(project)], env=env,
        )
        if result.splitlines()[-1:] != ["qualified"]:
            raise RuntimeError(f"unexpected listing output with {label}")
    qualification.record("PASS progressive study, accented path and LF/CRLF listings")


def qualify(qualification, required_os):
    system = platform.system().lower()
    qualification.record(f"System: {platform.platform()} | Python {platform.python_version()}")
    if required_os and system != required_os:
        raise ValueError(f"host is {system}; this launcher requires {required_os}")
    if sys.version_info < (3, 10) or not all(shutil.which(tool) for tool in ("git", "rustup")):
        raise ValueError("Python 3.10+, Git and rustup are prerequisite tools")
    revision = qualification.step("Git revision", ["git", "rev-parse", "HEAD"])
    scope = ["."] if (ROOT / "listings").is_dir() else [".", "../editorial/manuscrito/en-US"]
    dirty = qualification.step("tracked source status", [
        "git", "status", "--porcelain", "--untracked-files=no", "--",
        *scope,
    ])
    if dirty:
        raise ValueError("the book or companion has tracked changes; qualify a clean revision")
    qualification.record(f"Checkout: {revision}")
    host = native_target(system)
    qualification.record(f"Required native target: {host}")

    with tempfile.TemporaryDirectory(prefix="advanced-rust-native-") as path:
        scratch = Path(path) / "prova nativa \u00e9"
        scratch.mkdir()
        for version, flags in (
            ("1.99.1", []), ("1.86.0", []), ("1.85.0", ["--package-only"]),
        ):
            toolchain = f"{version}-{host}"
            env = {**os.environ, "RUSTUP_TOOLCHAIN": toolchain, "PYTHONUTF8": "1",
                   **dict.fromkeys(("TMP", "TEMP", "TMPDIR"), str(scratch))}
            info = run(["rustc", "-vV"], env=env)
            if info.returncode:
                qualification.step(f"install {toolchain}", [
                    "rustup", "toolchain", "install", toolchain, "--profile", "minimal",
                ])
            info = qualification.step(f"rustc {version}", ["rustc", "-vV"], env=env)
            qualification.step(f"cargo {version}", ["cargo", "-V"], env=env)
            if f"host: {host}" not in info.splitlines():
                raise RuntimeError(f"native host mismatch: expected {host}")
            qualification.step(f"verify {version}", [
                sys.executable, "-u", str(ROOT / "verify.py"), "--fetch", *flags,
            ], env=env)
            if version == "1.99.1":
                direct_entries(qualification, scratch, env)
                line_endings(qualification, scratch, env)
            qualification.record(f"PASS Rust {version}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-os", choices=("windows", "darwin", "linux"))
    parser.add_argument("--report", type=Path, default=Path("native-verification.txt"))
    args = parser.parse_args()
    with args.report.open("w", encoding="utf-8", newline="\n") as log:
        qualification = Qualification(log)
        try:
            qualify(qualification, args.require_os)
        except ValueError as error:
            qualification.record(f"PENDING {error}")
            return 2
        except (RuntimeError, OSError, subprocess.SubprocessError) as error:
            qualification.record(f"FAIL {error}")
            return 1
        qualification.record("PASS native technical matrix; human and editorial gates are separate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
