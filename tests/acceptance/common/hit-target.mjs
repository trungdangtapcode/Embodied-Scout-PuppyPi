/** Use actual browser hit testing so visible but covered controls fail. */
export function hitTarget(locator) {
  return locator.evaluate(node => {
    const { x, y, width, height } = node.getBoundingClientRect();
    const hit = document.elementFromPoint(x + width / 2, y + height / 2);
    const reachable = node.contains(hit);
    return { x, y, width, height, reachable, blocker: reachable ? null : hit?.className ?? null };
  });
}
