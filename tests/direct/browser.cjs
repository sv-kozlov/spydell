const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { chromium } = require("playwright");
const start = require("./server.cjs");

async function run(card) {
  const mode = process.argv[2] || "normal";
  assert.ok(["normal", "drop", "api", "interrupt"].includes(mode));
  assert.equal(card.case, "records.retry");
  assert.equal(card.case_revision, "sha256:45b23491d847809b5482c079e833a259e5839320a93f5793130a2a971d9c21f2", "stale_card");
  assert.deepEqual(card.steps.map(s => s.id), ["save", "retry", "reopen"]);
  assert.equal(card.environment, "lab-chromium");

  const execution = crypto.randomUUID();
  const text = "Запись " + execution;
  const steps = [];
  const { server, url } = await start();
  let browser;
  try {
    browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
    let page = await browser.newPage();
    page.setDefaultTimeout(4000);
    const button = name => page.getByRole("button", { name, exact: true });
    const editor = page.getByRole("textbox", { name: "Текст записи" });
    async function observe(id, observed) {
      const proof = execution + "/" + id + ".png";
      await page.screenshot({ path: proof });
      steps.push({ id, status: "passed", observed, proof });
    }

    const attempt = {
      attempt_id: execution, execution_id: execution, check_id: card.check_id,
      environment: card.environment, stage: card.stage, case_revision: card.case_revision,
      method: "direct_ui", adapter: "browser-cases", test: "records.retry.card",
      executor: "runner", channel: "browser", status: "passed", steps
    };

    await page.goto(url);
    if (mode === "api") {
      const result = await page.request.post(url + "/records", {
        headers: { "X-Operation": execution }, data: text
      });
      assert.equal(result.status(), 504);
      await button("В список").click();
      await button(text).waitFor();
      await observe("save", "POST 504 · " + await button(text).innerText());
      steps[0].channel = "api";
      return attempt;
    }
    await editor.fill(text);
    await button("Сохранить").click();
    await button("Повторить").waitFor();
    const message = await page.getByRole("status").innerText();
    assert.equal(message, "Нет подтверждения");
    assert.equal(await editor.inputValue(), text);
    await observe("save", message + " · " + await editor.inputValue());

    if (mode === "interrupt") {
      await page.route("**/records", async route => {
        await route.fetch();
        await route.abort();
      }, { times: 1 });
      const lost = page.waitForEvent("requestfailed", req => req.method() === "POST");
      await button("Повторить").click();
      await lost;
      await page.close();

      // Восстановление только чтением. Повторять запись с неизвестным исходом нельзя.
      page = await browser.newPage();
      page.setDefaultTimeout(4000);
      await page.goto(url);
      await button("В список").click();
      await button(text).waitFor();
      const { records, writes } = await (await page.request.get(url + "/records")).json();
      assert.deepEqual(records, [text]);
      await observe("retry", "Ответ потерян. После возврата · " + await button(text).innerText());
      Object.assign(steps[1], { status: "blocked", reason: "ack_unknown" });
      return { ...attempt, status: "blocked", unverified: ["retry", "reopen"],
               data_state: { records: records.length, writes } };
    }
    await button("Повторить").click();
    await page.getByText("Сохранено", { exact: true }).waitFor();
    if (mode !== "drop") await observe("retry", await page.getByRole("status").innerText());

    await button("В список").click();
    await button(text).waitFor();
    const count = await page.getByRole("listitem").count();
    assert.equal(count, 1);
    await button(text).click();
    await editor.waitFor();
    assert.equal(await editor.inputValue(), text);
    await observe("reopen", count + " · " + await editor.inputValue());
    await Promise.all([page.waitForEvent("load"), button("Очистить данные").click()]);
    assert.deepEqual(await (await page.request.get(url + "/records")).json(),
                     { records: [], writes: 0 });
    return attempt;
  } finally {
    server.close();
    await browser?.close();
  }
}

run(JSON.parse(readFileSync(0, "utf8"))).then(result => console.log(JSON.stringify(result)));
