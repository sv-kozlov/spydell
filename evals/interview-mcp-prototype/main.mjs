// The lab and the project use the same Python entry point as the packaged plugin.
import {resolve} from "node:path"

export const root = resolve(import.meta.dirname,"../..")
export function serverConfig() {
  const cmd = process.env.SPYDELL_BIN || process.env.UV_BIN || "uv"
  const args = process.env.SPYDELL_BIN ? ["mcp"] :
    ["run","--no-project","--python",">=3.12","--refresh-package","spydell","--with",root,"--","spydell","mcp"]
  return [
    "[mcp_servers.spydell]",
    "command = "+JSON.stringify(cmd),
    "args = ["+args.map(arg=>JSON.stringify(arg)).join(", ")+"]",
    "startup_timeout_sec = 180"
  ].join("\n")
}

export const example = {
  title:"Согласование макета",
  questions:[{
    text:"В каком порядке проверять макет?",
    options:[
      {label:"По очереди",diagram:{steps:["Макет","Дизайнер","Редактор"]}},
      {label:"Одновременно",diagram:{steps:["Макет",["Дизайнер","Редактор"]]}}
    ]
  }]
}
