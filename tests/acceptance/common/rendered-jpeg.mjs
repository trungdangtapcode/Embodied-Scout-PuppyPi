export function renderedJpegDigest(image) {
  return image.evaluate(async node => {
    await node.decode();
    const response = await fetch(node.currentSrc, { cache: "no-store" });
    if (!response.ok || response.headers.get("content-type") !== "image/jpeg")
      throw new Error(`Rendered JPEG request returned ${response.status}`);
    const digest = await crypto.subtle.digest("SHA-256", await response.arrayBuffer());
    return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
  });
}
