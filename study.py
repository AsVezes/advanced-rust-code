"""Create a checkpoint working copy or run a standalone book listing."""

import argparse
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
CHECKPOINTS = ROOT / "checkpoints"
STAGES = tuple(f"CP{number:02d}" for number in range(15))


def read_text(path):
    return path.read_text(encoding="utf-8")


def write_text(path, source):
    path.write_text(source, encoding="utf-8", newline="\n")


@lru_cache(maxsize=1)
def rust_host():
    result = subprocess.run(
        ["rustc", "-vV"], check=True, capture_output=True, encoding="utf-8", timeout=30,
    )
    return next(line.removeprefix("host: ") for line in result.stdout.splitlines()
                if line.startswith("host: "))


def executable(path):
    return path.with_suffix(".exe") if os.name == "nt" else path


def cargo_env(project):
    return {
        **os.environ,
        "CARGO_BUILD_TARGET": rust_host(),
        "CARGO_TARGET_DIR": str(project / "target"),
        "CARGO_TERM_COLOR": "never",
    }


def apply_checkpoint(project, stage):
    patch = read_text(CHECKPOINTS / f"{stage.lower()}.patch").encode("utf-8")
    # Give git apply a work tree rooted at project, even inside another
    # repository or when a filesystem path contains Git's list separator.
    env = {**os.environ}
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(name, None)
    with tempfile.TemporaryDirectory(prefix="ar-git-") as git_dir:
        git = ["git", "--git-dir", git_dir]
        subprocess.run([*git, "init", "--bare", "--template=", "--quiet"],
                       check=True, cwd=git_dir, env=env, timeout=60)
        command = [*git, "--work-tree", str(project), "-c", "core.autocrlf=false", "apply"]
        subprocess.run([*command, "--check", "-"], input=patch, cwd=project,
                       env=env, check=True, timeout=60)
        subprocess.run([*command, "-"], input=patch, cwd=project,
                       env=env, check=True, timeout=60)


def checkout(stage, destination):
    # Work in a temporary directory so a failed replay never leaves a partial
    # destination that could be mistaken for a valid checkpoint.
    with tempfile.TemporaryDirectory(prefix="advanced-rust-checkpoint-") as temp:
        project = Path(temp) / "project"
        shutil.copytree(CHECKPOINTS / "cp00", project)
        for step in STAGES[1:STAGES.index(stage) + 1]:
            apply_checkpoint(project, step)
        shutil.copytree(project, destination)


def rustc_listing(source, binary, edition="2024", project=None, profile="debug"):
    command = ["rustc", f"--edition={edition}", "--crate-name", "advanced_rust_example",
               str(source), "-o", str(binary)]
    if profile == "release":
        command.append("-O")
    if project is not None:
        artifacts = project / "target" / rust_host() / profile
        command.extend([
            "--extern", f"sensor_ingest={artifacts / 'libsensor_ingest.rlib'}",
            "-L", f"dependency={artifacts / 'deps'}",
            # An explicit Cargo target keeps host proc macros in a separate directory.
            "-L", f"dependency={project / 'target' / profile / 'deps'}",
        ])
    return command


def run_listing(args):
    source = args.source.resolve()
    project = args.project.resolve() if args.project else None
    profile = "release" if args.release else "debug"
    cwd = project or source.parent
    if args.features and not project:
        raise ValueError("--features requires --project")
    if project:
        build = ["cargo", "build", "--locked", "--lib"]
        if args.features:
            build.extend(["--features", args.features])
        if args.release:
            build.append("--release")
        subprocess.run(build, cwd=project, env=cargo_env(project), check=True, timeout=180)

    with tempfile.TemporaryDirectory(prefix="advanced-rust-listing-") as temp:
        # Save UTF-8 and LF regardless of the editor's newline convention.
        listing = Path(temp) / "example.rs"
        write_text(listing, read_text(source))
        binary = executable(Path(temp) / "example")
        env = {**os.environ, "CARGO_MANIFEST_DIR": str(project)} if project else None
        subprocess.run(rustc_listing(listing, binary, args.edition, project, profile),
                       cwd=cwd, env=env, check=True, timeout=60)
        if args.output:
            with args.output.open("xb") as output:
                subprocess.run([str(binary)], cwd=cwd, stdout=output, check=True, timeout=60)
        else:
            subprocess.run([str(binary)], cwd=cwd, check=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("checkout", "advance"):
        command = commands.add_parser(name)
        command.add_argument("stage", choices=STAGES if name == "checkout" else STAGES[1:],
                             type=str.upper)
        command.add_argument("directory", type=Path)
    listing = commands.add_parser("listing")
    listing.add_argument("source", type=Path)
    listing.add_argument("--project", type=Path)
    listing.add_argument("--features")
    listing.add_argument("--edition", choices=("2021", "2024"), default="2024")
    listing.add_argument("--release", action="store_true")
    listing.add_argument("--output", type=Path, help="write stdout to a new file")
    args = parser.parse_args()
    try:
        if args.command == "checkout":
            checkout(args.stage, args.directory.resolve())
        elif args.command == "advance":
            apply_checkpoint(args.directory.resolve(), args.stage)
        else:
            run_listing(args)
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
