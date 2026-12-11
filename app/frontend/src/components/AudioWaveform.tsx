import { useEffect, useRef } from "react";

interface AudioWaveformProps {
  stream: MediaStream | null;
  active: boolean;
  height?: number;
}

export function AudioWaveform({ stream, active, height = 52 }: AudioWaveformProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let audioCtx: AudioContext | null = null;
    let analyser: AnalyserNode | null = null;
    let dataArray: Uint8Array<ArrayBuffer> | null = null;

    if (active && stream && stream.getAudioTracks().length > 0) {
      try {
        audioCtx = new AudioContext();
        const source = audioCtx.createMediaStreamSource(stream);
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 128;
        source.connect(analyser);
        dataArray = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount));
      } catch {
        analyser = null;
      }
    }

    const barCount = 36;
    let phase = 0;

    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      if (canvas.width !== Math.floor(rect.width * dpr) || canvas.height !== Math.floor(height * dpr)) {
        canvas.width = Math.max(1, Math.floor(rect.width * dpr));
        canvas.height = Math.max(1, Math.floor(height * dpr));
      }

      ctx.save();
      ctx.scale(dpr, dpr);
      const w = rect.width;
      const h = height;
      ctx.clearRect(0, 0, w, h);

      const grad = ctx.createLinearGradient(0, 0, w, 0);
      grad.addColorStop(0, "#6366f1");
      grad.addColorStop(0.5, "#a855f7");
      grad.addColorStop(1, "#06b6d4");
      ctx.fillStyle = grad;

      if (analyser && dataArray) {
        analyser.getByteFrequencyData(dataArray);
      }

      const gap = 4;
      const barWidth = Math.max(2.5, (w - gap * (barCount - 1)) / barCount);
      phase += active ? 0.11 : 0.035;

      for (let i = 0; i < barCount; i++) {
        let amp = 0.12;
        if (analyser && dataArray) {
          const idx = Math.min(dataArray.length - 1, Math.floor((i / barCount) * dataArray.length * 0.75));
          amp = Math.max(0.12, dataArray[idx] / 255);
        } else if (active) {
          amp = 0.24 + 0.55 * Math.abs(Math.sin(phase + i * 0.42)) * Math.abs(Math.cos(phase * 0.6 + i * 0.18));
        } else {
          amp = 0.1 + 0.08 * Math.sin(phase + i * 0.35);
        }

        const barH = Math.max(4, amp * (h - 8));
        const x = i * (barWidth + gap);
        const y = (h - barH) / 2;
        const r = Math.min(barWidth / 2, 4);

        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barH, r);
        ctx.globalAlpha = active ? 0.92 : 0.32;
        ctx.fill();
      }

      ctx.restore();
      rafId = requestAnimationFrame(draw);
    };

    rafId = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(rafId);
      if (audioCtx) {
        audioCtx.close().catch(() => {});
      }
    };
  }, [stream, active, height]);

  return (
    <canvas
      ref={canvasRef}
      style={{ width: "100%", height }}
      className="block rounded-xl"
    />
  );
}
