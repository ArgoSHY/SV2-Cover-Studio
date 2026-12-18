import {Client} from '../../.local/synthv-agent-bridge-main/node_modules/@modelcontextprotocol/sdk/dist/esm/client/index.js'
import {StdioClientTransport} from '../../.local/synthv-agent-bridge-main/node_modules/@modelcontextprotocol/sdk/dist/esm/client/stdio.js'
import {fileURLToPath} from 'node:url'
import {readFileSync} from 'node:fs'
const cli=fileURLToPath(new URL('../../.local/synthv-agent-bridge-main/dist/src/cli.js',import.meta.url))
const client=new Client({name:'sv2-cover',version:'0.1.0'})
try {
 await client.connect(new StdioClientTransport({command:process.execPath,args:[cli]}))
 const [name,arg]=process.argv.slice(2)
 const {tools}=await client.listTools()
 if(name==='draft'){
   const args=JSON.parse(readFileSync(0,'utf8'))
   const invoke=async(name,params)=>{
     const result=await client.callTool({name,arguments:params})
     if(result.isError) throw Error(result.content[0].text)
     return JSON.parse(result.content[0].text)
   }
   const state=await invoke('sv_query',{action:'get_track_notes',args:{trackIndex:1},contextMode:'writeIntent'})
   if(state.track.noteCount||state.groupCount!==1||state.groups[0].instrumental||state.projectFile) throw Error('Expected blank track')
   const result=await invoke('sv_command',{action:'add_notes',args,contextId:state.groups[0].contextId})
   console.log(JSON.stringify(result))
 }
 else if(!name) console.log(tools.map(t=>t.name).join(' '))
 else if (!arg) console.log(JSON.stringify(tools.find(t=>t.name===name)?.inputSchema))
 else {
   const result=await client.callTool({name,arguments:JSON.parse(arg==='-'?readFileSync(0,'utf8'):arg)})
   console.log(result.content.map(c=>c.text).join('\n'))
   if(result.isError) process.exitCode=1
 }
} finally { await client.close() }
