import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {mkdtempSync,rmSync,mkdirSync} from 'node:fs'
import {join,dirname} from 'node:path'
import {tmpdir} from 'node:os'
import {fileURLToPath} from 'node:url'
import {Client} from '@modelcontextprotocol/sdk/client/index.js'
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js'
const app=dirname(fileURLToPath(import.meta.url)), temp=mkdtempSync(join(tmpdir(),'wechat-reader-demo-'))
const env={...process.env,LOCALAPPDATA:temp}
const client=new Client({name:'offline-self-test',version:'1.0'})
try {
  const synth=spawnSync(join(app,'../python/python.exe'),['-X','utf8',join(app,'fixture.py'),temp],{env,encoding:'utf8'})
  assert.equal(synth.status,0,synth.stderr)
  await client.connect(new StdioClientTransport({command:process.execPath,args:[join(app,'reader.mjs')],env}))
  const schema=await client.listTools()
  assert.equal(schema.tools.length,3); assert.ok(schema.tools.every(t=>t.annotations.readOnlyHint))
  async function call(name,args){const r=await client.callTool({name,arguments:args});assert.ok(!r.isError,r.content[0].text);return JSON.parse(r.content[0].text)}
  assert.equal((await call('weflow_search_contacts',{keyword:'样例'})).contacts.length,1)
  const talker=(await call('weflow_list_sessions',{keyword:'样例群'})).sessions[0].username
  const q={talker,limit:1,keyword:'样例',start:'2026-11-17',end:'2026-11-20'}
  const r=await call('weflow_get_messages',q)
  assert.equal(r.messages[0].content,'样例文本，不是真实微信数据。')
  assert.equal(r.coverage.failed,0)
  assert.equal((await call('weflow_get_messages',{...q,keyword:'不存在'})).messages.length,0)
  console.log('通过：在隔离的加密样例库完成授权、联系人、群名定位、日期与关键词查询。未读取你的微信。')
}finally{await client.close();rmSync(temp,{force:true,recursive:true})}

