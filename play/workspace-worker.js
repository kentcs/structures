"use strict";

importScripts("./workspace-wasm_exec.js?v=workspace1");

self.onmessage = async ({data}) => {
  try {
    const go = new Go();
    const response = await fetch("./workspace.wasm?v=workspace1");
    if (!response.ok) throw new Error("Could not load Trinket (" + response.status + ").");
    const {instance} = await WebAssembly.instantiate(await response.arrayBuffer(), go.importObject);
    go.run(instance).catch(error => postMessage({error: String(error)}));
    if (typeof self.trinketOperation !== "function") throw new Error("Trinket did not start.");
    const result = self.trinketOperation(data);
    if (result.error) {
      postMessage({error: result.error});
    } else if (result.data) {
      postMessage({result}, [result.data.buffer]);
    } else {
      postMessage({result});
    }
  } catch (error) {
    postMessage({error: error.message || String(error)});
  }
};
