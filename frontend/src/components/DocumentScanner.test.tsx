import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import * as api from "../lib/api";
import { DocumentScanner } from "./DocumentScanner";

const originalMediaDevices = navigator.mediaDevices;

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: originalMediaDevices,
  });
});

test("lets users choose a device photo when camera access is denied", async () => {
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: {
      getUserMedia: vi.fn().mockRejectedValue(new Error("Permission denied")),
    },
  });
  vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:processed-photo");
  vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
  vi.stubGlobal(
    "createImageBitmap",
    vi.fn().mockResolvedValue({
      width: 300,
      height: 400,
      close: vi.fn(),
    } as ImageBitmap),
  );
  const processImage = vi
    .spyOn(api, "processDocumentImage")
    .mockResolvedValue({
      image: new Blob(["processed"], { type: "image/jpeg" }),
      detected: true,
    });

  render(
    <DocumentScanner onUseScan={vi.fn()} onCancel={vi.fn()} />,
  );

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Allow camera access",
  );
  const photo = new File(["photo"], "food-label.jpg", { type: "image/jpeg" });
  fireEvent.change(screen.getByLabelText("Choose a photo from your device"), {
    target: { files: [photo] },
  });

  await waitFor(() => {
    expect(processImage).toHaveBeenCalledWith(photo);
    expect(screen.getByRole("button", { name: "Rotate left" })).toBeVisible();
  });
});
