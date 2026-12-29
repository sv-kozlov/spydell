// Only the disposable lab needs this host. A native MCP Apps client uses spydell mcp directly.
import {readFileSync} from "node:fs"
import {createServer} from "node:http"
import {createHash} from "node:crypto"
import assert from "node:assert/strict"
import {example} from "./main.mjs"
import {connect} from "./codex.mjs"

if (process.argv.includes("--probe")) {
  for (const flag of [false,true]) {
    const lab = await connect(flag)
    try {
      assert(lab.html.includes("Spydell") && lab.html.includes("<script>"))
      const digest = createHash("sha256").update(lab.html).digest("hex").slice(0,16)
      assert.equal(lab.uri, "ui://spydell/questions-"+digest+".html")
      assert.deepEqual(lab.open.structuredContent.interview,example)
      assert(!lab.html.includes(example.title))
      assert.match(lab.open.content[0].text,/Макет → Дизайнер → Редактор/)
      assert.match(lab.open.content[0].text,/одновременно: Дизайнер \+ Редактор/)
      const plain={title:"Идея",questions:[{text:"Что уточнить?"}]}
      assert((await lab.show(plain)).isError)
      const another={...plain,diagram:{steps:["Старт","Финиш"]}}
      assert.deepEqual((await lab.show(another)).structuredContent.interview,another)
      assert((await lab.show({title:"Пустой блок",questions:[]})).isError)
      assert((await lab.show({...another,diagram:{html:"bad"}})).isError)
      assert.deepEqual(lab.events, [])
      console.log("OK · spydell, два блока, три ошибки ввода, без хода модели")
    } finally { lab.close() }
  }
  process.exitCode = 0
} else {
  const lab = await connect()
  const bridge = readFileSync(new URL("./dist/bridge.js", import.meta.url))
  const page = '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Spydell · Интервью</title><style>body{margin:0;background:transparent}iframe{display:block;width:100%;margin:auto;border:0;height:100dvh}iframe:target{max-width:360px;outline:1px solid #c9cfc8}</style><iframe id="narrow" title="Интервью" sandbox="allow-scripts"></iframe><script src="/bridge.js"></script></html>'
  let origin
  const http = createServer(async (req,res) => {
    res.setHeader("Cache-Control", "no-store")
    res.setHeader("X-Frame-Options", "DENY")
    res.setHeader("X-Content-Type-Options","nosniff")
    const send = (code,type,body) => res.writeHead(code,{"Content-Type":type+"; charset=utf-8"}).end(body)
    if ("http://"+req.headers.host !== origin) return send(403,"text/plain","")
    if (req.method==="GET" && req.url==="/") return send(200,"text/html",page)
    if (req.method==="GET" && req.url==="/bridge.js") return send(200,"text/javascript",bridge)
    if (req.method!=="POST" || req.headers.origin!==origin || req.headers["content-type"]!=="application/json")
      return send(403,"text/plain","")
    if (req.url!=="/open") return send(404,"text/plain","")
    send(200,"application/json",JSON.stringify({html:lab.html,result:lab.open}))
  })
  http.listen(Number(process.env.PORT || 0),"127.0.0.1",()=>{
    origin="http://127.0.0.1:"+http.address().port
    console.log("Spydell · "+origin+"/")
  })
  const stop = () => { http.close(); lab.close() }
  for (const event of ["SIGINT","SIGTERM","SIGHUP"]) process.once(event,stop)
  http.on("error", err => { console.error(err.message); stop(); process.exitCode=1 })
}
