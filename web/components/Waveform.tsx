"use client";

import { useEffect, useRef } from "react";

export function Waveform({ analyser, active }: { analyser: AnalyserNode | null; active: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    let frame = 0;
    const draw = () => {
      const width = canvas.width;
      const height = canvas.height;
      ctx.clearRect(0, 0, width, height);
      ctx.strokeStyle = active ? "#FF9F43" : "#5CC8E8";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      if (active && analyser) {
        const data = new Uint8Array(analyser.fftSize);
        analyser.getByteTimeDomainData(data);
        const step = Math.max(1, Math.floor(data.length / width));
        for (let x = 0; x < width; x += 1) {
          const value = data[x * step] ?? 128;
          const y = ((value - 128) / 128) * (height * 0.45) + height / 2;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
      } else {
        ctx.moveTo(0, height / 2);
        ctx.lineTo(width, height / 2);
      }
      ctx.stroke();
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [analyser, active]);

  return <canvas ref={ref} width={560} height={72} className="h-16 w-full" aria-hidden="true" />;
}

export function DecorativeWave() {
  return (
    <div className="flex h-12 items-center gap-1" aria-hidden="true">
      {Array.from({ length: 28 }).map((_, index) => (
        <span
          key={index}
          className="wave-bar inline-block w-1 bg-saffron"
          style={{ height: `${10 + ((index * 17) % 28)}px`, animationDelay: `${index * 0.05}s` }}
        />
      ))}
    </div>
  );
}
