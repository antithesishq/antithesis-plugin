// There's no JavaScript SDK. Like the other SDKs, this sends assertions to libvoidstar when it can
// load it, and otherwise writes them as JSON lines, as the fallback SDK says. libvoidstar sends
// buffered coverage only on a flush, and an SDK flushes after each assertion.
const fs = require('fs');
const path = require('path');
const ms = require('ms');

const REACHABLES = [
  ['node started', 'main'],
  ['node branch 0', 'step'],
  ['node branch 1', 'step'],
  ['node branch 2', 'step'],
];
const hit = new Set();

// Returns a function that sends one JSON line, or null when there is nowhere to send it.
function output() {
  try {
    const lib = require('koffi').load('/usr/lib/libvoidstar.so');
    const jsonData = lib.func('void fuzz_json_data(const char *message, size_t length)');
    const flush = lib.func('void fuzz_flush()');
    return (line) => {
      jsonData(line, Buffer.byteLength(line));
      flush();
    };
  } catch {
    const dir = process.env.ANTITHESIS_OUTPUT_DIR;
    const file = dir ? path.join(dir, 'sdk.jsonl') : process.env.ANTITHESIS_SDK_LOCAL_OUTPUT;
    return file ? (line) => fs.appendFileSync(file, line + '\n') : null;
  }
}
const send = output();

function emit(message, fn, wasHit) {
  if (!send) return;
  const location = { class: '', function: fn, file: 'worker.js' };
  const assertion = {
    hit: wasHit, must_hit: true, assert_type: 'reachability', display_type: 'Reachable',
    message, condition: true, id: message, location,
  };
  send(JSON.stringify({ antithesis_assert: assertion }));
}

// Writes the first hit of a message that REACHABLES lists.
function reachable(message) {
  const entry = REACHABLES.find(([m]) => m === message);
  if (entry && !hit.has(message)) {
    hit.add(message);
    emit(message, entry[1], true);
  }
}

function step(i) {
  switch (i % 3) {
    case 0:
      reachable('node branch 0');
      break;
    case 1:
      reachable('node branch 1');
      break;
    default:
      reachable('node branch 2');
  }
}

// Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
for (const [message, fn] of REACHABLES) emit(message, fn, false);
reachable('node started');
const n = Number(process.env.ITERATIONS || 0);
let i = 0;
const timer = setInterval(() => {
  step(i);
  i += 1;
  if (n && i >= n) clearInterval(timer);
}, ms('50ms'));
