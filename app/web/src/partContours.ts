// Generated masks encode each horizontal pixel run as a separate rectangle.
// Link the exposed edges into rings so the browser can stroke the perimeter once.
type Point = { x: number; y: number };

export function traceRuns(path: string): string | undefined {
  const run = /M(\d+),(\d+)h(\d+)v1h-\3z/gy;
  const points: Point[] = [];
  const rows = new Map<number, number[]>();
  const links: number[] = [];

  function endpoint(x: number, y: number) {
    const index = points.push({ x, y }) - 1;
    const row = rows.get(y);
    if (row) row.push(index);
    else rows.set(y, [index]);
  }

  while (run.lastIndex < path.length) {
    const match = run.exec(path);
    if (!match) return undefined;
    const x = Number(match[1]), y = Number(match[2]), end = x + Number(match[3]);
    // Consecutive pairs are the two endpoints of each vertical edge.
    endpoint(x, y);
    endpoint(x, y + 1);
    endpoint(end, y);
    endpoint(end, y + 1);
  }
  for (const row of rows.values()) {
    row.sort((a, b) => points[a].x - points[b].x);
    for (let i = 0; i < row.length; i += 2) {
      const a = row[i], b = row[i + 1];
      links[a] = b;
      links[b] = a;
    }
  }
  const rings: string[] = [];
  for (let start = 0; start < points.length; start += 2) {
    if (links[start] === -1) continue;
    const ring = [points[start]];
    let i = start;
    do {
      const other = i ^ 1;
      const next = links[other];
      links[i] = links[other] = -1;
      ring.push(points[other]);
      if (points[next].x !== points[other].x) ring.push(points[next]);
      i = next;
    } while (i !== start);
    const vertices = simplify(ring);
    const outline = vertices.length >= 3 ? vertices : ring;
    rings.push('M' + outline.map(p => p.x + ',' + p.y).join('L') + 'Z');
  }
  return rings.join('') || undefined;
}

// Douglas-Peucker simplification removes pixel steps without rounding corners.
function simplify(ring: Point[]) {
  const last = ring.length - 1;
  // Thin strips need a tighter tolerance than broad, flat faces.
  let twiceArea = 0, perimeter = 0;
  for (let i = 0; i < last; i++) {
    const a = ring[i], b = ring[i + 1];
    twiceArea += a.x * b.y - b.x * a.y;
    perimeter += Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
  }
  const tolerance = Math.min(1.15, Math.abs(twiceArea) / (perimeter * 8));
  const keep = new Set([0]);
  const stack = [[0, last]];
  while (stack.length) {
    const [from, to] = stack.pop()!;
    const a = ring[from], b = ring[to];
    const dx = b.x - a.x, dy = b.y - a.y;
    const length2 = dx * dx + dy * dy;
    let max = tolerance ** 2, split = -1;
    for (let i = from + 1; i < to; i++) {
      const x = ring[i].x - a.x, y = ring[i].y - a.y;
      const t = length2 ? Math.max(0, Math.min(1, (x * dx + y * dy) / length2)) : 0;
      const distance = (x - t * dx) ** 2 + (y - t * dy) ** 2;
      if (distance > max) { max = distance; split = i; }
    }
    if (split !== -1) {
      keep.add(split);
      stack.push([from, split], [split, to]);
    }
  }
  return ring.filter((_, index) => keep.has(index));
}
