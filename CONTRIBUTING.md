# Contributing to Mayak Workshops

A small reproducible case is a good first contribution. Try one example, note the expected and actual result and include the engine version. Use English for public reports, code comments and documentation.

## Report an issue

Search [existing issues](../../issues) first. Include the Mayak version, Windows version, engine and editor version, the starter project or a tiny synthetic scene, exact steps and the first useful error. Reproduce a regression in a fresh copy when possible. Describe whether you saw a Godot preview, native editor frame or exported game. These use different code paths.

Remove personal paths, project names, handles, keys and private assets from reports. Avoid full editor logs. See [Security](SECURITY.md) for sensitive reports.

## Make a change

1. Fork this project and create a branch for one change. Follow [Build and verification](Documentation/Build.md).
2. Keep the shared schema small. Preserve stable object IDs and explicit units. Test position, yaw, extents, asymmetric objects and a second save/load if you change an adapter.
3. Preserve the separation between a preview, a new version and an in-editor decision. Changes to existing scenes require an explicit user action. Keep tool access narrow and file handling inside the intended project.
4. Add a focused test. Run the relevant checks, report exact versions and state which checks you could not run. For UI work include a screenshot made with the unmodified samples.
5. Review `git diff --cached`. Do not commit your generated projects, editor caches, test results, API credentials or local settings. If a new source file belongs in the release, add its path to `Packaging/source-files.txt` in sorted order.
6. Open a pull request describing the problem, the change and how to reproduce the result. Mention any new dependency and its license.

Original contributions are under the repository's [MIT license](LICENSE). Supply attribution for any third-party material. Only include assets that can be redistributed in source form.

For a character or layout change, run the [fallback and native checks](Documentation/Build.md#verification). Keep the two backends equivalent. Include both source and terms for distributable examples. Update `Packaging/character-files.json` only after reviewing the binary files. For a performance claim, specify whether the timer includes interpreter startup and share a reproducible fixture. See the [measurement method](Documentation/Benchmarks.md).
