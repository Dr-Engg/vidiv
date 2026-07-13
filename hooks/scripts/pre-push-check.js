const fs = require("fs");

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, "utf8") || "{}");
} catch (e) {
  input = {};
}
const command = (input.command || input.tool_input?.command || "").trim();

if (!command.startsWith("git push")) {
  console.log(JSON.stringify({ allowed: true }));
  process.exit(0);
}

const warnings = [];

if (command.includes("--force") || command.includes("-f")) {
  warnings.push("Force push detected. This rewrites remote history and may affect collaborators.");
}

if (command.includes("main") || command.includes("master")) {
  if (command.includes("--force") || command.includes("-f")) {
    warnings.push("Force pushing to main/master is dangerous. Consider creating a PR instead.");
  }
}

if (!command.includes("origin") && !command.includes("-u")) {
  warnings.push("No remote specified. Pushing to default remote.");
}

if (warnings.length > 0) {
  console.log(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "ask",
        permissionDecisionReason: "Before pushing:\n" + warnings.map((w) => "  - " + w).join("\n"),
      },
    })
  );
} else {
  console.log(JSON.stringify({ allowed: true }));
}
