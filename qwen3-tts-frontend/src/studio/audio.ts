const TARGET_RATE = 44100

function encodeWav(buffer: AudioBuffer): Blob {
  const channels = buffer.numberOfChannels
  const length = buffer.length
  const mono = new Float32Array(length)
  for (let channel = 0; channel < channels; channel += 1) {
    const data = buffer.getChannelData(channel)
    for (let i = 0; i < length; i += 1) mono[i] += data[i] / channels
  }
  const pcm = new Int16Array(length)
  for (let i = 0; i < length; i += 1) {
    const value = Math.max(-1, Math.min(1, mono[i]))
    pcm[i] = value < 0 ? value * 0x8000 : value * 0x7fff
  }
  const header = new ArrayBuffer(44)
  const view = new DataView(header)
  const writeString = (offset: number, text: string) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i))
  }
  writeString(0, 'RIFF')
  view.setUint32(4, 36 + pcm.byteLength, true)
  writeString(8, 'WAVE')
  writeString(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, TARGET_RATE, true)
  view.setUint32(28, TARGET_RATE * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  writeString(36, 'data')
  view.setUint32(40, pcm.byteLength, true)
  return new Blob([header, pcm], { type: 'audio/wav' })
}

/** Decode any browser-supported audio file and return a mono 44.1 kHz WAV. */
export async function fileToWav(file: File): Promise<Blob> {
  const arrayBuffer = await file.arrayBuffer()
  const context = new AudioContext()
  try {
    const decoded = await context.decodeAudioData(arrayBuffer.slice(0))
    const frames = Math.max(1, Math.ceil(decoded.duration * TARGET_RATE))
    const offline = new OfflineAudioContext(1, frames, TARGET_RATE)
    const source = offline.createBufferSource()
    source.buffer = decoded
    source.connect(offline.destination)
    source.start(0)
    const rendered = await offline.startRendering()
    return encodeWav(rendered)
  } finally {
    void context.close()
  }
}

export function formatTime(seconds: number): string {
  const value = Math.max(0, seconds || 0)
  const minutes = Math.floor(value / 60)
  const rest = value - minutes * 60
  return `${String(minutes).padStart(2, '0')}:${rest.toFixed(2).padStart(5, '0')}`
}

export function formatShort(seconds: number): string {
  const value = Math.max(0, seconds || 0)
  const minutes = Math.floor(value / 60)
  const rest = Math.floor(value % 60)
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
}

export function snap(value: number, step = 0.05): number {
  return Math.round(value / step) * step
}
