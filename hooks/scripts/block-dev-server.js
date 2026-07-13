const fs = require("fs");

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, "utf8") || "{}");
} catch (e) {
  input = {};
}
const command = (input.command || input.tool_input?.command || "").toLowerCase();

const devServerPatterns = [
  "npm run dev",
  "npm start",
  "yarn dev",
  "pnpm dev",
  "bun dev",
  "next dev",
  "webpack serve",
  "nodemon",
  "ts-node-dev",
  "python manage.py runserver",
  "flask run",
  "uvicorn",
  "cargo watch",
];

// "vite" alone is treated separately: bare `vite`/`vite dev` starts a dev
// server, but `vite build`/`vite preview` do not and shouldn't be flagged.
const isViteDevServer =
  /(^|[\s;&|])vite(\s|$)/.test(command) && !command.includes("build") && !command.includes("preview");

const isDevServer = isViteDevServer || devServerPatterns.some((p) => command.includes(p));
if (!isDevServer) {
  console.log(JSON.stringify({ allowed: true }));
  process.exit(0);
}

const tmuxVal = process.env.TMUX || "";
const inTmux = tmuxVal !== "" && fs.existsSync(tmuxVal.split(",")[0]);
const inScreen = !!process.env.STY;

if (!inTmux && !inScreen) {
  console.log(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: "PreToolUse",
        permissionDecision: "deny",
        permissionDecisionReason:
          "Dev server commands should run inside tmux or screen to prevent orphaned processes. Start a tmux session first or run the command in the background.",
      },
    })
  );
  process.exit(0);
}

console.log(JSON.stringify({ allowed: true, multiplexer: inTmux ? "tmux" : "screen" }));
