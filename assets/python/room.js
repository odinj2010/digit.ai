// Runs one program at a time in a worker, which can be ended whatever the program does.
let worker = null, result = null, clock = 0
const room = {
  start(code, seconds) {
    room.stop()
    result = null
    worker = new Worker("worker.js", {type: "module"})
    const done = r => { room.stop(); result = r }
    clock = setTimeout(() => done({kind: "no room", out: "", error: "Python didn't start"}), 60000)
    worker.onerror = e => done({kind: "no room", out: "", error: String(e.message || "Python didn't start")})
    let out = ""
    worker.onmessage = ({data}) => {
      if (data === "ready") {
        clearTimeout(clock)
        clock = setTimeout(() => done({kind: "too long", out, error: ""}), seconds * 1000)
      } else if (data && typeof data.out === "string" && !data.kind) out = data.out.slice(0, 20000)
      else if (data && data.kind) done({kind: String(data.kind), out: String(data.out).slice(0, 20000), error: String(data.error).slice(0, 4000)})
    }
    worker.postMessage({code})
  },
  stop() {
    clearTimeout(clock)
    if (worker) worker.terminate()
    worker = null
  },
  take: () => result && JSON.stringify(result),
}
