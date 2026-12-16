// Volume bars on the chart: keep normal bars readable when a few are giant (like the 4:00 PM
// closing auction), by cutting those few at a cap instead of letting them set the scale.

/** The cap: the 98th-percentile bar with 50% headroom (Infinity when there is nothing to cap). */
export function volumeCap(volumes: readonly number[], percentile = 0.98, headroom = 1.5): number {
  if (volumes.length === 0) return Infinity
  const sorted = [...volumes].sort((a, b) => a - b)
  const cap = sorted[Math.floor(percentile * (sorted.length - 1))] * headroom
  return cap > 0 ? cap : Infinity
}

/** The bars with any value above the cap cut to the cap; other bars are returned unchanged. */
export function capVolumes<T extends { value: number }>(bars: readonly T[]): T[] {
  const cap = volumeCap(bars.map((bar) => bar.value))
  return bars.map((bar) => (bar.value > cap ? { ...bar, value: cap } : bar))
}
