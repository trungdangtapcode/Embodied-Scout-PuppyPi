import { expect, button } from "../support/browser.mjs";

export async function captureReferenceCrops(page, robotApi, boxes) {
  const pending = page.waitForResponse(response =>
    response.url() === robotApi + "/captures" && response.request().method() === "POST");
  await button(page, "Capture").click();
  const response = await pending;
  expect(response.status()).toBe(201);
  const capture = await response.json();
  const frame = await page.request.get(robotApi + "/recordings/" + capture.id + "/frames/0");
  let jpeg;
  try {
    expect(frame.status()).toBe(200);
    jpeg = await frame.body();
  } finally {
    await frame.dispose();
  }
  const cropped = await page.evaluate(async ({ encoded, boxes }) => {
    const image = new Image();
    image.src = "data:image/jpeg;base64," + encoded;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 100;
    const ctx = canvas.getContext("2d");
    const { naturalWidth: width, naturalHeight: height } = image;
    return boxes.map(([x, y, w, h]) => {
      ctx.drawImage(image, width * x, height * y, width * w, height * h, 0, 0, 100, 100);
      const centreRgb = [...ctx.getImageData(50, 50, 1, 1).data].slice(0, 3);
      return { png: canvas.toDataURL("image/png").split(",")[1], centreRgb };
    });
  }, { encoded: jpeg.toString("base64"), boxes });
  return { capture, jpeg, crops: cropped.map(({ png, centreRgb }) => ({
    bytes: Buffer.from(png, "base64"), centreRgb,
  })) };
}
