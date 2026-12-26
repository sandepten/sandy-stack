// Rejects inline Python in shell commands.
//
// Policy routes multi-line Python through tools/bin/run-py.sh, because zsh
// mangles inline quoting and check-inline-python.py flags `python3 -c` and
// bare `python3 -` after a session. That check stays post-hoc; this guard
// refuses the call before it runs and names run-py.sh instead.

const PYTHON = /^(?:.*\/)?python3(?:\.\d+)?$/;
const SHELL = /^(?:.*\/)?(?:bash|sh|zsh|dash|ksh)$/;
const SHELL_C_OPTION = /^-[A-Za-z]*c[A-Za-z]*$/;

const MESSAGE = [
  "Do not run Python inline with python3 -c or bare python3 -.",
  "Run a script file or feed the script on stdin through tools/bin/run-py.sh:",
  "  tools/bin/run-py.sh <<'PY'",
  "  print('...')",
  "  PY",
  "This refusal is deterministic: do not retry the same inline command.",
].join("\n");

class InlinePythonGuardError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "InlinePythonGuardError";
  }
}

/**
 * Split one shell line into command segments. Quotes are stripped from words,
 * and operators inside quotes stay part of the word rather than splitting.
 */
function splitSegments(line: string): string[][] {
  const segments: string[][] = [];
  let tokens: string[] = [];
  let word = "";
  let inWord = false;
  let quote: "'" | '"' | null = null;

  const endWord = () => {
    if (!inWord) return;
    tokens.push(word);
    word = "";
    inWord = false;
  };
  const endSegment = () => {
    endWord();
    if (tokens.length) {
      segments.push(tokens);
      tokens = [];
    }
  };

  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quote === "'") {
      if (ch === "'") quote = null;
      else word += ch;
      continue;
    }
    if (quote === '"') {
      if (ch === "\\" && i + 1 < line.length) {
        const next = line[i + 1];
        if (next === '"' || next === "\\" || next === "$" || next === "`") {
          word += next;
          i++;
          continue;
        }
      }
      if (ch === '"') quote = null;
      else word += ch;
      continue;
    }
    if (ch === "'" || ch === '"') {
      quote = ch;
      inWord = true;
      continue;
    }
    if (ch === "\\" && i + 1 < line.length) {
      word += line[i + 1];
      inWord = true;
      i++;
      continue;
    }
    if (ch === " " || ch === "\t" || ch === "\r") {
      endWord();
      continue;
    }
    if (ch === ";" || ch === "|" || ch === "&") {
      endSegment();
      continue;
    }
    word += ch;
    inWord = true;
  }
  endSegment();
  return segments;
}

/** True when one segment invokes Python inline, including shell string payloads. */
function segmentInvokesInlinePython(tokens: string[], depth: number): boolean {
  if (!tokens.length || depth > 8) return false;
  const command = tokens[0];
  if (command.endsWith("run-py.sh")) return false;

  if (PYTHON.test(command)) {
    const first = tokens[1];
    return first !== undefined && (first === "-" || first.startsWith("-c"));
  }

  if (SHELL.test(command)) {
    for (let i = 1; i < tokens.length - 1; i++) {
      if (SHELL_C_OPTION.test(tokens[i])) {
        if (lineInvokesInlinePython(tokens[i + 1], depth + 1)) return true;
      }
    }
    return false;
  }

  if (command === "eval" || command.endsWith("/eval")) {
    return (
      tokens.length > 1 &&
      lineInvokesInlinePython(tokens.slice(1).join(" "), depth + 1)
    );
  }

  return false;
}

function lineInvokesInlinePython(line: string, depth = 0): boolean {
  if (depth > 8) return false;
  for (const tokens of splitSegments(line)) {
    if (segmentInvokesInlinePython(tokens, depth)) return true;
  }
  return false;
}

/** True when any command line invokes Python inline, mirroring check-inline-python.py. */
function hasInlinePython(command: string): boolean {
  for (const line of command.split("\n")) {
    if (line.includes("run-py.sh")) continue;
    if (lineInvokesInlinePython(line)) return true;
  }
  return false;
}

const guard = {
  id: "hub.inline-python-guard",
  async setup(ctx: any) {
    await ctx.tool.hook("execute.before", (event: any) => {
      const tool = typeof event?.tool === "string" ? event.tool.toLowerCase() : "";
      try {
        // Fail open. Only a recognised shell command with inline Python throws.
        if (tool !== "shell" && tool !== "bash") return;
        const command = event?.input?.command;
        if (typeof command !== "string") return;
        if (hasInlinePython(command)) throw new InlinePythonGuardError(MESSAGE);
      } catch (error) {
        if (error instanceof InlinePythonGuardError) throw error;
      }
    });
  },
};

export { hasInlinePython };
export default guard;
