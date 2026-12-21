// Optional second pass with the official Khronos package. No external resource callback.
"use strict";
const fs = require("node:fs");
const [moduleDir, ...items] = process.argv.slice(2);
const validator = require(moduleDir);
async function main() {
  const values = [];
  for (const file of items) {
    const f = fs.statSync(file);
    if (!f.isFile() || f.size > 512 * 2 ** 20 || !file.toLowerCase().endsWith(".glb")) {
      throw new Error("Expected an embedded GLB up to 512 MiB");
    }
    const report = await validator.validateBytes(new Uint8Array(fs.readFileSync(file)), {
      format: "glb", writeTimestamp: false, maxIssues: 250,
    });
    const {numErrors, numWarnings, numInfos, numHints, messages, truncated} = report.issues;
    values.push({version:report.validatorVersion, errors:numErrors, warnings:numWarnings,
      infos:numInfos,hints:numHints,truncated,issues:messages.filter(m=>m.severity<=1).slice(0,32)});
  }
  process.stdout.write(JSON.stringify(values));
}
main().catch(error => { process.stderr.write(String(error)); process.exitCode = 1; });
