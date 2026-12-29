// Exercise the Desktop turn and history APIs. No widget host, real model or account.
import assert from "node:assert/strict"
import {createServer} from "node:http"
import {mkdtemp,writeFile,rm} from "node:fs/promises"
import {tmpdir} from "node:os"
import {join} from "node:path"
import {connect} from "./codex.mjs"

async function probe(enable) {
  const project=await mkdtemp(join(tmpdir(),"spydell-native-"))
  const png="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
  await writeFile(join(project,"sample.png"),Buffer.from(png,"base64"))
  const card={title:"Проверка заказа",questions:[
    {text:"В каком порядке проверять?", options:[
      {label:"По очереди",diagram:{steps:["Оплата","Адрес","Курьер"]}},
      {label:"Вместе",diagram:{steps:[["Оплата","Адрес"],"Курьер"]}}]},
    {text:"Что ещё учесть?",image:{path:"sample.png",alt:"Образец"}}
  ]}
  const name="show_interview"
  let count=0
  const fixture = createServer(async (req,res)=>{
    if (req.method!=="POST" || req.url!=="/v1/responses" || count>=2) {
      res.writeHead(404).end()
      return
    }
    // Never log prompts. Locate only our test tool, namespaced or flat.
    try {
      const chunks=[]
      for await (const chunk of req) chunks.push(chunk)
      const request=Buffer.concat(chunks)
      assert(!request.includes(png))
      const {tools}=JSON.parse(request)
      const tool=tools.find(t=>t.name?.endsWith(name) ||
        t.tools?.some(x=>x.name===name))
      if (!count && !tool) throw Error("Нет "+name)
      const item=++count===1 ? {
        type:"function_call", id:"fc_1", call_id:"call_1", arguments:JSON.stringify(card),
        ...(tool.tools ? {namespace:tool.name,name} : {name:tool.name})
      } : {
        type:"message",id:"msg_2",role:"assistant",
        content:[{type:"output_text",text:"Проверка заказа.",annotations:[]}]
      }
      const id="resp_"+count
      const stream=[
        {type:"response.created",response:{id,status:"in_progress",output:[]}},
        {type:"response.output_item.added",output_index:0,item:{...item,...(count===1?{arguments:""}:{content:[]})}},
        {type:"response.output_item.done",output_index:0,item},
        {type:"response.completed",response:{id,status:"completed",output:[item]}},
      ]
      res.writeHead(200,{"Content-Type":"text/event-stream","Cache-Control":"no-cache"})
      res.end(stream.map((event,i)=>"event: "+event.type+"\ndata: "+
        JSON.stringify({...event,sequence_number:i})+"\n\n").join(""))
    } catch { res.writeHead(400).end() }
  })
  await new Promise(resolve=>fixture.listen(0,"127.0.0.1",resolve))
  const items=[]
  const finished=Promise.withResolvers()
  let client,timer
  try {
    client=await connect(enable,{
      config:[
        'model_provider="interview_fixture"', 'model="local-fixture"', 'sandbox_mode="read-only"',
        'features.apps=false', '[model_providers.interview_fixture]', 'name="Spydell fixture"',
        'wire_api="responses"', 'request_max_retries=0', 'stream_max_retries=0',
        'base_url="http://127.0.0.1:'+fixture.address().port+'/v1"'
      ],
      notify({method,params}) {
        if (["item/started","item/completed"].includes(method) && params.item?.type==="mcpToolCall")
          items.push(params.item)
        if (method==="turn/completed") finished.resolve(params.turn.status)
      }
    },card,project)
    const {rpc,threadId,uri,server}=client
    assert.match(uri,/^ui:\/\/spydell\//)
    await rpc("turn/start",{threadId,input:[{type:"text",text:"Открыть интервью",text_elements:[]}]})
    timer=setTimeout(()=>finished.resolve("timeout"),30000)
    assert.equal(await finished.promise,"completed")
    assert.equal(count,2)
    const {thread}=await rpc("thread/read",{threadId,includeTurns:true})
    const saved=thread.turns.flatMap(t=>t.items).filter(i=>i.type==="mcpToolCall")
    assert.equal(saved.length,1)
    assert.deepEqual(items.map(i=>i.status),["inProgress","completed"])
    for(const item of [...items,...saved]){
      assert.equal(item.tool,name)
      assert.equal(item.server,server)
      assert.equal(item.mcpAppUi?.resourceUri,uri)
      assert.equal(item.mcpAppUi?.preferredModelDisplayMode,"inline")
    }
    assert.deepEqual(saved[0].result.structuredContent.interview,card)
    for (const item of [items[1],saved[0]])
      assert.equal(item.result._meta?.["spydell/images"]?.["sample.png"],"data:image/png;base64,"+png)
    assert.equal(server,"spydell")
    console.log("OK · inline в обоих событиях и истории. Отображение проверяется в Desktop отдельно.")
  } finally {
    clearTimeout(timer)
    client?.close()
    fixture.close()
    fixture.closeAllConnections()
    await rm(project,{recursive:true,force:true})
  }
}
for (const enabled of [false,true]) await probe(enabled)
