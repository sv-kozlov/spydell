// Real Codex tool result and packaged resource, hosted in a disposable browser.
import assert from "node:assert/strict"
import {createRequire} from "node:module"
import {build} from "esbuild"
import {mkdtemp,rm} from "node:fs/promises"
import {tmpdir} from "node:os"
import {join} from "node:path"
import {makeScreens,media} from "./media-fixture.mjs"
import {connect} from "./codex.mjs"

const {chromium}=createRequire(import.meta.url)("playwright")
const input={title:"Доставка заказа",hint:"Курьер забирает заказ после обеих проверок.",
  questions:[
    {id:"R3_Q17",number:17,text:"Когда начинать проверку адреса?",options:[
      {label:"После оплаты",detail:"Проверяем только оплаченные заказы.",diagram:{steps:["Оплата","Адрес","Курьер"]}},
      {label:"Параллельно с оплатой",detail:"Сокращаем ожидание, но проверяем и отменённые заказы.",
        diagram:{steps:[["Оплата","Адрес"],"Курьер"]}}
    ]},
    {number:18,text:"Кого уведомить об отмене?",multiple:true,options:[
      {label:"Курьер"},{label:"Склад"},{label:"Покупатель"}]}
  ]}
const other={title:"Связи",diagram:{caption:"Текущий обмен",links:[{from:"А",to:"Б",label:"запрос"}]},
  questions:[{text:"Что означает <тег>?",diagram:{steps:["<img src=x>","Б","В","Г"]}}]}
const status={title:"Статус заявки",questions:[{
  text:"Какой статус показать клиенту, пока заявка в очереди?",
  diagram:{steps:["Заявка получена","В очереди","Проверка"]},
  options:[{label:"Отложено"},{label:"Принято"}]
}]}
const bundle=await build({stdin:{resolveDir:import.meta.dirname,contents:`
  import {AppBridge,PostMessageTransport} from "@modelcontextprotocol/ext-apps/app-bridge"
  window.mount=async (html,result)=>{
    const frame=document.querySelector("iframe")
    const host=new AppBridge(null,{name:"Card test",version:"1"},{message:{text:{}},updateModelContext:{text:{}}})
    window.events=[]
    host.oninitialized=async()=>{await host.sendToolResult(result)}
    host.onupdatemodelcontext=async params=>{events.push(["summary",params.content[0].text]);return {}}
    host.onmessage=async params=>{events.push(["message",params]);return {}}
    await host.connect(new PostMessageTransport(frame.contentWindow,frame.contentWindow))
    frame.srcdoc=html
  }
`},bundle:true,format:"iife",write:false})
const browser=await chromium.launch({executablePath:process.env.CHROME_BIN})
let uri
const dir=await mkdtemp(join(tmpdir(),"spydell-media-"))
try {
  await makeScreens(browser,dir)
  for (const data of [media,status,input,other]) {
    const lab=await connect(false,null,data,dir)
    try {
      assert.deepEqual(lab.open.structuredContent.interview,data)
      assert(!lab.html.includes(data.title))
      if (uri) assert.equal(uri,lab.uri)
      uri=lab.uri
      for (const width of [736,320]) {
        const page=await browser.newPage({viewport:{width,height:1300}})
        page.setDefaultTimeout(5000)
        await page.route("**/*",route=>route.fulfill({contentType:"text/html",
          body:'<style>body{margin:0}iframe{border:none;width:100%;height:1300px}</style><iframe sandbox="allow-scripts"></iframe>'}))
        await page.goto("https://interview.test/")
        await page.addScriptTag({content:bundle.outputFiles[0].text})
        await page.evaluate(([html,output])=>window.mount(html,output),[lab.html,lab.open])
        const frame=page.frameLocator("iframe")
        const click=selector=>frame.locator(selector).click()
        const first=frame.locator("fieldset").first()
        await first.waitFor()
        assert.equal((await frame.locator("header .brand").textContent()).trim(),"Spydell")
        assert(await frame.locator("header .brand svg").isVisible())
        const fits=async()=>assert(await frame.locator("body").evaluate(b=>b.scrollWidth<=b.clientWidth))
        await fits()
        if (process.env.CARD_PREVIEW && data===input)
          await frame.locator("main").screenshot({path:process.env.CARD_PREVIEW+width+".png"})
        assert(await frame.locator(".primary").isDisabled())
        if (data===media) {
          const preview=async name=>{
            await fits()
            if (process.env.CARD_PREVIEW)
              await frame.locator("main").screenshot({path:process.env.CARD_PREVIEW+width+"-"+name+".png"})
          }
          assert.equal(Object.keys(lab.open._meta["spydell/images"]).length,3)
          assert(!JSON.stringify(lab.open.content).includes("base64"))
          assert.equal(await first.locator("img").count(),3)
          await first.locator("img").evaluateAll(images=>Promise.all(images.map(img=>img.decode())))
          await first.locator(".option img").first().click()
          assert(await first.locator("input").first().isChecked())
          await preview("images")
          await click(".primary")
          await first.locator("polyline").waitFor({state:"attached"})
          assert.equal(await first.locator("circle").count(),7)
          assert.equal(await first.locator("rect").count(),14)
          for (const chart of await first.locator(".chart").all()) {
            assert.equal(await chart.locator(".value").count(),7)
            assert.equal(await chart.locator("text").filter({hasText:/^(Пн|Вт|Ср|Чт|Пт|Сб|Вс)$/}).count(),7)
          }
          await first.locator(".option rect").nth(7).click()
          assert(await first.locator("input").last().isChecked())
          await preview("charts")
          await page.emulateMedia({colorScheme:"dark"})
          await preview("charts-dark")
          await click(".primary")
          const text=await frame.locator(".paper").textContent()
          assert(text.includes("Рассвет") && text.includes("С днём отдыха"))
          assert(!/base64|dawn.jpg|current.png/.test(text))
          await click(".primary")
          await frame.getByText("Клиент принял сообщение").waitFor()
          assert.deepEqual(await page.evaluate(()=>events),[["message",{role:"user",content:[{type:"text",text}]}]])
          await page.close()
          console.log("OK images and charts",width)
          continue
        }
        assert.equal(await frame.locator(".diagram").count(),data===status?1:2)
        assert.equal(await frame.locator("img").count(),0)
        if (data===status) {
          const figure=first.locator(":scope > .diagram")
          const [title,visual,choices]=await Promise.all(
            [first.locator("legend"),figure,first.locator(".options")].map(item=>item.boundingBox()))
          assert(title.y+title.height<=visual.y && visual.y+visual.height<=choices.y)
          if (process.env.CARD_PREVIEW)
            await frame.locator("main").screenshot({path:process.env.CARD_PREVIEW+width+"-question.png"})
          await first.getByText("Отложено",{exact:true}).click()
          await click(".primary")
          assert.match(await frame.locator(".paper").textContent(),/\nВыбрано «Отложено»$/)
          await click("#back")
          await first.locator("textarea").fill("Отложено")
          await click(".primary")
          assert.match(await frame.locator(".paper").textContent(),/\nСвой ответ «Отложено»$/)
          await click("#back")
          await click(".defer")
        } else if (data===input) {
          const nodes=await first.locator(".concurrent .node").evaluateAll(items=>items.map(n=>n.getBoundingClientRect()))
          assert.equal(nodes[0].top,nodes[1].top)
          assert(nodes[0].right<nodes[1].left)
          assert.equal(await frame.locator("fieldset").count(),1)
          assert.equal(await frame.locator("#part").textContent(),"1 из 2")
          await click("#forward")
          await frame.locator('input[type=checkbox]').first().check()
          await click(".primary")
          assert.equal(await frame.locator("#part").textContent(),"1 из 2")
          await first.locator(".diagram").first().click()
          assert(await first.locator("input").first().isChecked())
          if (process.env.CARD_PREVIEW) {
            await frame.locator("main").screenshot({path:process.env.CARD_PREVIEW+width+"-selected.png"})
            await page.emulateMedia({colorScheme:"dark"})
            await frame.locator("main").screenshot({path:process.env.CARD_PREVIEW+width+"-dark.png"})
            await page.emulateMedia({colorScheme:"light"})
          }
          await click(".primary")
          assert.equal(await frame.locator("#part").textContent(),"2 из 2")
          await frame.locator('input[type=checkbox]').first().check()
          await frame.locator('input[type=checkbox]').last().check()
          await frame.locator("textarea").last().fill("Отложено")
          await click("#pause")
          assert(await first.isHidden())
          await click("#pause")
          await click(".primary")
          assert.match(await frame.locator(".paper").textContent(),/Выбрано «Курьер»\nВыбрано «Покупатель»\nСвой ответ «Отложено»/)
          await click("#back")
          await click("#prev")
          await page.keyboard.press("2")
          assert(await first.locator("input").last().isChecked())
          await page.keyboard.press("Enter")
          assert.equal(await frame.locator("#part").textContent(),"2 из 2")
          await click(".defer")
          await click("#back")
          await click(".defer")
          assert.equal(await frame.locator('input[type=checkbox]:checked').count(),2)
          await click(".defer")
          await click("#back")
          await frame.locator('input[type=checkbox]').nth(1).check()
          assert.equal(await frame.locator('input[type=checkbox]:checked').count(),1)
          assert.equal(await frame.locator("textarea").inputValue(),"")
          await click(".defer")
        } else {
          await first.locator("textarea").fill("Личный ответ <b>текст</b>")
          await page.keyboard.press("2")
          assert((await first.locator("textarea").inputValue()).endsWith("2"))
          await click(".primary")
        }
        await fits()
        const text=await frame.locator(".paper").textContent()
        if (data===status) {
          assert.match(text,/\nОтложено$/)
          assert(!text.includes("Свой ответ")&&!text.includes("Выбрано"))
        } else if (data===input) {
          assert.match(text,/\[R3_Q17\] №17 .*\nВыбрано «Параллельно с оплатой»/)
          assert.match(text,/№18 .*\nОтложено/)
          assert(!text.includes("После оплаты")&&!text.includes("Покупатель"))
        } else assert(text.includes("<b>текст</b>")&&!text.includes("№17"))
        assert.deepEqual(await page.evaluate(()=>events),[])
        await frame.locator(".primary").dblclick()
        await frame.getByText("Клиент принял сообщение").waitFor()
        const eventsSent=await page.evaluate(()=>events)
        assert.deepEqual(eventsSent,[["message",{role:"user",content:[{type:"text",text}]}]])
        await fits()
        await page.reload()
        await page.addScriptTag({content:bundle.outputFiles[0].text})
        await page.evaluate(([html,output])=>window.mount(html,output),[lab.html,lab.open])
        await first.waitFor()
        assert(await frame.locator(".primary").isDisabled())
        assert.deepEqual(await page.evaluate(()=>events),[])
        console.log("OK",data.title,width)
        await page.close()
      }
    } finally { lab.close() }
  }
} finally { await browser.close(); await rm(dir,{recursive:true,force:true}) }
