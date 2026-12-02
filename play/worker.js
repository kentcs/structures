"use strict";
importScripts("./wasm_exec.js");

self.onmessage = async ({data}) => {
  try {
    const go = new Go();
    const response = await fetch("./trinket.wasm");
    if (!response.ok) throw new Error("Could not load Trinket (" + response.status + ").");
    const {instance} = await WebAssembly.instantiate(await response.arrayBuffer(), go.importObject);
    go.run(instance).catch(error => postMessage({error: String(error)}));
    if (typeof self.runTrinket !== "function") throw new Error("Trinket did not start.");
    const result = self.runTrinket(data.source, data.file);
    postMessage({result});
  } catch (error) {
    postMessage({error: error.message || String(error)});
  }
};
