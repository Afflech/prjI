import { expect, test } from "playwright/test";

// Tạo notebook mới với tên duy nhất rồi chờ nó được chọn
async function createNotebook(page, title) {
  await page.goto("/");
  await page.getByLabel("Tên notebook mới").fill(title);
  await page.getByRole("button", { name: "Tạo", exact: true }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
}

async function ask(page, question) {
  await page.getByLabel("Câu hỏi").fill(question);
  await page.getByRole("button", { name: "Gửi", exact: true }).click();
}

test("dán nguồn -> chat -> citation -> evidence -> tắt nguồn", async ({ page }) => {
  const sourceText = "AVL trees rebalance by applying rotations after insertions.";
  await createNotebook(page, `E2E ${Date.now()}`);

  await page.getByLabel("Tên nguồn").fill("AVL.md");
  await page.getByLabel("Nội dung nguồn").fill(sourceText);
  await page.getByRole("button", { name: "Thêm nguồn" }).click();
  await expect(page.getByLabel("Bật/tắt nguồn AVL.md")).toBeChecked();

  await ask(page, "How do AVL trees rebalance?");
  await expect(page.getByText("Theo tài liệu:", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "[1] AVL.md" }).click();
  await expect(page.getByLabel("Bằng chứng").getByText(sourceText)).toBeVisible();

  // click chứ không dùng uncheck(): checkbox chỉ đổi sau khi server trả về
  await page.getByLabel("Bật/tắt nguồn AVL.md").click();
  await expect(page.getByLabel("Bật/tắt nguồn AVL.md")).not.toBeChecked();
  await ask(page, "How do AVL trees rebalance?");
  await expect(page.getByText("Không tìm thấy đoạn nào liên quan", { exact: false })).toBeVisible();
});

test("upload Markdown rồi hỏi", async ({ page }) => {
  await createNotebook(page, `E2E upload ${Date.now()}`);

  await page.getByLabel("Tải tệp nguồn lên").setInputFiles({
    name: "rbtree.md",
    mimeType: "text/markdown",
    buffer: Buffer.from("Red-black trees keep balance with recoloring and rotations."),
  });
  await expect(page.getByLabel("Bật/tắt nguồn rbtree.md")).toBeVisible();

  await ask(page, "How do red-black trees balance?");
  await expect(page.getByRole("button", { name: "[1] rbtree.md" })).toBeVisible();
});
