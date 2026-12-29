import {App} from "@modelcontextprotocol/ext-apps"
import {chartView,clearCharts} from "./chart.js"
import {shareSummary} from "./confirmation.js"

const app=new App({name:"Spydell Interviewer",version:"1.0.0"},{availableDisplayModes:["inline"]})
const $=selector=>document.querySelector(selector)
const fields=$("#fields"), next=$(".primary"), back=$("#back"), pause=$("#pause")
let images, block, answers, stage, sending=false, connected=false, offerFollowUp=false, summary

function el(tag,css,text) {
  const item=document.createElement(tag)
  if (css) item.className=css
  if (text) item.textContent=text
  return item
}

// Text-only primitives. Parallel nodes share a step and have no arrow between them.
function diagram(data) {
  const figure=el("span","visual diagram")
  if (data.caption) figure.append(el("span","caption",data.caption))
  if (data.steps) {
    const vertical=data.steps.length>3 || data.steps.some(Array.isArray)
    const flow=el("span","flow"+(vertical?" vertical":""))
    for (const [i,step] of data.steps.entries()) {
      if (i) flow.append(el("span","arrow","→"))
      const group=el("span",Array.isArray(step)?"step concurrent":"step")
      if (Array.isArray(step)) group.append(el("span","parallel","Одновременно"))
      for (const name of [step].flat()) group.append(el("span","node",name))
      flow.append(group)
    }
    figure.append(flow)
  } else {
    for (const link of data.links) {
      const row=el("span","link")
      const edge=el("span","edge",link.label)
      edge.append(el("span","arrow","→"))
      row.append(el("span","node",link.from),edge,el("span","node",link.to))
      figure.append(row)
    }
  }
  return figure
}

function illustrate(parent,item,charts,small=false) {
  if (item.diagram) parent.append(diagram(item.diagram))
  if (item.chart) parent.append(chartView(item.chart,charts,small))
  if (item.image) {
    const {path,alt,caption}=item.image
    const picture=el("span","visual picture")
    const img=el("img")
    img.alt=alt
    const src=images?.[path]
    const failed=()=>picture.replaceChildren(el("span","caption","Изображение недоступно · "+alt))
    img.onerror=failed
    picture.append(img)
    if (caption) picture.append(el("span","caption",caption))
    if (typeof src==="string" && /^data:image\/(png|jpeg);base64,/.test(src)) img.src=src
    else failed()
    parent.append(picture)
  }
}

function heading(q) {
  return (q.number ? "№"+q.number+" " : "") + q.text
}
function response(q,index) {
  const a=answers[index]
  if (a.later) return "Отложено"
  const lines=[]
  const quote=value=>"«"+value.replace(/\r\n?|\n/g,"\n  ")+"»"
  for (const [i,opt] of (q.options||[]).entries()) {
    if (a.selected.has(i)) lines.push("Выбрано "+quote(opt.label))
  }
  if (a.text.trim()) lines.push("Свой ответ "+quote(a.text.trim()))
  return lines.join("\n")
}
const prev=$("#prev"), forward=$("#forward"), skip=$(".defer")
let index=0
function sync() {
  const editing=stage==="edit"
  const last=index===answers.length-1
  prev.disabled=index===0
  forward.disabled=last
  next.disabled=sending || (editing && !response(block.questions[index],index))
  back.disabled=pause.disabled=sending
  next.textContent=sending ? "Отправляем…" : editing ? (last?"Проверить":"Далее") :
    stage==="done" ? "Начать заново" : offerFollowUp ? "Отправить" : "Подтвердить"
}
function question(q,index,charts) {
  const a=answers[index]
  const section=el("fieldset")
  section.append(el("legend",null,heading(q)))
  if (q.hint) section.append(el("p","help",q.hint))
  illustrate(section,q,charts)
  const options=q.options||[]
  if (q.multiple) section.append(el("p","help","Можно выбрать несколько вариантов"))
  const choices=el("div","options")
  const inputs=[]
  const text=el("textarea")
  function update() {
    inputs.forEach((input,i)=>{
      input.checked=!a.later && a.selected.has(i)
    })
    text.value=a.later?"":a.text
    skip.textContent=a.later ? "Вернуться к вопросу" : "Пропустить"
    sync()
  }
  for (const [i,opt] of options.entries()) {
    const label=el("label","option")
    const input=el("input")
    input.type=q.multiple?"checkbox":"radio"
    input.name="choice-"+index
    input.value=String(i)
    inputs.push(input)
    input.onchange=()=>{
      if (!q.multiple || a.later) { a.selected.clear(); a.text="" }
      a.later=false
      if (input.checked) a.selected.add(i)
      else a.selected.delete(i)
      update()
    }
    const key=el("span","key",String((i+1)%10))
    key.setAttribute("aria-hidden","true")
    input.setAttribute("aria-keyshortcuts",key.textContent)
    const copy=el("span","copy")
    const line=el("span","legend")
    line.append(el("span",null,opt.label))
    if (opt.recommended) line.append(el("span","recommended","(рекомендуемый вариант)"))
    copy.append(line)
    if (opt.detail) copy.append(el("span","detail",opt.detail))
    label.append(input,key,copy)
    illustrate(label,opt,charts,true)
    choices.append(label)
  }
  if (options.length) section.append(choices)
  text.rows=options.length?1:3
  text.maxLength=1600
  text.placeholder=options.length ? (q.multiple?"Свой вариант":"Или напишите свой ответ") : "Введите текст здесь"
  text.setAttribute("aria-label",text.placeholder)
  text.oninput=()=>{
    if (a.later) a.selected.clear()
    a.later=false
    a.text=text.value
    if (!q.multiple && a.text.trim()) a.selected.clear()
    update()
  }
  section.append(text)
  fields.append(section)
  update()
}
function render(to) {
  const first=!stage
  stage=to
  clearCharts()
  fields.replaceChildren()
  $("#notice").textContent=""
  $("nav").hidden=to!=="edit" || answers.length<2
  $("#part").textContent=(index+1)+" из "+answers.length
  $("h1").textContent=to==="edit"?block.title:to==="review"?"Проверьте ответы":"Итог интервью"
  $("#status").textContent=""
  $(".row").hidden=false
  pause.hidden=to==="done"
  skip.hidden=to!=="edit"
  back.hidden=to==="edit"
  back.textContent=to==="done"?"Изменить":"Назад"
  if (to==="edit") {
    $("#hint").textContent=block.hint||""
    const q=block.questions[index]
    const charts=[block,q,...(q.options||[])].map(item=>item.chart).filter(Boolean)
    illustrate(fields,block,charts)
    question(q,index,charts)
  } else {
    if (to==="review") {
      const caps=connected && app.getHostCapabilities()
      offerFollowUp=Boolean(caps?.message?.text)
      $("#hint").textContent=offerFollowUp ?
        "После подтверждения текст ниже уйдёт одним сообщением в этот чат." :
        "После подтверждения итог можно будет скопировать в чат."
      summary=[block.title,...block.questions.map((q,i)=>
        (q.id?"["+q.id+"] ":"")+heading(q)+"\n"+response(q,i))].join("\n\n")
    } else $("#hint").textContent="Подтверждённый итог можно скопировать."
    fields.append(el("div","paper",summary))
    sync()
  }
  if (!first && navigator.userActivation?.isActive) $("h1").focus()
}
function reset() {
  index=0
  answers=block.questions.map(()=>({selected:new Set(),text:"",later:false}))
  render("edit")
}
function go(to) {
  index=to
  render("edit")
}
function advance() {
  if (index+1<answers.length) return go(index+1)
  const missing=block.questions.findIndex((q,i)=>!response(q,i))
  if (missing>=0) return go(missing)
  render("review")
}
prev.onclick=()=>go(index-1)
forward.onclick=()=>go(index+1)
skip.onclick=()=>{
  const a=answers[index]
  a.later=!a.later
  if (a.later) advance()
  else render("edit")
}
back.onclick=()=>go(index)
document.addEventListener("keydown",event=>{
  if (!block || sending || event.isComposing || event.repeat || event.defaultPrevented ||
      event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
  if (event.key==="Escape" && !pause.hidden) {
    event.preventDefault()
    pause.click()
    return
  }
  if ($("#panel").hidden || event.target.matches("textarea") || stage==="done") return
  if (event.key==="Enter" && !event.target.matches("button")) {
    event.preventDefault()
    next.click()
  } else if (stage==="edit" && /^[0-9]$/.test(event.key)) {
    const input=fields.querySelectorAll("input")[(Number(event.key)||10)-1]
    if (input) {
      event.preventDefault()
      input.focus()
      input.click()
    }
  }
})
next.onclick=async event=>{
  if (sending || next.disabled || event.detail>1) return
  if (stage==="edit") return advance()
  if (stage==="done") return reset()
  sending=true
  render("done")
  try { await shareSummary(connected?app:null,summary,offerFollowUp) }
  finally { sending=false; sync() }
}
pause.onclick=()=>{
  $("#panel").hidden=!$("#panel").hidden
  const hidden=$("#panel").hidden
  $("nav").hidden=hidden || stage!=="edit" || answers.length<2
  pause.textContent=hidden?"⌄":"×"
  pause.title=hidden?"Продолжить":"Скрыть"
  pause.setAttribute("aria-label",pause.title)
  pause.setAttribute("aria-expanded",String(!hidden))
  $("#status").textContent=hidden?"Ответы сохранены в карточке":""
  pause.focus()
}
function receive(result) {
  if (block) return
  const data=result?.structuredContent?.interview
  if (result?.isError || !data?.questions?.length) {
    $("#notice").textContent="Не удалось загрузить вопросы. Используйте текст в чате."
    return
  }
  images=result._meta?.["spydell/images"]
  block=data
  reset()
}
function restore() {
  const output=window.openai?.toolOutput
  const meta=window.openai?.toolResponseMetadata
  if (output?.interview) receive({structuredContent:output,_meta:meta})
}
function applyTheme(context) {
  if (context?.theme==="light" || context?.theme==="dark")
    document.documentElement.style.colorScheme=context.theme
}
app.onhostcontextchanged=applyTheme
app.ontoolresult=receive
setTimeout(()=>{
  if (!block) $("#notice").textContent="Вопросы не получены. Попросите показать этот блок текстом."
},10000)
window.addEventListener("openai:set_globals",restore)
restore()
app.connect().then(()=>{
  connected=true
  applyTheme(app.getHostContext())
  restore()
  if (!block) $("#status").textContent="Ждём вопросы"
}).catch(()=>{
  if (!block) $("#notice").textContent="Для интервью нужен клиент MCP Apps."
})
