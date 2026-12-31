import { describe, expect, it } from "vitest";
import { dur, spring, stagger } from "./motion";

describe("motion tokens", () => {
  it("exposes ordered durations", () => {
    expect(dur.fast).toBeLessThan(dur.base);
    expect(dur.base).toBeLessThan(dur.page);
  });

  it("defines spring presets", () => {
    expect(spring.snappy.type).toBe("spring");
    expect(stagger.maxItems).toBe(12);
  });
});
