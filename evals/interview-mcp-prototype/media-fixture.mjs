// Three local UI screenshots and a separate numerical comparison. No network assets.
import {join} from "node:path"

export async function makeScreens(browser,dir) {
  const page=await browser.newPage({viewport:{width:960,height:280}})
  try {
    for (const [file,sky,horizon,far,mid,near] of [
      ["current.png","#7cbac7","#f2ddbb","#62949d","#306275","#103946"],
      ["dawn.jpg","#e99176","#ffe3ac","#bb6b63","#873f52","#392439"],
      ["dusk.png","#586ac5","#efbddc","#665db3","#41427e","#191e4c"]
    ]) {
      await page.setContent(`<style>body{margin:0;font:500 20px -apple-system,sans-serif;color:white}
        section{position:absolute;inset:0;background:linear-gradient(90deg,${near}bc,transparent 65%);padding:48px}
        h1{font:500 62px Georgia;margin:17px 0 16px}small{font-size:15px;letter-spacing:4px}</style>
        <svg width="960" height="280" viewBox="0 0 960 280">
        <defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="${sky}"/><stop offset=".68" stop-color="${horizon}"/></linearGradient></defs>
        <rect width="960" height="280" fill="url(#sky)"/><circle cx="727" cy="111" r="60" fill="#fff5ce"/>
        <path fill="${far}" d="M0 130L130 84 235 135 335 85 451 146 556 62 608 105 629 101 732 160 832 89 858 100 960 32V280H0Z"/>
        <path fill="${mid}" d="M0 60L132 150 263 93 407 184 529 130 673 198 728 166 766 171 960 90V280H0Z"/>
        <path fill="${near}" d="M0 160Q201 109 414 206T814 213L960 150V280H0Z"/>
        </svg><section><small>ПУТЕВОДИТЕЛЬ　 /　 04</small><h1>Горные тропы</h1>Алтай　·　7 дней　·　64 км</section>`)
      await page.screenshot({path:join(dir,file)})
    }
  } finally { await page.close() }
}

const labels=["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]
const chart=(type,values,caption)=>({type,values,labels,unit:"км",caption})
export const media={title:"План поездки",questions:[
  {text:"Какую палитру выбрать для обложки?",
    image:{path:"current.png",alt:"Текущая обложка с бирюзовыми горами"},
    options:[
      {label:"Рассвет",detail:"Тёплые оттенки",image:{path:"dawn.jpg",alt:"Коралловое небо над горами"}},
      {label:"Сумерки",detail:"Холодные оттенки",image:{path:"dusk.png",alt:"Синие горы на фоне сиреневого неба"}}
    ]},
  {text:"Как распределить 64 км по дням?",
    chart:chart("line",[6,8,11,14,12,8,5],"Исходный маршрут"),
    options:[
      {label:"Равномерно",detail:"По 9–10 км в день",chart:chart("bar",[9,9,9,10,9,9,9],"Каждый день")},
      {label:"С днём отдыха",detail:"В четверг без перехода",chart:chart("bar",[9,11,12,0,12,11,9],"С перерывом")}
    ]}
]}
