"use strict";

const examples = {
  "seeds.t": 'seeds = 24;\npots = 6;\nper_pot = 3;\nneeded = pots * per_pot;\n\nprint(needed);\nif (seeds >= needed) {\n    print("There are enough seeds.");\n} else {\n    print("We need more seeds.");\n};\n',
  "hello.t": 'print("Hello, Trinket!");\n'
};
const key = "try-trinket:workspace:v1";
const limit = 2 * 1024 * 1024;
const entries = 512;
const archiveLimit = 3 * 1024 * 1024;
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true});
const $ = id => document.getElementById(id);
const editor = $("editor");
const run = $("run");
const stop = $("stop");
const narrow = matchMedia("(max-width: 42rem)");

let files = Object.create(null);
let selected = "";
let lastRecord = null;
let storageAvailable = true;
let pendingSave;
let activeRun;
let archiveBusy = false;
let downloadURL;
const collapsed = new Set();

function encode(text) {
  const bytes = encoder.encode(text);
  let raw = "";
  for (let i = 0; i < bytes.length; i += 16384) {
    raw += String.fromCharCode(...bytes.subarray(i, i + 16384));
  }
  return btoa(raw);
}

function decode(data) {
  const bytes = Uint8Array.from(atob(data), ch => ch.charCodeAt(0));
  if (bytes.includes(0)) throw new Error("Binary file");
  return decoder.decode(bytes);
}

function pathOK(path) {
  const parts = path.split("/");
  return encoder.encode(path).length <= 512 && parts.length <= 32 &&
    parts.every(part => part && part !== "." && part !== ".." &&
      part.trim() === part && !part.endsWith(".") &&
      !/[\\\\:*?"<>|\x00-\x1f\x7f]/.test(part) &&
      encoder.encode(part).length <= 128);
}

function contentsSize(data) {
  if (data === null) return 0;
  return data.length * 3 / 4 - (data.endsWith("==") ? 2 : data.endsWith("=") ? 1 : 0);
}

function parent(path) {
  const i = path.lastIndexOf("/");
  return i < 0 ? "" : path.slice(0, i);
}

function has(map, name) {
  return Object.prototype.hasOwnProperty.call(map, name);
}

function validate(map) {
  const names = Object.keys(map);
  if (names.length > entries) throw new Error("Workspace limit: 512 files and folders.");
  let size = 0;
  for (const name of names) {
    if (!pathOK(name) || (map[name] !== null && typeof map[name] !== "string")) {
      throw new Error("Invalid workspace entry: " + name);
    }
    const folder = parent(name);
    if (folder && map[folder] !== null) throw new Error("Missing folder: " + folder);
    size += contentsSize(map[name]);
  }
  if (size > limit) throw new Error("Workspace files must total 2 MiB or less.");
}

function choose(map, preferred) {
  if (has(map, preferred)) return preferred;
  const names = Object.keys(map).sort();
  return names.find(name => map[name] !== null && /\.t$/i.test(name)) ||
    names.find(name => map[name] !== null) || names[0] || "";
}

function saved(text) {
  $("saved").textContent = text;
}

function message(text) {
  $("workspace-message").textContent = text;
}

function storeWorkspace(map, name) {
  const record = JSON.stringify({files: map, selected: name});
  if (!storageAvailable) throw new Error("Browser storage is unavailable.");
  if (localStorage.getItem(key) !== lastRecord) {
    throw new Error("Another tab updated this workspace. Export your edits before reloading.");
  }
  localStorage.setItem(key, record);
  lastRecord = record;
}

function saveCurrent() {
  clearTimeout(pendingSave);
  pendingSave = undefined;
  try {
    storeWorkspace(files, selected);
    saved("Saved in this browser");
  } catch (error) {
    saved("Not saved. Export a ZIP to keep these changes.");
    message(error.message || String(error));
  }
}

function scheduleSave() {
  clearTimeout(pendingSave);
  saved("Saving…");
  pendingSave = setTimeout(saveCurrent, 250);
}

function initialize() {
  try {
    lastRecord = localStorage.getItem(key);
  } catch (_) {
    storageAvailable = false;
  }
  if (lastRecord !== null) {
    try {
      const stored = JSON.parse(lastRecord);
      if (!stored.files || Array.isArray(stored.files)) throw new Error("Invalid workspace");
      const loaded = Object.assign(Object.create(null), stored.files);
      validate(loaded);
      files = loaded;
      selected = choose(files, stored.selected);
      saved("Saved in this browser");
      return;
    } catch (_) {
      // A damaged record should not be overwritten with sample files.
      message("The saved workspace could not be read. New edits are not saved to this browser.");
      storageAvailable = false;
    }
  }
  for (const [name, source] of Object.entries(examples)) {
    let draft = source;
    try { draft = localStorage.getItem("try-trinket:" + name) ?? source; } catch (_) {}
    files[name] = encode(draft);
  }
  try { validate(files); } catch (_) {
    for (const [name, source] of Object.entries(examples)) files[name] = encode(source);
    message("Saved example drafts were too large to migrate. They were not deleted.");
  }
  selected = "seeds.t";
  if (storageAvailable) saveCurrent();
  else saved("Not saved. Export a ZIP to keep your work.");
}

function renderTree() {
  const tree = $("tree");
  tree.replaceChildren();
  const groups = new Map();
  for (const filename of Object.keys(files).sort()) {
    const folder = parent(filename);
    if (!groups.has(folder)) groups.set(folder, []);
    groups.get(folder).push(filename);
  }
  function draw(folder, depth) {
    for (const name of groups.get(folder) || []) {
      const directory = files[name] === null;
      const row = document.createElement("div");
      row.className = "tree-row";
      row.style.paddingInlineStart = Math.min(depth, 8) * 0.55 + "rem";
      if (directory) {
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "tree-toggle";
        toggle.textContent = collapsed.has(name) ? "▸" : "▾";
        toggle.setAttribute("aria-label", (collapsed.has(name) ? "Expand " : "Collapse ") + name);
        toggle.setAttribute("aria-expanded", String(!collapsed.has(name)));
        toggle.onclick = () => {
          if (collapsed.has(name)) collapsed.delete(name);
          else collapsed.add(name);
          renderTree();
        };
        row.append(toggle);
      }
      const button = document.createElement("button");
      button.type = "button";
      button.className = "tree-entry";
      button.textContent = name.slice(name.lastIndexOf("/") + 1) + (directory ? "/" : "");
      button.title = name;
      button.setAttribute("aria-label", directory ? "Folder " + name : name);
      button.setAttribute("aria-pressed", String(name === selected));
      button.onclick = () => {
        selected = name;
        if (directory) collapsed.delete(name);
        render();
        scheduleSave();
        if (!directory && narrow.matches) $("files").open = false;
      };
      row.append(button);
      tree.append(row);
      if (directory && !collapsed.has(name)) draw(name, depth + 1);
    }
  }
  draw("", 0);
  if (tree.childElementCount === 0) tree.textContent = "No files yet.";
}

function render() {
  renderTree();
  const data = files[selected];
  $("filename").textContent = selected ? selected + (data === null ? "/" : "") : "No file open";
  $("remove").disabled = !selected;
  editor.disabled = true;
  editor.value = "";
  if (typeof data === "string") {
    try {
      editor.value = decode(data);
      editor.disabled = false;
    } catch (_) {
      editor.value = "Binary file. It will be preserved in the ZIP.";
    }
  }
  run.disabled = Boolean(activeRun) || editor.disabled || !/\.t$/i.test(selected);
  stop.disabled = !activeRun;
}

function add(directory) {
  const base = selected && files[selected] === null ? selected : parent(selected);
  const name = window.prompt(
    directory ? "Folder path, relative to the workspace root:" : "File path, relative to the workspace root:",
    (base ? base + "/" : "") + (directory ? "folder" : "program.t")
  );
  if (name === null) return;
  try {
    if (!pathOK(name)) throw new Error("Use a relative path, such as lib/helpers.t.");
    if (has(files, name)) throw new Error("That path already exists.");
    const next = Object.assign(Object.create(null), files);
    for (let dir = parent(name); dir; dir = parent(dir)) {
      if (has(next, dir) && next[dir] !== null) throw new Error("A file is in the way: " + dir);
      next[dir] = null;
    }
    next[name] = directory ? null : "";
    validate(next);
    files = next;
    selected = name;
    for (let dir = parent(name); dir; dir = parent(dir)) collapsed.delete(dir);
    message((directory ? "Created folder " : "Created file ") + name + ".");
    render();
    saveCurrent();
    if (!directory) {
      if (narrow.matches) $("files").open = false;
      editor.focus();
    }
  } catch (error) { message(error.message || String(error)); }
}

function removeSelected() {
  if (!selected) return;
  const name = selected;
  const folder = files[name] === null;
  if (!window.confirm("Remove " + name + (folder ? " and everything inside it?" : "?"))) return;
  for (const path of Object.keys(files)) {
    if (path === name || (folder && path.startsWith(name + "/"))) {
      delete files[path];
      collapsed.delete(path);
    }
  }
  selected = choose(files, "");
  message("Removed " + name + ".");
  render();
  saveCurrent();
}

function workerTask(payload, done, transfer = []) {
  const worker = new Worker("./workspace-worker.js?v=workspace1");
  let timer;
  const finish = (error, result) => {
    clearTimeout(timer);
    worker.terminate();
    done(error, result);
  };
  worker.onmessage = ({data}) => finish(data.error, data.result);
  worker.onerror = error => finish(error.message || "Could not start Trinket.");
  timer = setTimeout(() => finish("The operation exceeded 20 seconds and was stopped."), 20000);
  try {
    worker.postMessage(payload, transfer);
  } catch (error) {
    clearTimeout(timer);
    worker.terminate();
    throw error;
  }
  return () => {
    clearTimeout(timer);
    worker.terminate();
  };
}

function runProgram() {
  if (run.disabled) return;
  const filename = selected;
  $("status").textContent = "Running " + filename;
  $("output").textContent = "";
  try {
    activeRun = workerTask({op: "run", files, file: filename}, (error, result) => {
      activeRun = undefined;
      if (error) {
        $("status").textContent = "Could not run";
        $("output").textContent = error;
      } else {
        const {status, output, errors} = result;
        $("status").textContent = status === 0 ? "Finished" : "Exit " + status;
        $("output").textContent = (output + (errors && output && !output.endsWith("\n") ? "\n" : "") + errors) || "(No output.)";
      }
      run.disabled = editor.disabled || !/\.t$/i.test(selected);
      stop.disabled = true;
    });
    run.disabled = true;
    stop.disabled = false;
  } catch (error) {
    $("status").textContent = "Could not run";
    $("output").textContent = error.message;
  }
}

function busy(on) {
  archiveBusy = on;
  $("export").disabled = $("import").disabled = on;
}

function exportZIP() {
  if (archiveBusy) return;
  busy(true);
  message("Preparing ZIP…");
  try {
    workerTask({op: "export", files}, (error, result) => {
      busy(false);
      if (error) { message("Export failed: " + error); return; }
      if (downloadURL) URL.revokeObjectURL(downloadURL);
      downloadURL = URL.createObjectURL(new Blob([result.data], {type: "application/zip"}));
      const link = $("zip-download");
      link.href = downloadURL;
      link.hidden = false;
      link.click();
      message("Workspace ZIP is ready. Tap Save ZIP if the download did not start.");
    });
  } catch (error) { busy(false); message("Export failed: " + error.message); }
}

async function importZIP(file) {
  if (!file || archiveBusy) return;
  if (file.size > archiveLimit) { message("ZIP exceeds 3 MiB. Workspace unchanged."); return; }
  busy(true);
  message("Checking ZIP…");
  try {
    const data = new Uint8Array(await file.arrayBuffer());
    workerTask({op: "import", data}, (error, result) => {
      busy(false);
      if (error) { message("Restore failed: " + error + " Workspace unchanged."); return; }
      try {
        const next = Object.assign(Object.create(null), result.files);
        validate(next);
        if (!window.confirm("Replace every file and folder in this workspace with " + file.name + "?")) {
          message("Restore canceled. Workspace unchanged.");
          return;
        }
        const nextSelected = choose(next, "");
        // Save the complete replacement first. Failure leaves the old model intact.
        storeWorkspace(next, nextSelected);
        clearTimeout(pendingSave);
        pendingSave = undefined;
        files = next;
        selected = nextSelected;
        collapsed.clear();
        saved("Saved in this browser");
        if (activeRun) stop.click();
        render();
        $("output").textContent = "Open a .t file and tap Run.";
        $("status").textContent = "Ready";
        message("Restored " + file.name + ". Previous workspace files were replaced.");
      } catch (failure) {
        message("Restore failed: " + failure.message + " Workspace unchanged.");
      }
    }, [data.buffer]);
  } catch (error) { busy(false); message("Restore failed: " + error.message + " Workspace unchanged."); }
}

initialize();
if (narrow.matches) $("files").open = false;
render();
editor.addEventListener("input", () => {
  if (editor.disabled) return;
  const before = files[selected];
  files[selected] = encode(editor.value);
  try {
    validate(files);
    scheduleSave();
  } catch (error) {
    files[selected] = before;
    editor.value = decode(before);
    message(error.message);
  }
});
editor.addEventListener("blur", () => { if (pendingSave !== undefined) saveCurrent(); });
addEventListener("pagehide", () => { if (pendingSave !== undefined) saveCurrent(); });
addEventListener("storage", event => {
  if ((event.key === key || event.key === null) && event.newValue !== lastRecord) {
    saved("Changed in another tab");
    message("Export any edits from this tab before reloading.");
  }
});
$("new-file").onclick = () => add(false);
$("new-folder").onclick = () => add(true);
$("remove").onclick = removeSelected;
run.onclick = runProgram;
stop.onclick = () => {
  if (activeRun) activeRun();
  activeRun = undefined;
  run.disabled = editor.disabled || !/\.t$/i.test(selected);
  stop.disabled = true;
  $("status").textContent = "Stopped";
  $("output").textContent = "Run stopped. Workspace files were not changed.";
};
$("export").onclick = exportZIP;
$("import").onclick = () => $("zip").click();
$("zip").onchange = () => {
  const file = $("zip").files[0];
  $("zip").value = "";
  importZIP(file);
};
editor.addEventListener("keydown", event => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    runProgram();
  }
});
