import {AppBridge, PostMessageTransport} from "@modelcontextprotocol/ext-apps/app-bridge"

async function post(path, body) {
  const response = await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
  if (!response.ok) throw Error("Нет связи с Codex")
  return response.json()
}
async function start() {
  const {html,result} = await post("/open",{})
  const frame = document.querySelector("iframe")
  const host = new AppBridge(null,{name:"Spydell Lab",version:"1"},{})
  host.oninitialized = async () => {
    await host.sendToolInput({arguments:result.structuredContent.interview})
    await host.sendToolResult(result)
  }
  await host.connect(new PostMessageTransport(frame.contentWindow,frame.contentWindow))
  frame.srcdoc = html
}
start().catch(()=>{ document.body.textContent="Не удалось открыть интервью. Проверьте запуск стенда и обновите страницу." })
