// Python without the outside world: no files of the user, no internet, a limit for memory and for what it prints.
import {loadPyodide} from "./pyodide.mjs"

const MOST_MEMORY = 384 * 1024 * 1024, MOST_OUTPUT = 20000
const grow = WebAssembly.Memory.prototype.grow
WebAssembly.Memory.prototype.grow = function (pages) {
  if (this.buffer.byteLength + pages * 65536 > MOST_MEMORY) throw new RangeError("The playground is full")
  return grow.call(this, pages)
}
const tell = self.postMessage.bind(self)

self.onmessage = async ({data}) => {
  self.onmessage = null
  let out = "", told = 0
  const decoder = new TextDecoder()
  const write = bytes => {
    if (out.length < MOST_OUTPUT) out += decoder.decode(bytes, {stream: true})
    if (Date.now() - told > 200) { told = Date.now(); tell({out}) }
    return bytes.length
  }
  let python
  try {
    python = await loadPyodide({indexURL: new URL(".", self.location.href).href})
    python.setStdout({write})
    python.setStderr({write: bytes => bytes.length})
    python.setStdin({stdin: () => null}) // Nobody is there to type
    // Waiting is skipped, so a countdown takes no time
    python.runPython("import time as _t\n_t.sleep = lambda seconds: None\ndel _t")
  } catch (e) { return tell({kind: "no room", out: "", error: String(e)}) }
  // The page may only load its own files anyway. This takes away the tools too
  for (const name of ["fetch", "XMLHttpRequest", "WebSocket", "WebSocketStream", "WebTransport", "EventSource", "Worker", "SharedWorker", "importScripts", "indexedDB", "caches",
                      "BroadcastChannel", "postMessage", "Notification", "FontFace", "RTCPeerConnection"])
    for (let owner = self; owner; owner = Object.getPrototypeOf(owner))
      if (Object.hasOwn(owner, name)) try { Object.defineProperty(owner, name, {value: undefined, configurable: false}) } catch {}
  try { Object.defineProperty(navigator, "storage", {value: undefined}) } catch {}
  tell("ready")
  let kind = "ok", error = ""
  try { python.runPython(data.code, {filename: "program.py"}) }
  catch (e) {
    error = String(e.message || e)
    kind = /^EOFError/m.test(error) ? "typing" : /^SystemExit(?:: (?:0|None))?\s*$/m.test(error) ? "ok" : "error"
  }
  out += decoder.decode()
  tell({kind, out, error})
}
