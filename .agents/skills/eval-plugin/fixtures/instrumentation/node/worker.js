// There's no JavaScript SDK, so this writes assertions as JSON lines, as the fallback SDK says.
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
const dir = process.env.ANTITHESIS_OUTPUT_DIR;
const sdkPath = dir ? path.join(dir, 'sdk.jsonl') : process.env.ANTITHESIS_SDK_LOCAL_OUTPUT;

function emit(message, fn, wasHit) {
  if (!sdkPath) return;
  const location = { class: '', function: fn, file: 'worker.js' };
  const assertion = {
    hit: wasHit, must_hit: true, assert_type: 'reachability', display_type: 'Reachable',
    message, condition: true, id: message, location,
  };
  fs.appendFileSync(sdkPath, JSON.stringify({ antithesis_assert: assertion }) + '\n');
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
