import { useEffect, useRef } from 'react'

interface WaveformProps {
  peaks?: number[]
  trimStart: number
  trimEnd: number
  sourceDuration: number
  color: string
  height?: number
}

export function Waveform({ peaks, trimStart, trimEnd, sourceDuration, color, height = 44 }: WaveformProps) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    if (!canvas) return
    const parent = canvas.parentElement
    if (!parent) return
    function paint(canvas: HTMLCanvasElement, width: number) {
      if (width <= 0) return
      const dpr = window.devicePixelRatio || 1
      canvas.width = Math.max(1, Math.floor(width * dpr))
      canvas.height = Math.max(1, Math.floor(height * dpr))
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      const context = canvas.getContext('2d')
      if (!context) return
      context.scale(dpr, dpr)
      context.clearRect(0, 0, width, height)
      if (!peaks || peaks.length === 0) {
        context.strokeStyle = color
        context.globalAlpha = 0.5
        context.beginPath()
        context.moveTo(0, height / 2)
        context.lineTo(width, height / 2)
        context.stroke()
        return
      }
      const startRatio = sourceDuration > 0 ? Math.min(1, trimStart / sourceDuration) : 0
      const endRatio = sourceDuration > 0 ? Math.max(0, 1 - trimEnd / sourceDuration) : 1
      const from = Math.floor(startRatio * peaks.length)
      const to = Math.max(from + 1, Math.ceil(endRatio * peaks.length))
      const slice = peaks.slice(from, to)
      if (slice.length === 0) return
      const barWidth = width / slice.length
      context.fillStyle = color
      slice.forEach((peak, index) => {
        const barHeight = Math.max(1, peak * (height - 8))
        const x = index * barWidth
        const y = (height - barHeight) / 2
        context.fillRect(x, y, Math.max(1, barWidth - 0.5), barHeight)
      })
    }
    const resize = new ResizeObserver(() => paint(canvas, parent.clientWidth))
    const visible = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) resize.observe(parent)
        else {
          resize.disconnect()
          canvas.width = 0
        }
      },
      { rootMargin: '200px' },
    )
    visible.observe(parent)
    return () => {
      resize.disconnect()
      visible.disconnect()
    }
  }, [peaks, trimStart, trimEnd, sourceDuration, color, height])

  return <canvas ref={ref} className="pointer-events-none absolute inset-0 opacity-90" />
}
