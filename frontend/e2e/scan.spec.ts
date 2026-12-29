import { expect, test } from "@playwright/test";
import { resolve } from "node:path";

test("register, upload, confirm, and view history", async ({ page }) => {
  await page.goto("/register");
  const email = `e2e-${Date.now()}@example.com`;
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Password (8+ characters)").fill("password123");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("button", { name: "Logout" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Password").fill("password123");
  await page.getByRole("button", { name: "Login" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("link", { name: "Scan", exact: true }).click();
  await page.getByLabel("Upload file").setInputFiles({
    name: "invoice.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Milk MFG 01/01/2026 EXP 01/01/2027"),
  });

  await expect(page.getByText("Item 1")).toBeVisible();
  await page.getByLabel("Product name").fill("Milk");
  await page.getByRole("button", { name: "Save 1 item" }).click();

  await expect(page.getByRole("heading", { name: "Import results" })).toBeVisible();
  await page.getByRole("button", { name: "View inventory history" }).click();
  await expect(page).toHaveURL(/\/history$/);
  await expect(page.getByText("Milk")).toBeVisible();
});

test("confirmed image products persist and appear on the dashboard after reload", async ({
  page,
}) => {
  const browserErrors: string[] = [];
  let unauthenticatedSessionChecks = 0;
  page.on("pageerror", (error) => browserErrors.push(error.message));
  page.on("response", (response) => {
    if (
      response.status() === 401 &&
      new URL(response.url()).pathname === "/api/v1/auth/session"
    ) {
      unauthenticatedSessionChecks += 1;
    }
  });
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    if (
      message.text().includes("401 (Unauthorized)") &&
      unauthenticatedSessionChecks > 0
    ) {
      unauthenticatedSessionChecks -= 1;
      return;
    }
    browserErrors.push(message.text());
  });

  const email = `dashboard-${Date.now()}@example.com`;
  const password = "password123";
  const analysisId = crypto.randomUUID();
  const expiryDate = "2027-12-31";
  const response = {
    product_name: "Scanned Cereal",
    batch_number: null,
    quantity: null,
    category: "food",
    mfg_date: null,
    expiry_date: expiryDate,
    source: "printed",
    status: "NOT_EXPIRED",
    raw_text: "Cereal EXP 31/12/2027",
    needs_confirmation: true,
    needs_correction: false,
    items: [],
    invoice_fingerprint: "a".repeat(64),
    product_analysis: {
      analysis_id: analysisId,
      status: "complete",
      product_count: 1,
      as_of_date: new Date().toISOString().slice(0, 10),
      expiring_soon_days: 30,
      products: [
        {
          product_index: 0,
          detected_label: "physical food package",
          detection_confidence: 0.95,
          bounding_box: { x_min: 5, y_min: 5, x_max: 95, y_max: 95 },
          product_name: "Scanned Cereal",
          brand: "Example Foods",
          category: "food",
          mfg_date: null,
          packing_date: null,
          expiry_date: expiryDate,
          best_before_date: null,
          best_before_duration: null,
          batch_number: "LOT-42",
          mrp: 120,
          quantity: "400 g",
          ingredients: null,
          other_information: null,
          expiry_status: "VALID",
          ocr_confidence: 0.9,
          ocr_text: "Example Foods Cereal LOT-42",
        },
      ],
      image_width: 100,
      image_height: 100,
      message: null,
    },
  };

  await page.route("**/api/v1/scans/analyze", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(response),
    }),
  );
  await page.goto("/register");
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Password (8+ characters)").fill(password);
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("link", { name: "Scan", exact: true }).click();
  await page.getByLabel("Upload file").setInputFiles(
    resolve(process.cwd(), "..", "test-images", "aavin-milk.jpeg.jpeg"),
  );
  await expect(page.getByRole("heading", { name: "Product analysis preview" })).toBeVisible();
  await expect(page.getByLabel("Product name")).toHaveValue("Scanned Cereal");

  const saveResponsePromise = page.waitForResponse(
    (saveResponse) =>
      saveResponse.url().endsWith("/products/confirm") &&
      saveResponse.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Confirm & Save" }).click();
  const saveResponse = await saveResponsePromise;
  expect(saveResponse.status()).toBe(200);
  const saved = await saveResponse.json();
  expect(saved).toMatchObject({
    saved_count: 1,
    idempotent: false,
    items: [
      expect.objectContaining({
        product_name: "Scanned Cereal",
        category: "food",
        quantity: "400 g",
      }),
    ],
  });
  expect(saved.items[0].id).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Products saved" })).toBeVisible();

  await page.getByRole("button", { name: "View saved products" }).click();
  await expect(page.getByText("Scanned Cereal")).toBeVisible();
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  const dashboardProduct = page.getByRole("link", { name: /Scanned Cereal/ });
  await expect(dashboardProduct).toContainText("Category: food");
  await expect(dashboardProduct).toContainText("Quantity: 400 g");
  await expect(dashboardProduct).toContainText("Status: Fresh");

  await page.reload();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("link", { name: /Scanned Cereal/ })).toContainText(
    "Quantity: 400 g",
  );
  expect(browserErrors).toEqual([]);

  await page.getByRole("button", { name: "Logout" }).click();
  await expect(page).toHaveURL(/\/login$/);
  const productsAfterLogout = await page.request.get(
    `http://127.0.0.1:${process.env.E2E_API_PORT || "8011"}/api/v1/products`,
  );
  expect(productsAfterLogout.status()).toBe(401);
  await page.reload();
  await expect(page).toHaveURL(/\/login$/);
});

test("small-screen navigation wraps and remains usable", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/register");
  await page.getByPlaceholder("Email").fill(`mobile-${Date.now()}@example.com`);
  await page.getByPlaceholder("Password (8+ characters)").fill("password123");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page.getByRole("link", { name: "Scan", exact: true })).toBeVisible();

  const dimensions = await page.locator("body").evaluate((body) => ({
    viewport: document.documentElement.clientWidth,
    content: body.scrollWidth,
  }));
  expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport);
});

test("mobile camera denial offers a device-photo fallback", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: () => Promise.reject(new DOMException("Permission denied", "NotAllowedError")),
      },
    });
  });
  await page.goto("/register");
  await page.getByPlaceholder("Email").fill(`camera-${Date.now()}@example.com`);
  await page.getByPlaceholder("Password (8+ characters)").fill("password123");
  await page.getByRole("button", { name: "Register" }).click();
  await page.getByRole("link", { name: "Scan", exact: true }).click();
  await page.getByRole("button", { name: "Scan Document" }).click();
  await expect(page.getByRole("alert")).toContainText("Allow camera access");
  await page.getByLabel("Choose a photo from your device").setInputFiles(
    resolve(process.cwd(), "..", "test-images", "aavin-milk.jpeg.jpeg"),
  );
  await expect(page.getByRole("button", { name: "Rotate left" })).toBeVisible();
  const dimensions = await page.locator("body").evaluate((body) => ({
    viewport: document.documentElement.clientWidth,
    content: body.scrollWidth,
  }));
  expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport);
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.getByLabel("Upload file")).toBeAttached();
});

test("real Hershey image is analyzed and only saved after confirmation", async ({
  page,
}) => {
  test.skip(
    process.env.RUN_REAL_IMAGE_E2E !== "1",
    "Set RUN_REAL_IMAGE_E2E=1 to run model-backed real-image validation.",
  );
  test.setTimeout(180_000);

  const email = `real-image-${Date.now()}@example.com`;
  const registerResponsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith("/auth/register") &&
      response.request().method() === "POST",
  );
  await page.goto("/register");
  await page.getByPlaceholder("Email").fill(email);
  await page.getByPlaceholder("Password (8+ characters)").fill("password123");
  await page.getByRole("button", { name: "Register" }).click();
  await registerResponsePromise;
  await page.getByRole("link", { name: "Scan", exact: true }).click();

  const imagePath = resolve(
    process.cwd(),
    "..",
    "test-images",
    "hersheys-cocoa.jpeg.jpeg",
  );
  const hersheyAnalysisResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/scans/analyze") &&
      response.request().method() === "POST",
  );
  await page.getByLabel("Upload file").setInputFiles(imagePath);
  await expect(page.getByRole("heading", { name: "Product analysis preview" })).toBeVisible({
    timeout: 150_000,
  });
  const hersheyResult = await (await hersheyAnalysisResponse).json();
  console.log("Hershey real-image fields:", JSON.stringify({
    count: hersheyResult.product_analysis.product_count,
    product: hersheyResult.product_analysis.products[0],
    warning: hersheyResult.product_analysis.message,
  }));
  expect(hersheyResult.product_analysis.products[0].product_name).toContain("Cocoa");
  expect(hersheyResult.product_analysis.products[0].category).toBe("food");
  expect(hersheyResult.product_analysis.products[0].detected_label).toBe(
    "a physical food product",
  );
  expect(hersheyResult.product_analysis.products[0].brand).toMatch(/^HERSHEY'?S$/i);
  expect(hersheyResult.product_analysis.products[0].batch_number).toBe("H33924K");
  await expect(page.getByText("Detected 1 physical product.")).toBeVisible();
  await expect(page.getByLabel("Packing date")).toHaveValue("2024-12-04");
  await expect(page.getByLabel("Expiry date")).toHaveValue("2025-12-03");

  const apiUrl = `http://127.0.0.1:${process.env.E2E_API_PORT || "8011"}/api/v1/products`;
  const productsBeforeSave = await page.request.get(apiUrl);
  expect((await productsBeforeSave.json()).total).toBe(0);

  await page.getByRole("button", { name: "Edit Details" }).click();
  await page.getByLabel("Product name").fill("Hershey's Cocoa");
  await page.getByRole("button", { name: "Confirm & Save" }).click();
  await expect(page.getByRole("heading", { name: "Products saved" })).toBeVisible();
  const productsAfterSave = await page.request.get(apiUrl);
  expect((await productsAfterSave.json()).total).toBe(1);

  await page.getByRole("button", { name: "View saved products" }).click();
  await expect(page).toHaveURL(/\/history$/);
  await expect(page.getByText("Hershey's Cocoa")).toBeVisible();

  await page.getByRole("link", { name: "Scan", exact: true }).click();
  const aavinAnalysisResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/scans/analyze") &&
      response.request().method() === "POST",
  );
  await page.getByLabel("Upload file").setInputFiles(
    resolve(process.cwd(), "..", "test-images", "aavin-milk.jpeg.jpeg"),
  );
  await expect(page.getByRole("heading", { name: "Product analysis preview" })).toBeVisible({
    timeout: 150_000,
  });
  const aavinResult = await (await aavinAnalysisResponse).json();
  console.log("Aavin real-image fields:", JSON.stringify({
    count: aavinResult.product_analysis.product_count,
    product: aavinResult.product_analysis.products[0],
    warning: aavinResult.product_analysis.message,
  }));
  const aavinProduct = aavinResult.product_analysis.products[0];
  expect(aavinProduct.batch_number).toBeNull();
  expect(aavinProduct.category).toBe("food");
  expect(aavinProduct.ingredients).toBe("Milk & Milk Solids");
  expect(aavinProduct.product_name || "").not.toMatch(
    /soe|feedback|colour|www\.|mahobolipuram|city clean|two letters|\d{4,}/i,
  );
  expect(aavinProduct.brand || "").not.toMatch(/TCMPF|COLOU?R|\d{4,}/i);
  await expect(page.getByText("Detected 1 physical product.")).toBeVisible();
  await expect(page.getByLabel("Manufacturing date")).toHaveValue("");
  await expect(page.getByLabel("Packing date")).toHaveValue("");
  await expect(page.getByLabel("Expiry date")).toHaveValue("");

  const productsAfterUnconfirmedAnalysis = await page.request.get(apiUrl);
  expect((await productsAfterUnconfirmedAnalysis.json()).total).toBe(1);
});

test("chat page displays a deterministic unsupported-question response", async ({
  page,
}) => {
  await page.goto("/register");
  await page.getByPlaceholder("Email").fill(`chat-${Date.now()}@example.com`);
  await page.getByPlaceholder("Password (8+ characters)").fill("password123");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("link", { name: "Smart Inventory" }).click();
  await page.getByPlaceholder("How many products are in my inventory?").fill("What is 2 + 2?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(
    page.getByText("No matching food or household products were found in your saved inventory."),
  ).toBeVisible();
});

