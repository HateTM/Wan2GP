import { describe, expect, it } from "vitest";
import { PAGE, PageWindowCache, columnsForWidth, computeVirtualWindow } from "./windowCache";

describe("PageWindowCache", () => {
  it("never holds more than 3 pages (600 cards) even after scrolling through 50 pages and back", () => {
    const cache = new PageWindowCache<number>(PAGE, 3);
    for (let page = 0; page < 50; page++) {
      cache.putPage(page, Array.from({ length: PAGE }, (_, i) => page * PAGE + i), page);
      expect(cache.sizeInPages).toBeLessThanOrEqual(3);
      expect(cache.itemCount).toBeLessThanOrEqual(600);
    }
    // Scroll far back to the beginning: missing pages are refetched and far pages evicted.
    const missing = cache.missingPagesForRange(0, PAGE * 2 - 1);
    expect(missing.length).toBeGreaterThan(0);
    for (const page of missing) {
      cache.putPage(page, Array.from({ length: PAGE }, (_, i) => page * PAGE + i), 0);
      cache.setFocus(0);
      expect(cache.sizeInPages).toBeLessThanOrEqual(3);
      expect(cache.itemCount).toBeLessThanOrEqual(600);
    }
    expect(cache.getItem(0)).toBe(0);
  });
});

describe("computeVirtualWindow", () => {
  it("renders only visible rows plus small overscan and supports 2000+ items", () => {
    const cols = columnsForWidth(1400); // 5 columns, PAGE=200 divisible by 5
    expect(cols).toBe(5);
    for (const scrollTop of [0, 1500, 15000, 50000]) {
      const win = computeVirtualWindow(scrollTop, 900, 236, 2000, cols, 1);
      const renderedCount = win.endIndex - win.startIndex + 1;
      expect(renderedCount).toBeLessThanOrEqual(35);
      expect(win.totalHeight).toBe(400 * 236);
    }
    const empty = computeVirtualWindow(0, 900, 236, 0, cols);
    expect(empty.endIndex).toBe(-1);
  });
});
