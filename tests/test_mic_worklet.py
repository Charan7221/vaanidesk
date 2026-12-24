"""The browser mic resampler (static/mic-worklet.js), run in Node with a stub AudioWorklet.

Regression: when the read position landed on a block's last sample, the next block read ch[-1]
(undefined), producing a 0 sample (a click) and a NaN level every few blocks.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

WORKLET = Path(__file__).resolve().parent.parent / "static" / "mic-worklet.js"

HARNESS = r"""
const fs = require("fs");
const [file, rate, blocks] = [process.argv[1], Number(process.argv[2]), Number(process.argv[3])];
let Proc;
globalThis.sampleRate = rate;
globalThis.AudioWorkletProcessor = class { constructor() { this.port = { postMessage: (m) => out.push(m) }; } };
globalThis.registerProcessor = (_, cls) => { Proc = cls; };
const out = [];
eval(fs.readFileSync(file, "utf8"));
const p = new Proc();
let t = 0;
for (let b = 0; b < blocks; b++) {
  const ch = new Float32Array(128);
  // DC offset + tone: the signal never crosses zero, so a 0 sample can only be a bug
  for (let i = 0; i < 128; i++, t++) ch[i] = 0.5 + 0.2 * Math.sin(2 * Math.PI * 440 * t / rate);
  p.process([[ch]]);
}
let zeros = 0, samples = 0, badLevels = 0;
for (const m of out) {
  const pcm = new Int16Array(m.pcm);
  samples += pcm.length;
  for (const v of pcm) if (v === 0) zeros++;
  if (!Number.isFinite(m.level)) badLevels++;
}
console.log(JSON.stringify({ zeros, samples, badLevels, input: blocks * 128 }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
@pytest.mark.parametrize("rate", [48000, 44100])
def test_resampler_has_no_gaps_between_blocks(rate):
    r = subprocess.run(["node", "-e", HARNESS, str(WORKLET), str(rate), "400"],
                       capture_output=True, text=True, timeout=30, check=True)
    res = json.loads(r.stdout)
    assert res["zeros"] == 0
    assert res["badLevels"] == 0
    expected = res["input"] * 16000 / rate  # every input second becomes 16000 output samples
    assert abs(res["samples"] - expected) <= 640 + 2  # only the unfinished last 40 ms frame is held back
