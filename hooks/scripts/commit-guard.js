const fs = require("fs");

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, "utf8") || "{}");
} catch (e) {
  input = {};
}
const command = input.command || input.tool_input?.command || input.input || "";

if (!command.includes("git commit")) process.exit(0);

const msgMatch = command.match(/-m\s+["']([^"']+)["']/);
if (!msgMatch) process.exit(0);

const msg = msgMatch[1];
const errors = [];

const conventionalPattern = /^(feat|fix|docs|style|refactor|perf|test|chore|ci|build|revert)(\(.+\))?!?:\s.+/;
if (!conventionalPattern.test(msg)) {
  errors.push("Message does not follow conventional commit format: type(scope): description");
}

if (msg.length > 72) {
  errors.push(`Subject line is ${msg.length} chars (max 72)`);
}

if (msg.endsWith(".")) {
  errors.push("Subject line should not end with a period");
}

const firstChar = msg.replace(/^(feat|fix|docs|style|refactor|perf|test|chore|ci|build|revert)(\(.+\))?!?:\s/, "")[0];
if (firstChar && firstChar === firstChar.toUpperCase()) {
  errors.push("Description should start with lowercase letter");
}

if (errors.length > 0) {
  console.log(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "deny",
        permissionDecisionReason:
          "Commit message issues:\n" + errors.map((e) => "  - " + e).join("\n"),
      },
    })
  );
} else {
  // No issues — say nothing and let normal permission flow continue
  // rather than force-allowing (which would bypass the user's own
  // permission rules for this and any other matched Bash commands).
  console.log(JSON.stringify({ message: "Commit message looks good" }));
}
