# Third-party notices

The MIT license in [LICENSE](LICENSE) covers the original Mayak Workshops code, example layouts, icon and documentation. Each upstream component retains its own license. This independent project has no affiliation with the engine or model vendors.

## Files in the repository

| Component | Origin | License files |
| --- | --- | --- |
| Alegreya | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/alegreya) | [SIL Open Font License](Hub/Licenses/Alegreya-OFL.txt) |
| Golos Text | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/golostext) | [SIL Open Font License](Hub/Licenses/GolosText-OFL.txt) |
| Godot notices | [Godot](https://godotengine.org/license/) | [MIT](Hub/Licenses/Godot-LICENSE.txt) and [third-party copyright and licenses](Hub/Licenses/Godot-COPYRIGHT.txt) |

The [Warden source record](Characters/Notices/Materials.md) lists the CC0 body, wardrobe, motions, original work and [MIT joint mappings](Characters/Notices/Humanoit.txt) used by the character workshop. The engine examples and screenshots contain the same sample.

The fonts and their notices also travel with generated Godot projects under `Templates/common`. Keep the notices with redistributed builds. The level screenshots show the included sample geometry and the output of the named engine.

## Additional files in the portable Windows download

- [Godot 4.7.2 Standard](https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable) for Windows x64 and the matching release export template. See the Godot notices above. Mayak.exe uses Godot Engine, available under the MIT license.
- [CPython 3.14.11 embeddable distribution](https://www.python.org/downloads/release/python-31411/) for Windows x64. The original [Python notices](Documentation/Licenses/Python-3.14.11.txt) are also present at `Runtime/Python/LICENSE.txt`. The only configuration change to the embedded interpreter is the isolated module path in `python314._pth`.
- The embedded interpreter includes libraries such as [OpenSSL](Documentation/Licenses/OpenSSL-3.5.10.txt), [zlib-ng](Documentation/Licenses/zlib-ng-2.2.5.txt) and [Zstandard](Documentation/Licenses/zstd-1.6.0.txt). The links contain additional license texts. See the [upstream dependency versions](https://github.com/python/cpython/blob/v3.14.11/PCbuild/get_externals.bat).

- The two optional Python extensions are built with Rust 1.99.1. See [Cargo dependency licenses](Documentation/Licenses/Rust-dependencies.txt) and [Rust standard library notices](Documentation/Licenses/Rust-library.html). The library notice uses HTTPS links and an English document language tag.

The release builder verifies the official downloads and the extracted Windows template against pinned SHA-256 digests. See [the packaging script](Packaging/build_windows.py). The archive does not include Unity, Unreal Engine, Blender, MPFB, Twinmotion, Humanoit Companion, AI model weights, the optional MCP SDK or any editor license. Obtain those separately under their respective terms.

## Your projects

Review imported assets before distribution. A credit note records provenance and does not supply rights to a file. Keep the relevant licenses with your game. Check [Godot licensing](https://docs.godotengine.org/en/stable/about/complying_with_licenses.html), [Unity Editor terms](https://unity.com/legal/editor-terms-of-service/software) and the [Unreal Engine EULA](https://www.unrealengine.com/eula/unreal) for the engine you use.
