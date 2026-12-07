/* Mic -> 16 kHz mono PCM16 chunks for the live voice relay. Runs in the audio thread.
   Resamples from the context rate (usually 48 kHz) by box-averaging, which also low-passes enough for speech. */
class Pcm16Downsampler extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.out = new Int16Array(1024);      // 64 ms per chunk
    this.n = 0; this.pos = 0; this.sum = 0; this.cnt = 0; this.peak = 0;
  }
  process(inputs) {
    const x = inputs[0] && inputs[0][0];
    if (!x) return true;
    for (let i = 0; i < x.length; i++) {
      this.sum += x[i]; this.cnt++; this.pos += 1;
      if (this.pos >= this.ratio) {
        this.pos -= this.ratio;
        const v = Math.max(-1, Math.min(1, this.sum / this.cnt));
        this.peak = Math.max(this.peak, Math.abs(v));
        this.out[this.n++] = v < 0 ? v * 0x8000 : v * 0x7fff;
        this.sum = 0; this.cnt = 0;
        if (this.n === this.out.length) {
          this.port.postMessage({ pcm: this.out.buffer.slice(0), level: this.peak });
          this.n = 0; this.peak = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor("pcm16-downsampler", Pcm16Downsampler);
