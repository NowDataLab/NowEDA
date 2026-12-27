const editor = document.querySelector("#sandbox-code");
const runButton = document.querySelector("#sandbox-run");
const status = document.querySelector("#sandbox-status");
const output = document.querySelector("#sandbox-output");

let worker;
let running = false;

function finish(message) {
  running = false;
  runButton.textContent = "Run example";
  status.textContent = message;
}

function stopWorker() {
  worker?.terminate();
  worker = undefined;
}

function startWorker() {
  const instance = new Worker(new URL("./sandbox-worker.js", import.meta.url), {
    type: "module",
  });
  instance.addEventListener("message", ({ data }) => {
    if (worker !== instance) {
      return;
    }
    if (data.type === "status") {
      status.textContent = data.message;
      return;
    }
    output.textContent = data.output || "The example produced no output.";
    if (data.type === "run-error") {
      finish("Python reported an error. Review the output and try again.");
    } else if (data.type === "load-error") {
      stopWorker();
      finish("The environment could not load. Check your connection and try again.");
    } else {
      finish("Run complete.");
    }
  });
  instance.addEventListener("error", () => {
    if (worker !== instance) {
      return;
    }
    stopWorker();
    finish("The Python worker could not start. Try again or use the Quick Start.");
  });
  return instance;
}

if (typeof Worker === "function" && typeof WebAssembly === "object") {
  runButton.disabled = false;
  runButton.addEventListener("click", () => {
    if (running) {
      stopWorker();
      finish("Run stopped.");
      return;
    }
    const code = editor.value;
    if (!code.trim()) {
      status.textContent = "Enter Python code to run.";
      editor.focus();
      return;
    }
    output.textContent = "";
    running = true;
    runButton.textContent = "Stop";
    status.textContent = worker ? "Running Python…" : "Loading Python and pandas…";
    try {
      worker ??= startWorker();
      worker.postMessage(code);
    } catch {
      stopWorker();
      finish("The Python worker could not start. Try again or use the Quick Start.");
    }
  });
} else {
  status.textContent = "Use the Quick Start to run this example in your Python environment.";
}
