// Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
// Resamples the microphone to 16 kHz PCM16 and posts 40 ms chunks.
// The read position is carried between blocks, so 44.1 kHz input does not drift.
class Mic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / 16000;
    this.pos = 0;
    this.last = 0;
    this.out = new Int16Array(640);
    this.n = 0;
  }
  process(inputs) {
    const input = inputs[0][0];
    if (!input) return true;
    // Index -1 is the last sample of the previous block.
    const at = (i) => (i < 0 ? this.last : input[i]);
    while (this.pos < input.length) {
      const i = Math.floor(this.pos);
      const f = this.pos - i;
      const v = at(i - 1) * (1 - f) + at(i) * f;
      this.out[this.n++] = Math.max(-1, Math.min(1, v)) * 32767;
      if (this.n === this.out.length) {
        this.port.postMessage(this.out.buffer, [this.out.buffer]);
        this.out = new Int16Array(640);
        this.n = 0;
      }
      this.pos += this.step;
    }
    this.pos -= input.length;
    this.last = input[input.length - 1];
    return true;
  }
}
registerProcessor("mic", Mic);
