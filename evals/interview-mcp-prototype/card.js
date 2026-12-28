import {App} from "@modelcontextprotocol/ext-apps"
import {shareSummary} from "./confirmation.js"

const app=new App({name:"Spydell Interviewer",version:"1.0.0"},{availableDisplayModes:["inline"]})
const $=selector=>document.querySelector(selector)
const fields=$("#fields"), next=$(".primary"), back=$("#back"), pause=$("#pause")
let block, answers, stage, sending=false, connected=false, offerFollowUp=false, summary

function el(tag,css,text) {
  const item=document.createElement(tag)
  if (css) item.className=css
  if (text) item.textContent=text
  return item
}

// Text-only primitives. Parallel nodes share a step and have no arrow between them.
function diagram(data) {
  const figure=el("span","diagram")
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
function sync() {
  const missing=block.questions.some((q,i)=>!response(q,i))
  next.disabled=sending || (stage==="edit" && missing)
  back.disabled=pause.disabled=sending
  next.textContent=sending ? "Передаём…" : stage==="edit" ? "Проверить →" :
    stage==="done" ? "Начать заново" : offerFollowUp ? "Подтвердить и продолжить" : "Подтвердить"
}
function question(q,index) {
  const a=answers[index]
  const section=el("fieldset")
  section.append(el("legend",null,heading(q)))
  if (q.hint) section.append(el("p","help",q.hint))
  if (q.diagram) section.append(diagram(q.diagram))
  const options=q.options||[]
  if (q.multiple) section.append(el("p","help","Можно выбрать несколько вариантов"))
  const choices=el("div","options"+(options.some(o=>o.diagram) ? " compare":""))
  const inputs=[]
  const text=el("textarea")
  const later=el("button","defer","Решить позже")
  later.type="button"
  function update() {
    inputs.forEach((input,i)=>{
      input.disabled=a.later
      input.checked=!a.later && a.selected.has(i)
    })
    text.disabled=a.later
    text.value=a.later?"":a.text
    later.setAttribute("aria-pressed",String(a.later))
    later.textContent=a.later ? "Отложено · вернуть" : "Решить позже"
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
      if (!q.multiple) { a.selected.clear(); a.text="" }
      a.later=false
      if (input.checked) a.selected.add(i)
      else a.selected.delete(i)
      update()
    }
    const line=el("span","legend")
    line.append(input,el("span",null,opt.label))
    label.append(line)
    if (opt.recommended) label.append(el("span","recommended","Рекомендация"))
    if (opt.detail) label.append(el("span","detail",opt.detail))
    if (opt.diagram) label.append(diagram(opt.diagram))
    choices.append(label)
  }
  if (options.length) section.append(choices)
  text.rows=options.length?1:3
  text.maxLength=1600
  text.placeholder=options.length ? (q.multiple?"Свой вариант":"Или свой ответ") : "Ваш ответ"
  text.setAttribute("aria-label",text.placeholder)
  text.oninput=()=>{
    a.text=text.value
    if (!q.multiple && a.text.trim()) a.selected.clear()
    update()
  }
  later.onclick=()=>{
    a.later=!a.later
    update()
  }
  const controls=el("div","controls")
  controls.append(text,later)
  section.append(controls)
  fields.append(section)
  update()
}
function render(to) {
  const first=!stage
  stage=to
  fields.replaceChildren()
  $("#notice").textContent=""
  $("#part").textContent=to==="edit"?"Вопросы":to==="review"?"Проверка":"Готово"
  $("h1").textContent=to==="edit"?block.title:to==="review"?"Всё верно?":"Итог интервью"
  $("#status").textContent="Интервью Spydell"
  $(".row").hidden=false
  pause.hidden=to==="done"
  back.hidden=to==="edit"
  back.textContent=to==="done"?"← Изменить":"← Назад"
  if (to==="edit") {
    $("#hint").textContent=block.hint||""
    if (block.diagram) fields.append(diagram(block.diagram))
    block.questions.forEach(question)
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
  }
  sync()
  if (!first && navigator.userActivation?.isActive) $("h1").focus()
}
function reset() {
  answers=block.questions.map(()=>({selected:new Set(),text:"",later:false}))
  render("edit")
}
back.onclick=()=>render("edit")
next.onclick=async event=>{
  if (sending || next.disabled || event.detail>1) return
  if (stage==="edit") return render("review")
  if (stage==="done") return reset()
  sending=true
  render("done")
  try { await shareSummary(connected?app:null,summary,offerFollowUp) }
  finally { sending=false; sync() }
}
pause.onclick=()=>{
  $("#panel").hidden=!$("#panel").hidden
  pause.textContent=$("#panel").hidden?"Продолжить":"Пауза"
  $("#status").textContent=$("#panel").hidden?"Пауза · ответы в карточке":"Интервью Spydell"
}
function receive(result) {
  if (block) return
  const data=result?.structuredContent?.interview
  if (result?.isError || !data?.questions?.length) {
    $("#notice").textContent="Не удалось загрузить вопросы. Используйте текст в чате."
    return
  }
  block=data
  reset()
}
function restore() {
  const output=window.openai?.toolOutput
  if (output?.interview) receive({structuredContent:output})
}
app.ontoolresult=receive
setTimeout(()=>{
  if (!block) $("#notice").textContent="Вопросы не получены. Попросите показать этот блок текстом."
},10000)
window.addEventListener("openai:set_globals",restore)
restore()
app.connect().then(()=>{
  connected=true
  restore()
  if (!block) $("#status").textContent="Ждём вопросы"
}).catch(()=>{
  if (!block) $("#notice").textContent="Для интервью нужен клиент MCP Apps."
})
