// Один учебный автор на процесс. Данные живут только до очистки или остановки.
const { createServer } = require("node:http");
const { readFileSync } = require("node:fs");

async function start() {
  const page = readFileSync(__dirname + "/index.html");
  const notes = new Map();
  let writes = 0;
  const server = createServer(async (req, res) => {
    res.setHeader("Cache-Control", "no-store");
    if (req.url === "/" && req.method === "GET") return res.end(page);
    if (req.url !== "/records") return res.writeHead(404).end();
    if (req.method === "DELETE") {
      notes.clear();
      writes = 0;
    } else if (req.method === "POST") {
      let body = "";
      for await (const chunk of req.setEncoding("utf8")) body += chunk;
      const key = req.headers["x-operation"];
      if (!key || !body) return res.writeHead(400).end();
      notes.set(key, body);
      // Потеря подтверждения после записи. Повтор с тем же ключом идемпотентен.
      if (++writes === 1) return res.writeHead(504).end();
    } else if (req.method !== "GET") return res.writeHead(405).end();
    res.end(JSON.stringify({ records: [...notes.values()], writes }));
  });
  await new Promise((resolve, reject) =>
    server.once("error", reject).listen(0, "127.0.0.1", resolve));
  return { server, url: "http://127.0.0.1:" + server.address().port };
}

module.exports = start;
if (require.main === module) start().then(({ url }) => console.log(url));
