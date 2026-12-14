export type Box = { label: string; box_2d: number[]; severity: string };

// where the image really shows inside the box when using object-contain
export function getImageRect(naturalW: number, naturalH: number, clientW: number, clientH: number) {
  const scale = Math.min(clientW / naturalW, clientH / naturalH);
  const width = naturalW * scale;
  const height = naturalH * scale;
  return { left: (clientW - width) / 2, top: (clientH - height) / 2, width, height };
}

// [ymin, xmin, ymax, xmax] on 0-1000 -> pixels on the screen
export function toPixels(box2d: number[], naturalW: number, naturalH: number, clientW: number, clientH: number) {
  const rect = getImageRect(naturalW, naturalH, clientW, clientH);
  const [ymin, xmin, ymax, xmax] = box2d;
  return [
    rect.top + (ymin / 1000) * rect.height,
    rect.left + (xmin / 1000) * rect.width,
    rect.top + (ymax / 1000) * rect.height,
    rect.left + (xmax / 1000) * rect.width,
  ];
}
