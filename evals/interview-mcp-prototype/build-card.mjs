// Bundle once for the Python wheel. A user running spydell mcp needs no Node installation.
import {build} from "esbuild"
import {readFile,writeFile} from "node:fs/promises"
import assert from "node:assert/strict"

const template = await readFile("view.html","utf8")
const logo = await readFile("../../assets/spydell.svg","utf8")
const css = await readFile("card.css","utf8")
const bundle = await build({entryPoints:["card.js"],bundle:true,write:false,minify:true,format:"iife",
  metafile:true,legalComments:"inline"})
const licenses=new Map()
for (const path of Object.keys(bundle.metafile.outputs["card.js"].inputs)) {
  if (!path.startsWith("node_modules/")) continue
  const root=path.split("/").slice(0,path.startsWith("node_modules/@")?3:2).join("/")
  const license=await readFile(root+"/LICENSE","utf8")
  const names=licenses.get(license)||new Set()
  names.add(root.slice("node_modules/".length))
  licenses.set(license,names)
}
const notices=[...licenses].map(([license,names])=>[...names].join(", ")+"\n"+license).join("\n")
const output=template.replace(/<!-- template -->.*?<!-- \/template -->/,"Ждём вопросы от интервьюера.")
  .replace("<!-- logo -->",()=>logo.trim()).replace("</style>",css+"</style>")
  .replace("<!-- app -->",()=>"<script>"+bundle.outputFiles[0].text.replace(/<\/script/gi,"<\\/script")+"</script>")
  .replace("</body>",()=>'<template id="licenses">'+notices.replaceAll("&","&amp;").replaceAll("<","&lt;")+"</template></body>")
const file="../../spydell/interview.html"
if (process.argv.includes("--check")) {
  assert(output===await readFile(file,"utf8"),"Пересоберите карточку через npm run build:card")
} else await writeFile(file,output)
