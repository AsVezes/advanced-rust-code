# Advanced Rust · Engineering Libraries and Abstractions

This is the source companion for the first English edition. The book supplies the explanations and exercises. This tree contains checkpoint patches, executable listing fixtures, the catalog exercise solution and verification tools. `SOURCE.json` records the source revision used to build this archive and the SHA-256 of each payload file.

## Set up a native environment

Install Git, Python 3.10 or newer and Rust via rustup. The full route was tested on Linux with Rust 1.99.1 and 1.86.0. The locked CP14 package was also tested with Rust 1.85.0. For Windows select the native MSVC toolchain and install the Visual Studio C++ build tools and Windows SDK. On macOS install the Apple command line tools if the native linker is missing. Linux users need their distribution's C compiler and linker. Windows and macOS were checked by cross-compilation and compatibility review. Native execution on those platforms has not been verified.

Use your Python 3 launcher consistently. It may be `python`, `python3`, or `py -3`. Run the following from this source tree:

## Start at CP00

~~~sh
python study.py checkout CP00 sensor-work
cd sensor-work
cargo test --locked
~~~

For the guided route, edit the working tree as directed in each chapter and run its checkpoint observations. Use a separate reference checkout for supplied fixtures and lockfiles. The guided tree can differ in formatting and test scaffolding, so an exact patch may reject it. For the reference route or recovery, use the following from an unchanged CP00 reference tree:

~~~sh
python ../study.py advance CP01 .
cargo test --locked
~~~

For a fresh direct entry, run `python study.py checkout CP14 final-work` from the source tree, substituting the needed checkpoint. The destination must be new. Keep the checkpoint source files in UTF-8 with LF. Build the code within the resulting working directory.

## Run a listing

Save a listing to a separate UTF-8 Rust file, then run `python ../study.py listing example.rs --project .` from that directory. Add `--features derive` for the macro sequence or `--features async-io` for the async sequence. Omit `--project .` for examples that use only the standard library.

## Reproduce the evidence

From this source tree, run `python verify.py --fetch` to fetch the locked dependencies and verify the full sequence. Omit `--fetch` when the cache is ready. Use `--through 28` for a shorter replay or `--package-only` to test CP14 and its clients without compiling the book's listings. The `listings/` files are generated fixtures for this verifier.

The native qualification launchers require a clean Git checkout so the report can identify its revision. With prerequisites installed, run `.\homologate.ps1` in Windows PowerShell, `sh homologate-macos.sh` on macOS, or `python homologate.py --require-os linux` on Linux. Each writes `native-verification.txt` in the current directory by default.

## License

The original companion code, examples, fixtures and scripts are available under
the [MIT License](LICENSE). Third-party dependencies retain their own licenses.
The book manuscript and cover artwork are separate works.
