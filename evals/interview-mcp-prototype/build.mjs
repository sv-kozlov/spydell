import {build} from "esbuild"
import {mkdir,readFile,writeFile} from "node:fs/promises"
import {join} from "node:path"
import {root,serverConfig} from "./main.mjs"

if (process.argv.includes("--configure")) {
  const file=join(root,".codex","config.toml")
  const config=serverConfig()
  await mkdir(join(root,".codex"),{recursive:true})
  try {
    await writeFile(file, config+"\n", {flag:"wx"})
    console.log("Создан",file)
  } catch(error) {
    if (error.code!=="EEXIST") throw error
    const saved=await readFile(file,"utf8")
    if (!saved.includes(config) || saved.includes("[mcp_servers.spydell_interview]"))
      throw Error("Сохранены настройки "+file+". Сверьте секцию spydell и отключите отдельный сервер интервью.\n"+config)
    console.log("Используется",file)
  }
} else {
  await build({entryPoints:["bridge.js"],bundle:true,outfile:"dist/bridge.js",minify:true,format:"iife"})
}
