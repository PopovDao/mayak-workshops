# Security and privacy

## Reporting

For a security issue, use **Security → Report a vulnerability** if private reporting is available for this repository. If it is unavailable, open a minimal issue requesting a private contact method. Do not post sensitive details, secrets or project files publicly. Use a synthetic example and specify the affected version.

## Working locally

- Extract into a directory you control. Verify the release archive using the published SHA-256 checksum. The portable executable is unsigned. Checksums detect changed files and do not authenticate a publisher on their own.
- Engine projects can run editor plugins, scripts and importers. Open only projects, executables and assets you trust. Use a separate workspace for downloaded code. A structural scan is not a security audit.
- Mayak's own MCP service uses standard input and output. It exposes project operations, including creating new versions and queuing proposals. Only connect trusted clients. Model providers may receive project data, paths or pictures through a client.
- Twinmotion review is an optional, separate connection to Epic's local MCP endpoint. Mayak contacts it only on request, never enables it and never starts a listener. Keep the endpoint local. Inspect the open scene before importing. Close the editor or stop the service when finished.
- No account, credential or AI service is required to run the Godot examples. Optional editors and externally configured clients are responsible for their own licensing, connectivity and data handling.

## Characters and external tools

- Open trusted, self-contained GLBs only. Embedded data is parsed locally. Limits and geometry checks cannot guarantee safe inputs. Treat editor scripts, native extensions and files under Runtime as executable software.
- Character MCP operations use catalog IDs. They can inspect assets and write derivatives or export packages to Results. An FBX request launches your configured Blender in the background. Keep private assets out of the catalog of a connected client.
- Verify optional Blender extensions, Node packages and Companion releases before setup. The configuration command records paths and pins the selected Companion script hashes. The separate Companion may open the web editor and use a local service. Connect it only when you want it to control a paired session.
- Keep `characters.local.json`, `Cache/Settings`, `Characters/Inbox`, `Characters/Results` and `Characters/Captures` private. Keep backups of your source files and any results you need. Use `verify-workshops.cmd` on a clean download to check installed contents against the included manifest.

## Sharing

Keep `Projects`, `Assets`, `Reports`, `Builds`, `Cache`, `Runtime`, virtual environments, editor caches and `mayak.local.json` out of public commits. Logs, screenshots, native project files, Blender scenes, Datasmith files and receipts can contain local paths or project details. Redact reports manually. Keep a backup before moving a project to another version.
