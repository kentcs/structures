"use strict";
const examples = {
  "seeds.t": 'seeds = 24;\npots = 6;\nper_pot = 3;\nneeded = pots * per_pot;\n\nprint(needed);\nif (seeds >= needed) {\n    print("There are enough seeds.");\n} else {\n    print("We need more seeds.");\n};\n',
  "hello.t": 'print("Hello, Trinket!");\n'
};
const editor = document.querySelector("#editor");
const output = document.querySelector("#output");
const status = document.querySelector("#status");
const run = document.querySelector("#run");
const stop = document.querySelector("#stop");
const buttons = document.querySelectorAll("[data-file]");
const drafts = {...examples};
let selected = "seeds.t";
let active, timer;

for (const file of Object.keys(drafts)) {
  try { drafts[file] = localStorage.getItem("try-trinket:" + file) ?? examples[file]; } catch (_) {}
}
editor.value = drafts[selected];
if (matchMedia("(max-width: 42rem)").matches) document.querySelector("#files").open = false;

editor.addEventListener("input", () => {
  drafts[selected] = editor.value;
  try { localStorage.setItem("try-trinket:" + selected, editor.value); } catch (_) {}
});
for (const button of buttons) button.onclick = () => {
  selected = button.dataset.file;
  editor.value = drafts[selected];
  document.querySelector("#filename").textContent = selected;
  for (const item of buttons) item.setAttribute("aria-pressed", String(item === button));
  if (matchMedia("(max-width: 42rem)").matches) document.querySelector("#files").open = false;
};

function finish(label, message) {
  clearTimeout(timer);
  if (active) active.terminate();
  active = undefined;
  run.disabled = false;
  stop.disabled = true;
  status.textContent = label;
  output.textContent = message;
}

run.onclick = () => {
  if (active) return;
  if (!window.Worker || !window.WebAssembly) {
    finish("Unavailable", "This browser does not allow WebAssembly workers.");
    return;
  }
  if (editor.value.length > 65536) {
    finish("Too large", "Keep programs under 65,536 characters in this preview.");
    return;
  }
  const file = selected;
  try { active = new Worker("./worker.js"); }
  catch (_) { finish("Unavailable", "This browser could not start the Trinket worker."); return; }
  stop.disabled = false;
  run.disabled = true;
  status.textContent = "Running " + file;
  output.textContent = "";
  active.onmessage = ({data}) => {
    if (data.error) { finish("Could not run", data.error); return; }
    const result = data.result;
    const stdout = result.output;
    const diagnostics = result.errors ? (stdout && !stdout.endsWith("\n") ? "\n" : "") + result.errors : "";
    finish(result.status === 0 ? "Finished" : "Exit " + result.status, stdout + diagnostics || "(No output.)");
  };
  active.onerror = event => finish("Could not run", event.message || "Trinket could not start.");
  timer = setTimeout(() => finish("Time limit", "The run exceeded 20 seconds and was stopped."), 20000);
  active.postMessage({source: editor.value, file});
};

stop.onclick = () => finish("Stopped", "Run stopped. Your edits are still in the editor.");
editor.addEventListener("keydown", event => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    run.click();
  }
});
