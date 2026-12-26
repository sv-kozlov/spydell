// Confirm once in chat. No view may attach a second copy to later turns.
import assert from "node:assert/strict"
import {createRequire} from "node:module"
import {build} from "esbuild"
import {connect} from "./codex.mjs"

const {chromium}=createRequire(import.meta.url)("playwright")
const bundle=await build({stdin:{resolveDir:import.meta.dirname,contents:`
  import {AppBridge, PostMessageTransport} from "@modelcontextprotocol/ext-apps/app-bridge"
  window.mount=async (html,result,mode)=>{
    const frame=document.querySelector("iframe")
    const caps={}
    if (!["messageOnly","unavailable"].includes(mode)) caps.updateModelContext={text:{}}
    if (!["contextOnly","unavailable"].includes(mode)) caps.message={text:{}}
    const host=new AppBridge(null,{name:"Context probe",version:"1"},caps)
    window.events??=[]
    host.oninitialized=async()=>{await host.sendToolResult(result)}
    host.onupdatemodelcontext=async params=>{events.push(["context",params]); return {}}
    host.onmessage=async params=>{
      events.push(["message",params])
      if (mode==="error") throw Error("Test transport error")
      return mode==="decline" ? {isError:true} : {}
    }
    await host.connect(new PostMessageTransport(frame.contentWindow,frame.contentWindow))
    frame.srcdoc=html
  }
`},bundle:true,format:"iife",write:false})
const lab=await connect()
let browser
try {
  browser=await chromium.launch({executablePath:process.env.CHROME_BIN})
  const cases={accept:"Клиент принял сообщение",messageOnly:"Клиент принял сообщение",
    unavailable:"Итог остался в карточке",contextOnly:"Итог остался в карточке",
    decline:"Клиент отклонил сообщение",error:"Отправка не подтверждена"}
  for (const [mode,status] of Object.entries(cases)) {
    const page=await browser.newPage()
    page.setDefaultTimeout(5000)
    await page.route("**/*",route=>route.fulfill({contentType:"text/html",
      body:'<iframe sandbox="allow-scripts" width="320" height="960"></iframe>'}))
    await page.goto("https://interview.test/")
    await page.addScriptTag({content:bundle.outputFiles[0].text})
    const mount=()=>page.evaluate(args=>window.mount(...args),[lab.html,lab.open,mode])
    await mount()
    const view=page.frameLocator("iframe")
    const events=()=>page.evaluate(()=>window.events)
    const message=text=>["message",{role:"user",content:[{type:"text",text}]}]
    const next=()=>view.locator(".primary").click()
    await view.locator("textarea").fill("Черновик")
    await next()
    await view.locator("#back").click()
    await view.locator("textarea").fill("Тестовая идея 42")
    await next()
    const answer=await view.locator(".paper").textContent()
    assert(!answer.includes("Черновик") && answer.endsWith("Свой ответ «Тестовая идея 42»"))
    assert.deepEqual(await events(),[])
    const offered=!["contextOnly","unavailable"].includes(mode)
    assert.equal(await view.locator(".primary").textContent(),offered?"Подтвердить и продолжить":"Подтвердить")
    await view.locator(".primary").dblclick()
    await view.getByText(status).waitFor()
    const expected=offered?[message(answer)]:[]
    assert.deepEqual(await events(),expected)
    if (mode==="accept") {
      await view.locator("#back").click()
      await view.locator('input[type="radio"]').first().check()
      await next()
      const revised=await view.locator(".paper").textContent()
      assert(!revised.includes("идея 42") && revised.endsWith("Выбрано «По очереди»"))
      assert.deepEqual(await events(),expected)
      await next()
      await view.getByText(status).waitFor()
      expected.push(message(revised))
      await next()
      await view.locator("fieldset").waitFor()
    }
    await page.locator("iframe").evaluate(frame=>{
      const fresh=frame.cloneNode(false)
      fresh.removeAttribute("srcdoc")
      frame.replaceWith(fresh)
    })
    await mount()
    await view.locator("fieldset").waitFor()
    assert.equal(await view.locator("textarea").inputValue(),"")
    assert.deepEqual(await events(),expected)
    await page.close()
    console.log("OK",mode,"· no context updates or replay")
  }
  assert.deepEqual(lab.events,[])
} finally {
  lab.close()
  await browser?.close()
}
