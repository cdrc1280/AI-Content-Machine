const SIZE = 320;

/** Crops to the middle square and shrinks, so any phone photo fits the 2 MB limit. Also drops its location data. */
export async function squarePhoto(file: File): Promise<Blob> {
  const image = await createImageBitmap(file).catch(() => {
    throw new Error("This file could not be read as a photo. Use a JPG, PNG or WebP.");
  });
  const side = Math.min(image.width, image.height);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = SIZE;
  const context = canvas.getContext("2d");
  if (context) {
    context.fillStyle = "white"; // JPEG has no transparency
    context.fillRect(0, 0, SIZE, SIZE);
    context.drawImage(image, (image.width - side) / 2, (image.height - side) / 2, side, side, 0, 0, SIZE, SIZE);
  }
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("The photo could not be resized."))), "image/jpeg", 0.9),
  );
}
