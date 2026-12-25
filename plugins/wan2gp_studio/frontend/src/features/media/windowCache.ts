// Windowed page cache (hard cap of maxPages pages) + pure virtual DOM window math.

export const PAGE = 200;
export const MAX_WINDOW_PAGES = 3;

export class PageWindowCache<T> {
  private pages = new Map<number, T[]>();
  readonly pageSize: number;
  readonly maxPages: number;
  private focusPage = 0;

  constructor(pageSize = PAGE, maxPages = MAX_WINDOW_PAGES) {
    this.pageSize = pageSize;
    this.maxPages = Math.max(1, maxPages);
  }

  get sizeInPages(): number {
    return this.pages.size;
  }

  get itemCount(): number {
    let total = 0;
    for (const items of this.pages.values()) total += items.length;
    return total;
  }

  clear(): void {
    this.pages.clear();
    this.focusPage = 0;
  }

  getPage(pageIndex: number): T[] | undefined {
    return this.pages.get(pageIndex);
  }

  getItem(index: number): T | undefined {
    const pageIndex = Math.floor(index / this.pageSize);
    const page = this.pages.get(pageIndex);
    if (!page) return undefined;
    return page[index - pageIndex * this.pageSize];
  }

  // Pages required to render visible indices (inclusive range [startIdx, endIdx]).
  missingPagesForRange(startIdx: number, endIdx: number): number[] {
    if (startIdx > endIdx || endIdx < 0) return [];
    const firstPage = Math.max(0, Math.floor(startIdx / this.pageSize));
    const lastPage = Math.max(firstPage, Math.floor(Math.max(0, endIdx) / this.pageSize));
    const needed: number[] = [];
    for (let p = firstPage; p <= lastPage; p++) {
      if (!this.pages.has(p)) needed.push(p);
    }
    return needed;
  }

  putPage(pageIndex: number, items: T[], focusPage: number = pageIndex): void {
    this.focusPage = Math.max(0, focusPage);
    this.pages.set(pageIndex, items);
    this.evict();
  }

  setFocus(pageIndex: number): void {
    this.focusPage = Math.max(0, pageIndex);
    this.evict();
  }

  private evict(): void {
    if (this.pages.size <= this.maxPages) return;
    const ranked = Array.from(this.pages.keys()).sort((a, b) => {
      const da = Math.abs(a - this.focusPage);
      const db = Math.abs(b - this.focusPage);
      return da !== db ? da - db : a - b;
    });
    for (const key of ranked.slice(this.maxPages)) this.pages.delete(key);
  }
}

export interface VirtualWindow {
  startRow: number;
  endRow: number; // inclusive; -1 when empty
  totalRows: number;
  totalHeight: number;
  startIndex: number;
  endIndex: number; // inclusive of last rendered item index (capped by totalItems)
}

export function columnsForWidth(width: number): number {
  // Only 2, 4 or 5 so PAGE=200 always splits into whole rows (40, 50 or 25 rows).
  if (width < 620) return 2;
  if (width < 1020) return 4;
  return 5;
}

export function computeVirtualWindow(
  scrollTop: number,
  viewportHeight: number,
  rowHeight: number,
  totalItems: number,
  columns: number,
  overscanRows = 1,
): VirtualWindow {
  const safeCols = Math.max(1, Math.floor(columns));
  const totalRows = Math.ceil(Math.max(0, totalItems) / safeCols);
  if (totalRows === 0) {
    return { startRow: 0, endRow: -1, totalRows: 0, totalHeight: 0, startIndex: 0, endIndex: -1 };
  }
  const safeScroll = Math.max(0, Math.min(scrollTop, Math.max(0, totalRows * rowHeight - viewportHeight)));
  const firstVisibleRow = Math.floor(safeScroll / rowHeight);
  const lastVisibleRow = Math.min(totalRows - 1, Math.ceil((safeScroll + viewportHeight) / rowHeight) - 1);
  const startRow = Math.max(0, firstVisibleRow - overscanRows);
  const endRow = Math.min(totalRows - 1, Math.max(firstVisibleRow, lastVisibleRow) + overscanRows);
  return {
    startRow,
    endRow,
    totalRows,
    totalHeight: totalRows * rowHeight,
    startIndex: startRow * safeCols,
    endIndex: Math.min(totalItems - 1, (endRow + 1) * safeCols - 1),
  };
}
