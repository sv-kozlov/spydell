// Test the exact app-server bundled with Desktop in an ephemeral, empty profile.
import {spawn} from "node:child_process"
import {createInterface} from "node:readline"
import {existsSync, mkdtempSync, writeFileSync, rmSync} from "node:fs"
import {tmpdir} from "node:os"
import {join} from "node:path"

const bundled = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
const binary = process.env.CODEX_BIN || (existsSync(bundled) ? bundled : "codex")
import {serverConfig,example} from "./main.mjs"

export async function connect(enable = false, fixture = null, card = example, project = null) {
  const server = "spydell"
  const toolName = "show_interview"
  const home = mkdtempSync(join(tmpdir(), "spydell-interview-"))
  writeFileSync(join(home, "config.toml"), [
    ...(fixture ? fixture.config : []),
    serverConfig()
  ].join("\n"))
  const proc = spawn(binary, [...(enable ? ["--enable","enable_mcp_apps"] : []), "app-server"], {
    cwd: project || home, env: {HOME: home, CODEX_HOME: home, PATH: process.env.PATH, TMPDIR: tmpdir(),
      LANG:"en_US.UTF-8", UV_CACHE_DIR: process.env.UV_CACHE_DIR || join(tmpdir(), "spydell-uv-cache")},
    stdio: ["pipe", "pipe", "pipe"]
  })
  let next = 0, closed = false
  const pending = new Map()
  const events = []
  proc.stderr.on("data", chunk => {
    if (process.env.INTERVIEW_DEBUG) process.stderr.write(chunk)
  })
  function close() {
    if (closed) return
    closed = true
    for (const p of pending.values()) p.reject(new Error("Codex отключился"))
    proc.stdin.end()
    proc.kill()
  }
  proc.on("error", close)
  proc.stdin.on("error", close)
  proc.once("close", () => {
    close()
    rmSync(home, {recursive:true, force:true, maxRetries:3})
  })
  createInterface({input: proc.stdout}).on("line", line => {
    const msg = JSON.parse(line)
    if (["turn/started","item/started"].includes(msg.method)) events.push(msg.method)
    if (msg.method) {fixture?.notify(msg); return}
    const p = pending.get(msg.id)
    if (p) msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result)
  })
  function rpc(method, params) {
    if (closed) throw new Error("Сеанс завершён")
    const id = ++next
    let timeout
    return new Promise((resolve, reject) => {
      pending.set(id, {resolve, reject})
      timeout = setTimeout(() => reject(new Error("Нет ответа на " + method)), 190000)
      proc.stdin.write(JSON.stringify({id, method, params}) + "\n")
    }).finally(() => {clearTimeout(timeout); pending.delete(id)})
  }
  try {
    const init = await rpc("initialize", {clientInfo:{name:"spydell_lab",version:"1"}, capabilities:{experimentalApi:true}})
    proc.stdin.write('{"method":"initialized","params":{}}\n')
    const {thread} = await rpc("thread/start", {cwd:project || home, ephemeral:!fixture})
    const threadId = thread.id
    const list = await rpc("mcpServerStatus/list", {threadId})
    if (list.data.some(s=>s.name==="spydell_interview")) throw Error("Обнаружен отдельный сервер интервью")
    const status = list.data.find(s => s.name === server)
    const tools = status?.tools || {}
    if (status?.serverInfo?.name!=="spydell" || !tools.execute || !tools.ask)
      throw Error(status?.toolsError || "Основной MCP Spydell недоступен")
    const entry = tools[toolName]
    if (!entry) throw new Error(status?.toolsError || "Инструмент интервью не обнаружен")
    const uri = entry._meta?.ui?.resourceUri
    console.log(JSON.stringify({client:init.userAgent?.split(" ")[0], enable, tools:Object.keys(tools), uri,server}))
    if (fixture) {
      if (thread.modelProvider !== "interview_fixture") throw new Error("Ожидался локальный ответ")
      return {rpc, threadId, uri, close, server}
    }
    const run = (tool, args) => rpc("mcpServer/tool/call", {threadId, server, tool, arguments:args})
    const open = await run(toolName,card)
    if (!open.structuredContent || open.isError) throw new Error("Не удалось открыть интервью")
    if (!uri?.startsWith("ui://")) throw new Error("Нет ресурса карточки в описании инструмента")
    const res = await rpc("mcpServer/resource/read", {server, threadId, uri})
    const resource = res.contents.find(r => r.uri === uri && r.mimeType === "text/html;profile=mcp-app")
    if (!resource?.text) throw new Error("Codex не вернул HTML карточки")
    const show = args => run(toolName, args)
    return {events, open, uri, html:resource.text, show, close}
  } catch (error) {
    close()
    throw error
  }
}
