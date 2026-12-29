// SVG uses the actual card width, including after a change of window size.
function svg(tag, attributes={}, text) {
  const node=document.createElementNS("http://www.w3.org/2000/svg",tag)
  for (const [name,value] of Object.entries(attributes)) node.setAttribute(name,value)
  if (text!==undefined) node.textContent=text
  return node
}

function scale(charts) {
  const values=charts.flatMap(c=>c.values)
  let low=Math.min(...values), high=Math.max(...values)
  if (charts.some(c=>c.type==="bar")) {
    low=Math.min(0,low)
    high=Math.max(0,high)
  }
  if (high===low) {
    const gap=Math.abs(high)*0.1 || 1
    low-=gap
    high+=gap
  }
  const raw=Math.max((high-low)/4,Math.max(Math.abs(low),Math.abs(high))*1e-10,1e-300)
  const factor=10**Math.floor(Math.log10(raw))
  const step=([1,2,2.5,5,10].find(n=>n*factor>=raw) || 10)*factor
  const start=Math.floor(low/step), end=Math.ceil(high/step)
  return {low:start*step,high:end*step,ticks:Array.from({length:end-start+1},(_,i)=>(start+i)*step)}
}

const number=n=>String(Number(n.toPrecision(12))).replace(".",",")
function draw(canvas,chart,domain,width,small) {
  const values=chart.values
  const labels=chart.labels || values.map((_,i)=>String(i+1))
  const {low,high,ticks}=domain
  const left=Math.max(...ticks.map(t=>number(t).length))*7+10
  const right=width-9
  const top=18, bottom=small?101:132
  const bar=chart.type==="bar"
  const dx=(right-left)/values.length
  const x=i=>bar?left+dx*(i+.5):left+(right-left)*i/(values.length-1)
  const y=v=>bottom-(v-low)/(high-low)*(bottom-top)
  canvas.setAttribute("viewBox","0 0 "+width+" "+(bottom+25))
  canvas.replaceChildren()
  for (const t of ticks) {
    canvas.append(svg("line",{x1:left,x2:right,y1:y(t),y2:y(t),class:t===0?"zero":"grid"}),
      svg("text",{x:left-7,y:y(t)+4,"text-anchor":"end"},number(t)))
  }
  if (!bar) {
    const points=values.map((v,i)=>x(i)+","+y(v)).join(" ")
    canvas.append(svg("polyline",{points,fill:"none",stroke:"currentColor","stroke-linejoin":"round","stroke-width":2.3}))
  }
  const barWidth=Math.min(42,dx*.62)
  const labelWidth=Math.max(...labels.map(s=>s.length))*7+10
  const count=Math.min(values.length,Math.max(2,Math.floor((right-left)/Math.min(labelWidth,110))))
  const chars=Math.max(2,Math.floor((right-left)/count/7)-1)
  const showValues=values.every(v=>String(v).length*7+9<dx)
  const visible=new Set(Array.from({length:count},(_,i)=>Math.round(i*(values.length-1)/Math.max(count-1,1))))
  values.forEach((v,i)=>{
    const point=bar?svg("rect",{x:x(i)-barWidth/2,y:Math.min(y(v),y(0)),width:barWidth,
      height:Math.abs(y(v)-y(0)),rx:Math.min(barWidth/3,3)}):
      svg("circle",{cx:x(i),cy:y(v),r:values.length>22?1.5:3.3,stroke:"var(--surface)","stroke-width":values.length>22?0:1.4})
    point.append(svg("title",{},labels[i]+" · "+v+" "+(chart.unit||"")))
    canvas.append(point)
    if (showValues) {
      const position=Math.min(width-String(v).length*3.6-2,x(i))
      canvas.append(svg("text",{x:position,y:y(v)-7,"text-anchor":"middle",class:"value"},String(v).replace(".",",")))
    }
    if (!visible.has(i)) return
    const name=labels[i].length>chars?labels[i].slice(0,chars-1)+"…":labels[i]
    const center=Math.min(width-name.length*3.6-2,Math.max(left,x(i)))
    canvas.append(svg("text",{x:center,y:bottom+18,"text-anchor":"middle"},name))
  })
}

const draws=new WeakMap()
const observer=new ResizeObserver(entries=>{
  for (const {target,contentRect} of entries)
    if (target.isConnected && contentRect.width) draws.get(target)(Math.floor(contentRect.width))
})
export function clearCharts() { observer.disconnect() }

export function chartView(chart,charts,small) {
  const box=document.createElement("span")
  box.className="visual chart"
  const caption=[chart.caption,chart.unit].filter(Boolean).join(" · ")
  if (caption) {
    const heading=document.createElement("span")
    heading.className="caption"
    heading.textContent=caption
    box.append(heading)
  }
  const description=chart.values.map((v,i)=>(chart.labels?.[i]??i+1)+": "+v).join(", ")
  const canvas=svg("svg",{role:"img","aria-label":description})
  box.append(canvas)
  const domain=scale(charts.filter(c=>c.unit===chart.unit))
  draws.set(box,width=>draw(canvas,chart,domain,width,small))
  observer.observe(box)
  return box
}
