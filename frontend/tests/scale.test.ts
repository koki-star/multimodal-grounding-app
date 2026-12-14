import { describe, expect, it } from "vitest";
import { toPixels } from "../src/lib/scale";

describe("toPixels", () => {
  it("maps 0-1000 boxes to a 500x500 view", () => {
    expect(toPixels([100, 200, 500, 600], 1000, 1000, 500, 500)).toEqual([50, 100, 250, 300]);
  });

  it("adds the empty bars when the image is wider than the box", () => {
    // 2000x1000 image in a 500x500 box shows as 500x250, starting 125px down
    expect(toPixels([0, 0, 1000, 1000], 2000, 1000, 500, 500)).toEqual([125, 0, 375, 500]);
  });
});
