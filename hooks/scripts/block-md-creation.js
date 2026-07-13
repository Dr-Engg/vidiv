const fs = require("fs");
const path = require("path");

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, "utf8") || "{}");
} catch (e) {
  input = {};
}
const filePath = input.tool_input?.file_path || input.file_path || input.filePath || "";

if (!filePath.endsWith(".md")) {
  console.log(JSON.stringify({ allowed: true }));
  process.exit(0);
}

const allowedPatterns = [
  "/docs/",
  "/documentation/",
  "CLAUDE.md",
  "AGENTS.md",
  "CHANGELOG.md",
  "CODEMAP.md",
  "CONTRIBUTING.md",
  "SKILL.md",
  "/commands/",
  "/skills/",
  "/agents/",
  "/rules/",
  "/templates/",
];

// Normalize to forward slashes for matching — filePath comes through with
// native OS separators, and on Windows a backslash path would never match
// the "/docs/"-style patterns above.
const normalizedPath = filePath.replace(/\\/g, "/");

const isAllowed = allowedPatterns.some((pattern) => normalizedPath.includes(pattern));

if (!isAllowed) {
  const fileName = path.basename(filePath);
  console.log(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "deny",
        permissionDecisionReason: `Creating ${fileName} outside of standard documentation directories. If this file is intentional (not auto-generated boilerplate), create it explicitly or move it under docs/.`,
      },
    })
  );
} else {
  console.log(JSON.stringify({ allowed: true }));
}
