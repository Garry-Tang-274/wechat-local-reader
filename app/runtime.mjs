import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {dirname,join} from 'node:path'
import {fileURLToPath} from 'node:url'
const run=promisify(execFile)
const app=dirname(fileURLToPath(import.meta.url))
const python=join(app,'..','python','python.exe')
async function query(action,request) {
  // Only the query travels in this private pipe. No account secret is passed to Node.
  const child=run(python,['-B','-X','utf8',join(app,'backend.py'),action],
    {windowsHide:true,timeout:120000,encoding:'utf8',maxBuffer:4*1024*1024})
  child.child.stdin.on('error',()=>{})
  child.child.stdin.end(JSON.stringify(request),'utf8')
  const result=JSON.parse((await child).stdout)
  if(!result.success) throw new Error(result.error||'读取失败。')
  return result
}
export async function openReader(){
  return {
    getSessions:keyword=>query('sessions',{keyword}),
    getContacts:(keyword,limit)=>query('contacts',{keyword,limit}),
    getMessagesWithShards:(talker,limit,offset,from)=>query('messages',{talker,limit,offset,from})
  }
}


