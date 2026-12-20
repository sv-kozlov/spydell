// Extract observed browser destinations. No source is evaluated or imported.
const path = require("node:path")
const fs = require("node:fs")
const root = path.resolve(process.argv[2])
const ts = require(require.resolve("typescript", { paths: [root, __dirname] }))
const files = ts.sys.readDirectory(root, [".ts",".tsx",".js",".jsx",".mjs",".mts",".cjs",".cts"],
  ["**/node_modules/**"], ["**/*"]).filter(f => !f.endsWith(".d.ts"))
if (!files.length) throw Error("No browser sources")
const program = ts.createProgram(files, {
  allowJs:true, noLib:true, types:[], jsx:ts.JsxEmit.Preserve,
  baseUrl:root, paths:{"@/*":["*"]}, noResolve:true,
})
const checker = program.getTypeChecker()
const calls = []
function init(node) {
  let s = checker.getSymbolAtLocation(node)
  if (s && s.flags & ts.SymbolFlags.Alias) s = checker.getAliasedSymbol(s)
  const d = s?.valueDeclaration
  if (d && ts.isVariableDeclaration(d) && (d.parent.flags & ts.NodeFlags.Const)) return d.initializer
}
function prop(node, key) {
  if (node && ts.isObjectLiteralExpression(node)) {
    const p = node.properties.find(p => p.name?.text === key)
    if (p && ts.isShorthandPropertyAssignment(p)) return p.name
    return p?.initializer
  }
}
function resolve(node, depth = 0) {
  if (!node || depth > 12) return
  const get = x => resolve(x, depth+1)
  if (ts.isStringLiteralLike(node)) return node.text
  if (ts.isIdentifier(node)) return get(init(node))
  if (ts.isParenthesizedExpression(node) || ts.isAsExpression(node) ||
      ts.isNonNullExpression(node)) return get(node.expression)
  if (ts.isTemplateExpression(node))
    return node.head.text + node.templateSpans.map(s => (get(s.expression) ?? "{?}") + s.literal.text).join("")
  if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.PlusToken)
    return (get(node.left) ?? "{?}") + (get(node.right) ?? "{?}")
  if (ts.isNewExpression(node) && node.arguments) {
    const [arg,base] = node.arguments, t = node.expression.getText()
    if (t === "Request") return get(arg)
    if (t === "URL") {
      const first = get(arg), origin = get(base)
      if (first === undefined) return
      try { return new URL(first, origin).href } catch { return }
    }
  }
}
function callee(n, depth=0) {
  if (depth > 8) return ""
  if (ts.isIdentifier(n) && init(n)) return callee(init(n),depth+1)
  return n.getText().replace(/\?\./g,".").replace(/\s/g,"")
}
for (const file of files) {
  const src = program.getSourceFile(file)
  if (!src || src.parseDiagnostics.length) throw Error("Cannot parse " + file)
  function visit(n) {
    if ((ts.isCallExpression(n) || ts.isNewExpression(n)) && n.arguments?.length) {
      const name = callee(n.expression)
      let arg = n.arguments[0]
      if (name.endsWith(".open") && n.arguments.length > 1 && name !== "window.open")
        arg = n.arguments[1]
      else if (name === "createConnectTransport") arg = prop(arg,"baseUrl")
      else if (name === "axios.create") arg = prop(arg,"baseURL")
      else if (name === "axios" && ts.isObjectLiteralExpression(arg)) arg = prop(arg,"url")
      else if (!/^(?:(?:globalThis|window|self)\.)?(?:fetch|WebSocket|EventSource|navigator\.sendBeacon|axios(?:\.(?:get|put|post|patch|delete|head|options))?)$/.test(name)) {
        ts.forEachChild(n,visit)
        return
      }
      const raw = resolve(arg)
      let host = null, hostname = null, dynamic = true
      if (raw !== undefined && !raw.startsWith("{?}")) {
        try {
          const u = new URL(raw, "http://relative.invalid/")
          if (!u.host.includes("{") && !u.host.includes("%7B")) {
            dynamic = false
            if (u.hostname !== "relative.invalid") {
              host = u.host.replace(/\.(?=:|$)/,"")
              hostname = u.hostname.replace(/\.$/,"")
            }
          }
        } catch {}
      }
      calls.push({file:path.relative(root,file),line:src.getLineAndCharacterOfPosition(n.getStart()).line+1,
        call:name,host,hostname,dynamic})
    }
    ts.forEachChild(n,visit)
  }
  visit(src)
}
console.log(JSON.stringify({scanned:files.length,calls}))
