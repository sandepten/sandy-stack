// Drives the real inline-python-guard plugin and prints one JSON verdict per case.
import guard, { hasInlinePython } from "../../tools/opencode/inline-python-guard/index.ts";

const hooks = [];
await guard.setup({
  tool: {
    hook: async (name, handler) => {
      hooks.push({ name, handler });
    },
  },
});

const executeBefore = hooks.find((hook) => hook.name === "execute.before")?.handler;
if (typeof executeBefore !== "function") {
  console.error("plugin did not register execute.before");
  process.exit(1);
}

function verdict(run) {
  try {
    run();
    return { blocked: false };
  } catch (error) {
    return {
      blocked: true,
      error_name: error?.name ?? "",
      message: error?.message ?? String(error),
    };
  }
}

function dispatch(tool, input) {
  return verdict(() => executeBefore({ tool, input }));
}

const commands = {
  python_c: "python3 -c 'print(1)'",
  python_stdin: "python3 - <<'PY'\nprint(1)\nPY",
  absolute_python_c: "/opt/homebrew/bin/python3 -c 'print(1)'",
  minor_version_c: "python3.11 -c 'print(1)'",
  indented_python_c: "  python3 -c 'print(1)'",
  separator_python_c: "echo hi; python3 -c 'print(1)'",
  piped_python_stdin: "cat x | python3 - <<'PY'\nprint(1)\nPY",
  script_file: "python3 tools/bin/foo.py",
  module_mode: "python3 -m json.tool file.json",
  run_py_stdin: "tools/bin/run-py.sh <<'PY'\nprint(1)\nPY",
  echo_text: "echo python3 -c",
  quoted_grep_pattern: 'grep -cE "python3 -|python3 -c" /tmp/file',
  single_quoted_grep_pattern: "grep -E 'python3 -|python3 -c' /tmp/file",
  quoted_pattern_with_separator: "grep -nE 'x; python3 -c' /tmp/file",
  double_quoted_echo_inline: "echo \"python3 -c 'print(1)'\"",
  piped_bare_stdin: "cat x | python3 -",
  bash_c_python_c: "bash -c \"python3 -c 'print(1)'\"",
  bash_lc_python_c: "bash -lc \"python3 -c 'print(1)'\"",
  shell_c_quoted_grep: "bash -c 'grep -cE \"python3 -|python3 -c\" /tmp/file'",
  eval_python_c: "eval \"python3 -c 'print(1)'\"",
  newline_separator_python_c: "echo hi\npython3 -c 'print(1)'",
  attached_c_flag: "python3 -c'print(1)'",
};

const cases = [];
for (const [name, command] of Object.entries(commands)) {
  cases.push({ name, ...dispatch("shell", { command }) });
}
cases.push(
  { name: "bash_tool_python_c", ...dispatch("bash", { command: "python3 -c 'print(1)'" }) },
  { name: "unknown_tool", ...dispatch("read", { path: "/tmp/x" }) },
  { name: "missing_input", ...dispatch("shell", undefined) },
  { name: "missing_command", ...dispatch("shell", {}) },
);

console.log(
  JSON.stringify(
    {
      exports: {
        hasInlinePython: typeof hasInlinePython,
        defaultSetup: typeof guard.setup,
      },
      cases,
    },
    null,
    2,
  ),
);
