"""Replay the working checkpoints and the complete Rust listings in the draft."""

import argparse
from itertools import combinations
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import platform
import tempfile
from zipfile import ZipFile

from study import apply_checkpoint, cargo_env, executable, read_text, rust_host, rustc_listing, write_text


ROOT = Path(__file__).resolve().parent
BOOK = ROOT / "listings"
if not BOOK.is_dir():
    BOOK = ROOT.parent / "editorial/manuscrito/en-US"
STAGES = {1: 0, 4: 1, 5: 2, 10: 3, 14: 4, 18: 5, 19: 6, 22: 7, 25: 8, 31: 9, 33: 10, 36: 11, 38: 12, 42: 13, 44: 14}
# Some project transitions are taught over consecutive chapters.
GUIDED_END = {1: 4, 2: 8, 3: 11, 4: 14, 5: 18, 6: 20, 7: 22,
              8: 25, 9: 31, 11: 36, 12: 38, 13: 42}
LISTING = re.compile(r"^~~~rust(?:,compile_fail,([^\n]+))?\n(.*?)^~~~$", re.M | re.S)
RUST_FENCE = re.compile(r"^~~~rust([^\n]*)\n(.*?)^~~~$", re.M | re.S)
READER_FILE = re.compile(
    r'^~~~\{\.(?:rust|toml) \.reader-(file|append) data-path="([a-zA-Z0-9_./-]+)"\}\n(.*?)^~~~$',
    re.M | re.S,
)


def runnable_listings(chapter):
    parts = []
    for options, source in RUST_FENCE.findall(chapter):
        if options == ",part,1/2" and not parts:
            parts.append(source)
        elif options == ",part,2/2" and parts:
            yield None, parts.pop() + source
        elif parts or options.startswith(",part,"):
            raise ValueError("expected consecutive Rust listing parts 1/2 and 2/2")
        elif not options:
            yield None, source
        elif options.startswith(",compile_fail,"):
            yield options.removeprefix(",compile_fail,"), source
    if parts:
        raise ValueError("missing second Rust listing part")



def invoke(*args, cwd, check=False, timeout=180, env=None):
    if env is None and args[0] == "cargo":
        env = cargo_env(cwd)
    return subprocess.run(args, cwd=cwd, env=env, check=check, encoding="utf-8",
                          errors="replace", capture_output=True, timeout=timeout)


def run(*args, cwd):
    return invoke(*args, cwd=cwd, check=True)


def parsed_errors(stderr):
    errors = []
    for line in stderr.splitlines():
        try:
            diagnostic = json.loads(line)
        except json.JSONDecodeError:
            continue
        if diagnostic.get("level") == "error" and diagnostic.get("spans"):
            errors.append(diagnostic)
    return errors


def matches_error(diagnostic, expected):
    if re.fullmatch(r"E\d{4}", expected):
        return (diagnostic["code"] or {}).get("code") == expected
    return expected in diagnostic["message"]


def render_errors(diagnostics, fallback):
    return "".join(item.get("rendered", "") for item in diagnostics) or fallback


def check_listing(project, workspace, source, failure, name):
    example = workspace / "example.rs"
    binary = executable(workspace / "example")
    write_text(example, source)
    result = invoke(
        *rustc_listing(example, binary, project=project), "--error-format=json",
        cwd=project, env={**os.environ, "CARGO_MANIFEST_DIR": str(project)}, timeout=60,
    )
    diagnostics = parsed_errors(result.stderr)
    if failure:
        if result.returncode == 0 or not any(matches_error(error, failure) for error in diagnostics):
            raise RuntimeError(f"{name}: expected {failure}\n{render_errors(diagnostics, result.stderr)}")
    elif result.returncode:
        raise RuntimeError(f"{name}: compilation failed\n{render_errors(diagnostics, result.stderr)}")
    else:
        run(str(binary), cwd=project)


def write_client(directory, manifest, source):
    (directory / "src").mkdir(parents=True)
    (directory / "Cargo.toml").write_text(manifest)
    write_text(directory / "src/main.rs", source)


def check_public_sink_consumer(workspace, chapter):
    client = workspace / "sink-client"
    consumer_source = LISTING.findall(read_text(chapter))[-1][1]
    write_client(
        client,
        '[package]\nname = "sink-client"\nversion = "0.0.0"\nedition = "2024"\n'
        '[dependencies]\nsensor-ingest = { path = "../project" }\n',
        consumer_source,
    )
    run("cargo", "generate-lockfile", "--offline", cwd=client)
    run("cargo", "run", "--offline", "--locked", cwd=client)
    print("C21: isolated sink consumer passed")


def check_feature_unification(workspace):
    experiment = workspace / "feature-leak"
    experiment.mkdir()
    (experiment / "Cargo.toml").write_text(
        '[workspace]\nresolver = "3"\nmembers = ["minimal", "enabled"]\n'
    )
    for package in ("minimal", "enabled"):
        extra = ', features = ["reporting"]' if package == "enabled" else ""
        write_client(
            experiment / package,
            f'[package]\nname = "{package}"\nversion = "0.0.0"\nedition = "2024"\n'
            '[dependencies]\nsensor-ingest = { path = "../../project", default-features = false'
            f'{extra} }}\n',
            'use sensor_ingest::Summary;\n'
            'fn main() { assert_eq!(Summary { delivered: 1 }.delivered, 1); }\n',
        )
    run("cargo", "generate-lockfile", "--offline", cwd=experiment)
    solo = invoke("cargo", "check", "--offline", "--locked", "-p", "minimal",
                  cwd=experiment, timeout=60)
    if solo.returncode == 0 or "E0432" not in solo.stderr or "sensor_ingest::Summary" not in solo.stderr:
        raise RuntimeError(f"C22: expected unavailable reporting import\n{solo.stderr}")
    run("cargo", "check", "--offline", "--locked", "-p", "minimal", "-p", "enabled", cwd=experiment)
    print("C22: isolated and unified feature requests differ as expected")


def check_renamed_consumer(workspace):
    for directory, dependency, import_name in (
        ("consumer", "renamed", "renamed"),
        ("keyword-consumer", "type", "r#type"),
    ):
        consumer = workspace / directory
        write_client(
            consumer,
            f'[package]\nname = "{directory}"\nversion = "0.0.0"\nedition = "2024"\n'
            f'[dependencies]\n{dependency} = {{ package = "sensor-ingest", path = "../project", '
            'default-features = false, features = ["derive"] }\n',
            f'use {import_name}::RecordSchema;\n'
            '#[derive(RecordSchema)]\n'
            '#[allow(dead_code)]\n'
            'struct Example { #[record(rename = "value")] count: u32 }\n'
            'fn main() { assert_eq!(Example::FIELDS, ["value"]); }\n',
        )
        # Reuse the locked graph, including any yanked version already pinned.
        shutil.copyfile(workspace / "project" / "Cargo.lock", consumer / "Cargo.lock")
        run("cargo", "update", "--offline", "--workspace", cwd=consumer)
        run("cargo", "run", "--offline", "--locked", cwd=consumer)
    print("CP08: separate clients with ordinary and keyword aliases passed")


def check_macro_lab(project, workspace, chapter_number):
    if chapter_number == 24:
        chapter = read_text(next(BOOK.glob("C24-*.md")))
        edition_probe = re.search(r"^~~~text\n(macro_rules! classify .*?)^~~~$", chapter, re.M | re.S)[1]
        probe = workspace / "edition_probe.rs"
        write_text(probe, edition_probe)
        binary = executable(workspace / "edition-probe")
        for edition, expected in (("2021", "const-prefixed"), ("2024", "expression")):
            run("rustc", f"--edition={edition}", str(probe), "-o", str(binary), cwd=workspace)
            result = run(str(binary), cwd=workspace)
            if result.stdout.strip() != expected:
                raise RuntimeError(f"C24: unexpected result for edition {edition}: {result.stdout!r}")
        print("C24: edition-sensitive arm choice passed")

    if chapter_number == 26:
        variant = workspace / "timed-probe"
        shutil.copytree(project, variant, ignore=shutil.ignore_patterns("target"))
        chapter = read_text(next(BOOK.glob("C26-*.md")))
        wrapper = re.search(r"^~~~text\n(#\[proc_macro_attribute.*?)(?=^~~~$)", chapter, re.M | re.S)[1]
        test = re.search(r"^~~~text\n(use sensor_ingest_macros::timed;.*?)(?=^~~~$)", chapter, re.M | re.S)[1]
        with (variant / "macros/src/lib.rs").open("a", encoding="utf-8", newline="\n") as macros:
            macros.write("\n" + wrapper)
        target = variant / "tests/timed.rs"
        target.parent.mkdir()
        write_text(target, test)
        args = ("cargo", "test", "--offline", "--locked", "--features", "derive", "--test", "timed")
        run(*args, cwd=variant)
        write_text(target, test.split("#[test]", 1)[0].replace("pub fn total", "pub async fn total"))
        failure = invoke(*args, cwd=variant, timeout=60)
        if failure.returncode == 0 or "expected a safe, synchronous, non-generic Rust function" not in failure.stderr:
            raise RuntimeError(f"C26: expected signature diagnostic\n{failure.stderr}")
        print("C26: timed attribute lab and invalid-signature control passed")

    if chapter_number == 28:
        consumer = workspace / "consumer"
        main = consumer / "src/main.rs"
        write_text(main,
            'use renamed::RecordSchema;\n'
            '#[derive(RecordSchema)]\n'
            'struct Duplicate {\n'
            '    #[record(rename = "value")] a: u32,\n'
            '    #[record(rename = "value")] b: u32,\n'
            '}\nfn main() {}\n'
        )
        rejected = invoke("cargo", "check", "--offline", "--locked", "--message-format=json",
                          cwd=consumer, timeout=60)
        messages = []
        for line in rejected.stdout.splitlines():
            item = json.loads(line)
            if item.get("reason") == "compiler-message":
                messages.append(item["message"])
        for error in messages:
            if error["level"] == "error" and error["message"] == "duplicate field label":
                span, = [span for span in error["spans"] if span["is_primary"]]
                label = main.read_bytes()[span["byte_start"]:span["byte_end"]]
                if rejected.returncode and span["line_start"] == 5 and label == b'"value"':
                    print("C28: renamed consumer duplicate-label span passed")
                    return
        raise RuntimeError(f"C28: expected error at the second rename literal\n{rejected.stdout}")


def write_reader_file(project, target, snippet, *, append=False):
    relative = Path(target)
    if relative.is_absolute() or relative.drive or ".." in relative.parts:
        raise ValueError(f"invalid reader file path: {target}")
    destination = project / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if append:
        snippet = read_text(destination).rstrip() + "\n\n" + snippet
    write_text(destination, snippet)


def check_construction(case, reference, workspace, chapter, stage, features):
    files = {}
    for mode, target, snippet in READER_FILE.findall(chapter):
        files.setdefault((mode, target), []).append(snippet)
    if not files:
        raise ValueError(f"CP{stage:02}: missing guided file edits")
    for (mode, target), snippets in files.items():
        write_reader_file(case, target, "\n".join(snippets), append=mode == "append")
    if stage in (8, 11):
        # Only dependency resolution is a supplied input.
        shutil.copyfile(reference / "Cargo.lock", case / "Cargo.lock")
    run("cargo", "test", "--offline", "--locked", *features, cwd=case)
    run("cargo", "build", "--offline", "--locked", *features, cwd=case)
    for index, (failure, source) in enumerate(runnable_listings(chapter), 1):
        check_listing(case, workspace, source, failure, f"guided CP{stage:02}/{index}")
    print(f"CP{stage:02}: guided construction and its consumer listings passed")


def check_async_lab(project, workspace, number, chapter):
    case = workspace / f"lab-c{number}"
    shutil.copytree(project, case, ignore=shutil.ignore_patterns("target"))
    if number == 36:
        target = "empty_header"
        features = "async-io"
    else:
        target = "reservation"
        features = "async-io,tokio/sync"
    test_path = f"tests/{target}.rs"
    snippets = [snippet for mode, name, snippet in READER_FILE.findall(chapter)
                if mode == "file" and name == test_path]
    if not snippets:
        raise ValueError(f"missing C{number} lab: {target}")
    write_reader_file(case, test_path, "\n".join(snippets))
    if number == 37:
        missing = invoke("cargo", "test", "--offline", "--locked", "--features",
                         "async-io", "--test", target, cwd=case)
        if missing.returncode == 0 or not any(
                code in missing.stderr for code in ("E0432", "E0603")):
            raise RuntimeError(f"C37: expected a missing Tokio sync API\n{missing.stderr}")
    run("cargo", "test", "--offline", "--locked", "--features", features,
        "--test", target, cwd=case)
    print(f"C{number}: {target} reader lab passed")


def check_local_bundle(project, workspace):
    archive = workspace / "sensor-ingest.zip"
    rebuild = workspace / "sensor-ingest-repeat.zip"
    for target in (archive, rebuild):
        run(sys.executable, "tools/package_local.py", str(target), cwd=project)
    if archive.read_bytes() != rebuild.read_bytes():
        raise RuntimeError("CP14: repeated source bundle differs")
    incomplete = workspace / "missing-source"
    shutil.copytree(project, incomplete, ignore=shutil.ignore_patterns("target"))
    (incomplete / "macros/src/lib.rs").unlink()
    missing_archive = workspace / "incomplete.zip"
    rejected = invoke(sys.executable, "tools/package_local.py", str(missing_archive), cwd=incomplete)
    if (rejected.returncode != 2 or missing_archive.exists()
            or "missing package source: macros/src/lib.rs" not in rejected.stderr):
        raise RuntimeError(f"CP14: incomplete input was not refused before packaging\n{rejected.stderr}")
    extracted = workspace / "extracted"
    with ZipFile(archive) as bundle:
        bundle.extractall(extracted)
    packaged = extracted / "sensor-ingest"
    features = ("reporting", "derive", "async-io")
    for size in range(len(features) + 1):
        for selected in combinations(features, size):
            flags = ("--features", ",".join(selected)) if selected else ()
            run("cargo", "test", "--offline", "--locked", "--no-default-features", *flags, cwd=packaged)
    run("cargo", "test", "--offline", "--locked", cwd=packaged)
    shutil.copyfile(ROOT / "verification/sync_contract.rs", packaged / "tests/sync_contract.rs")
    run("cargo", "test", "--offline", "--locked", "--no-default-features", "--test", "sync_contract",
        cwd=packaged)
    print("CP14: independent synchronous contract tests passed")

    consumer = extracted / "consumer"
    (consumer / "src").mkdir(parents=True)
    (consumer / "Cargo.toml").write_text(
        '[package]\nname = "packaged-consumer"\nversion = "0.0.0"\nedition = "2024"\n'
        '[features]\ndefault = ["report"]\nreport = ["sensors/reporting"]\n'
        'extended = ["sensors/async-io", "sensors/derive"]\n'
        '[dependencies]\nsensors = { package = "sensor-ingest", path = "../sensor-ingest", '
        'default-features = false }\n'
    )
    shutil.copyfile(ROOT / "verification/packaged_consumer.rs", consumer / "src/main.rs")
    shutil.copyfile(packaged / "Cargo.lock", consumer / "Cargo.lock")
    run("cargo", "update", "--offline", "--workspace", cwd=consumer)
    for flags in (("--no-default-features",), (), ("--all-features",)):
        run("cargo", "run", "--offline", "--locked", *flags, cwd=consumer)
    print("CP14: reproducible bundle, eight feature combinations, default build and three external consumer profiles passed")


def check_book_labs(workspace):
    entry = workspace / "entry_probe"
    run("cargo", "new", "--lib", "--edition", "2024", str(entry), cwd=workspace)
    appendix = read_text(BOOK / "A-preparation-and-entry-diagnostic.md")
    library, = LISTING.findall(appendix)
    write_text(entry / "src/lib.rs", library[1])
    run("cargo", "test", "--offline", cwd=entry)
    negative = re.search(r"^~~~text\n(fn main\(\).*?)^~~~$", appendix, re.M | re.S)[1]
    main = entry / "src/main.rs"
    write_text(main, negative)
    rejected = subprocess.run(
        ["cargo", "check", "--offline"], cwd=entry, text=True, capture_output=True,
    )
    if rejected.returncode == 0 or "E0502" not in rejected.stderr:
        raise RuntimeError(f"Appendix A: expected the borrow conflict\n{rejected.stderr}")
    write_text(main, negative.replace(
        '    bytes.push(9);\n    println!("{view:?}");',
        '    println!("{view:?}");\n    bytes.push(9);',
    ))
    repaired = run("cargo", "run", "--offline", cwd=entry)
    if repaired.stdout.strip() != "[3, 7]":
        raise RuntimeError(f"Appendix A: unexpected repaired output {repaired.stdout!r}")
    run("cargo", "test", "--offline", cwd=entry)

    drop_chapter = read_text(next(BOOK.glob("C05-*.md")))
    example = next(source for _, source in LISTING.findall(drop_chapter)
                   if 'log.borrow_mut().push("else")' in source)
    old_edition = workspace / "drop_scope.rs"
    write_text(old_edition, example.replace('"test", "else"', '"else", "test"'))
    drop_binary = executable(workspace / "drop-scope")
    run(*rustc_listing(old_edition, drop_binary, edition="2021"), cwd=workspace)
    run(str(drop_binary), cwd=workspace)
    print("C05: Rust 2021 drop order passed in addition to the Rust 2024 listing")

    codec = workspace / "prefix.rs"
    chapter = read_text(BOOK / "C45-portability-and-safety-boundaries.md")
    write_text(codec, re.search(r"^~~~text\n(#!\[no_std\].*?)^~~~$", chapter, re.M | re.S)[1])
    run("rustc", "--edition=2024", "--crate-type", "lib", codec.name, cwd=workspace)
    test_binary = executable(workspace / "prefix-tests")
    run("rustc", "--edition=2024", "--test", codec.name, "-o", str(test_binary), cwd=workspace)
    run(str(test_binary), cwd=workspace)

    case = workspace / "catalog-solution"
    shutil.copytree(ROOT / "verification/catalog_solution", case)
    run("cargo", "test", "--offline", cwd=case / "catalog")
    expected = "A/X {125, 130} conflict=true\nB/X {210} conflict=false\n"
    for version in ("v1", "v2:2"):
        report = run("cargo", "run", "--offline", "--", version, cwd=case / "client")
        if report.stdout != expected:
            raise RuntimeError(f"Appendix E: unexpected report in {version}: {report.stdout!r}")
    for args, status, message in (
        (("v1", "--cancel"), 130, "cancelled; no completed report"),
        (("v3",), 2, "configuration rejected: UnknownVersion"),
    ):
        rejected = invoke("cargo", "run", "--offline", "--", *args, cwd=case / "client", timeout=60)
        if rejected.returncode != status or rejected.stdout or message not in rejected.stderr:
            raise RuntimeError(f"Appendix E: unexpected status or output for {args}")
    print("Appendix A entry, C45 core-only codec, and Appendix E catalog client passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, choices=range(1, 48), default=47,
                        metavar="CHAPTER", help="stop after the given numbered chapter")
    parser.add_argument("--fetch", action="store_true", help="fill the cache from each new dependency lockfile")
    parser.add_argument("--package-only", action="store_true", help="validate CP14 and its clients without book listings")
    args = parser.parse_args()
    print(f"Host: {platform.system()} {platform.machine()}, Python {platform.python_version()}")
    print(f"Rust host target: {rust_host()}")
    for tool in ("rustc", "cargo", "git"):
        print(run(tool, "--version", cwd=ROOT).stdout.strip())
    counters = {"executed": 0, "expected compiler failures": 0}
    with tempfile.TemporaryDirectory(prefix="advanced-rust-") as directory:
        workspace = Path(directory)
        project = workspace / "project"
        shutil.copytree(ROOT / "checkpoints/cp00", project)
        if args.package_only:
            for number in range(1, 15):
                apply_checkpoint(project, f"CP{number:02d}")
            if args.fetch:
                run("cargo", "fetch", "--locked", cwd=project)
            check_local_bundle(project, workspace)
            return
        chapters = sorted(BOOK.glob("C[0-9][0-9]-*.md"))
        if [int(chapter.name[1:3]) for chapter in chapters] != list(range(1, 48)):
            raise RuntimeError("Expected one manuscript file for each chapter C01–C47")
        for chapter in chapters:
            number = int(chapter.name[1:3])
            if number > args.through:
                break
            chapter_text = read_text(chapter)
            if number in STAGES:
                stage = STAGES[number]
                guided = None
                last_guided_chapter = GUIDED_END.get(stage)
                if last_guided_chapter is not None and last_guided_chapter <= args.through:
                    guided = workspace / f"guided-cp{stage:02}"
                    shutil.copytree(project, guided, ignore=shutil.ignore_patterns("target"))
                if stage:
                    apply_checkpoint(project, f"CP{stage:02d}")
                if args.fetch and stage in (8, 11):
                    run("cargo", "fetch", "--locked", cwd=project)
                features = ("--features", "async-io,derive") if stage >= 11 else (("--features", "derive") if stage >= 8 else ())
                result = run("cargo", "test", "--offline", "--locked", *features, cwd=project)
                print(f"CP{stage:02}: {result.stdout.count(' ... ok')} test cases passed")
                if guided is not None:
                    lesson = "\n".join(read_text(part) for part in chapters[number - 1:last_guided_chapter])
                    check_construction(guided, project, workspace, lesson, stage, features)
                if stage == 7:
                    for extra in ((), ("--features", "reporting")):
                        run("cargo", "test", "--offline", "--locked",
                            "--no-default-features", *extra, cwd=project)
                    print("CP07: both minimal and explicit reporting profiles passed")
                    check_feature_unification(workspace)
                if stage == 8:
                    run("cargo", "test", "--offline", "--locked", "--no-default-features", cwd=project)
                    check_renamed_consumer(workspace)
                if stage == 14:
                    check_local_bundle(project, workspace)
                if stage == 11:
                    run("cargo", "test", "--offline", "--locked", "--no-default-features", cwd=project)
                if stage == 10:
                    trace = run("cargo", "run", "--offline", "--locked",
                                "--example", "poll_wake", cwd=project)
                    expected = [
                        "first poll: Pending",
                        "replacement poll: Pending",
                        "notifications: old=0 latest=1",
                        "final poll: Ready",
                        "notification before polling: Ready",
                    ]
                    if trace.stdout.splitlines() != expected:
                        raise RuntimeError(f"CP10: unexpected poll/wake trace: {trace.stdout!r}")
                    print("CP10: poll/wake trace passed")
                run("cargo", "build", "--offline", "--locked", *features, cwd=project)
            if number == 21:
                check_public_sink_consumer(workspace, chapter)
            if number in (24, 26, 28):
                check_macro_lab(project, workspace, number)
            if any(ord(char) < 32 and char not in "\t\n" for char in chapter_text):
                raise RuntimeError(f"{chapter.name}: unexpected control character")
            if number in (36, 37):
                check_async_lab(project, workspace, number, chapter_text)
            for index, (failure, source) in enumerate(runnable_listings(chapter_text), 1):
                check_listing(project, workspace, source, failure, f"C{number:02}/{index}")
                counters["expected compiler failures" if failure else "executed"] += 1
        if args.through == 47:
            check_book_labs(workspace)
    print(counters)


if __name__ == "__main__":
    try:
        main()
    except subprocess.TimeoutExpired as error:
        raise SystemExit(f"timed out after {error.timeout}s: {error.cmd}") from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"{error.cmd}: {error.stderr}") from error
