const runtimeUrl = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/";
const wheelUrl = "https://files.pythonhosted.org/packages/cc/8d/fffc1f949d56ded8c4b1a42188ef053cb7701b4f75e55263a3ed639b8fae/noweda-0.3.3-py3-none-any.whl";
const outputLimit = 60_000;

let runtime;
let output = "";
let outputTruncated = false;

function capture(line) {
  const text = line.replace(/\x1b\[[0-9;]*m/g, "") + "\n";
  const remaining = outputLimit - output.length;
  output += text.slice(0, remaining);
  outputTruncated ||= text.length > remaining;
}

async function startPython() {
  const { loadPyodide } = await import(runtimeUrl + "pyodide.mjs");
  const python = await loadPyodide({ indexURL: runtimeUrl });
  await python.loadPackage(["pandas", "micropip"]);
  const micropip = python.pyimport("micropip");
  try {
    // The orders example uses pandas. Disk-backed readers need packages that run in desktop Python.
    await micropip.install.callKwargs(wheelUrl, { deps: false });
  } finally {
    micropip.destroy();
  }
  python.setStdout({ batched: capture, isatty: false });
  python.setStderr({ batched: capture, isatty: false });
  return python;
}

self.addEventListener("message", async ({ data: code }) => {
  if (!runtime) {
    try {
      runtime = await startPython();
    } catch (error) {
      self.postMessage({ type: "load-error", output: String(error) });
      return;
    }
  }
  self.postMessage({ type: "status", message: "Running Python…" });
  output = "";
  outputTruncated = false;
  let type = "result";
  const globals = runtime.runPython("dict(__name__='__main__')");
  try {
    await runtime.runPythonAsync(code, { globals, return_mode: "none" });
  } catch (error) {
    type = "run-error";
    capture(String(error));
  } finally {
    globals.destroy();
  }
  self.postMessage({
    type,
    output: outputTruncated ? output + "\n[Output truncated]" : output,
  });
});
