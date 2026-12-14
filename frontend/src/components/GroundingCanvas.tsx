"use client";

import { useEffect, useRef, useState } from "react";
import { Box, toPixels } from "@/lib/scale";

const COLORS: Record<string, string> = { LOW: "#16a34a", MEDIUM: "#f59e0b", HIGH: "#dc2626" };

type Props = { imageUrl: string; boxes: Box[]; showBoxes: boolean };

export default function GroundingCanvas({ imageUrl, boxes, showBoxes }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [hovered, setHovered] = useState<number | null>(null);

  function boxPixels(box: Box) {
    const img = imgRef.current!;
    return toPixels(box.box_2d, img.naturalWidth, img.naturalHeight, img.clientWidth, img.clientHeight);
  }

  function draw() {
    const img = imgRef.current;
    const canvas = canvasRef.current;
    if (!img || !canvas || !img.naturalWidth) return;
    canvas.width = img.clientWidth;
    canvas.height = img.clientHeight;
    const ctx = canvas.getContext("2d")!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!showBoxes) return;

    boxes.forEach((box, i) => {
      const [top, left, bottom, right] = boxPixels(box);
      const color = COLORS[box.severity] || COLORS.MEDIUM;
      ctx.strokeStyle = color;
      ctx.lineWidth = i === hovered ? 5 : 3;
      ctx.strokeRect(left, top, right - left, bottom - top);
      ctx.fillStyle = color;
      ctx.font = "14px sans-serif";
      const text = `${box.label} (${box.severity})`;
      ctx.fillRect(left, Math.max(0, top - 20), ctx.measureText(text).width + 8, 20);
      ctx.fillStyle = "white";
      ctx.fillText(text, left + 4, Math.max(14, top - 6));
    });
  }

  useEffect(() => {
    draw();
    const observer = new ResizeObserver(() => draw());
    if (wrapRef.current) observer.observe(wrapRef.current);
    return () => observer.disconnect();
  });

  function onMove(e: React.MouseEvent<HTMLCanvasElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const index = boxes.findIndex((box) => {
      const [top, left, bottom, right] = boxPixels(box);
      return x >= left && x <= right && y >= top && y <= bottom;
    });
    setHovered(index === -1 ? null : index);
  }

  const info = hovered !== null ? boxes[hovered] : null;

  return (
    <div className="space-y-2">
      <div ref={wrapRef} className="relative h-[60vh] w-full rounded-lg bg-slate-800">
        {imageUrl ? (
          <>
            <img ref={imgRef} src={imageUrl} alt="uploaded" onLoad={draw} className="h-full w-full object-contain" />
            <canvas
              ref={canvasRef}
              onMouseMove={onMove}
              onMouseLeave={() => setHovered(null)}
              className="absolute inset-0"
            />
          </>
        ) : (
          <p className="p-6 text-slate-300">Your photo will show here.</p>
        )}
      </div>
      <div className="h-8 text-sm">
        {info && (
          <span>
            <b>{info.label}</b> box_2d [{info.box_2d.join(", ")}]{" "}
            <span className="rounded px-2 py-0.5 text-white" style={{ background: COLORS[info.severity] }}>
              {info.severity}
            </span>
          </span>
        )}
      </div>
    </div>
  );
}
