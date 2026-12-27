import { GIFEncoder, quantize, applyPalette } from './vendor/gifenc.js'

function isClip(url) {
  return /^https:\/\/video\.twimg\.com\/[\w./%-]+\.mp4(?:\?[^#]*)?$/i.test(url)
}

let cache
async function resolve(source) {
  if (cache?.source === source) return cache.items
  if (isClip(source)) return [['video',source]]
  const match = source.match(/^(?:https?:\/\/)?(?:(?:www|mobile|m)\.)?(?:x|twitter)\.com\/(?:\w+|i\/web)\/status(?:es)?\/(\d{1,22})(?:\/(?:photo|video)\/(\d+))?\/?(?:[?#].*)?$/i)
  if (!match) throw Error('请粘贴完整的 X 帖子链接。')
  const [,id,selected] = match
  const res = await fetch('https://api.fxtwitter.com/i/status/'+id)
  const media = (await res.json()).tweet?.media?.all || []
  const items = []
  media.forEach((item,i)=>{
    const best = (item.variants || []).filter(v=>isClip(v.url))
      .sort((a,b)=>(b.bitrate||0)-(a.bitrate||0))[0]?.url || item.url
    if (isClip(best)) items.push([id+'-'+(i+1),best])
  })
  if (!items.length) throw Error('找不到视频或动图，请检查帖子是否公开。')
  const chosen = items.filter(([name])=>name===id+'-'+selected)
  cache = {source,items:chosen.length ? chosen : items}
  return cache.items
}

function waitFor(video,event) {
  return new Promise((ok,fail)=>{
    const timer=setTimeout(error,20000)
    function clear(){
      clearTimeout(timer)
      video.removeEventListener(event,done)
      video.removeEventListener('error',error)
    }
    function done(){clear();ok()}
    function error(){clear();fail(Error('浏览器无法解码这段视频，请下载 MP4。'))}
    video.addEventListener(event,done)
    video.addEventListener('error',error)
  })
}

async function encode(blob,start,length) {
  const clip=document.createElement('video')
  clip.muted=true
  clip.playsInline=true
  clip.preload='auto'
  const src=URL.createObjectURL(blob)
  try {
    const ready=waitFor(clip,'loadeddata')
    clip.src=src
    clip.load()
    await ready
    const duration=Math.min(length,clip.duration-start,20)
    if (!(duration>0)) throw Error('请检查 GIF 起点和时长。')
    const canvas=document.createElement('canvas')
    const scale=Math.min(1,480/Math.max(clip.videoWidth,clip.videoHeight))
    const w=canvas.width=Math.max(1,Math.round(clip.videoWidth*scale))
    const h=canvas.height=Math.max(1,Math.round(clip.videoHeight*scale))
    const ctx=canvas.getContext('2d',{willReadFrequently:true})
    const gif=GIFEncoder()
    const count=Math.max(1,Math.round(duration*10))
    for(let i=0;i<count;i++){
      const t=start+i*duration/count
      if(clip.currentTime!==t){
        const ready=waitFor(clip,'seeked')
        clip.currentTime=t
        await ready
      }
      ctx.drawImage(clip,0,0,w,h)
      const pixels=ctx.getImageData(0,0,w,h).data
      const palette=quantize(pixels,256)
      gif.writeFrame(applyPalette(pixels,palette),w,h,{
        palette,repeat:0,delay:Math.round(duration*100*(i+1)/count)*10-Math.round(duration*100*i/count)*10
      })
      document.querySelector('#gif').textContent='转换 '+Math.round(100*(i+1)/count)+'%'
    }
    gif.finish()
    return new Blob([gif.bytesView()],{type:'image/gif'})
  } finally {
    clip.removeAttribute('src')
    clip.load()
    URL.revokeObjectURL(src)
  }
}

export async function request(path,data){
  try {
    const items=await resolve(data.url)
    if(path==='parse') return Response.json(items)
    const [name,url]=items[data.index]
    const res=await fetch(url)
    if(!res.ok) throw Error('视频暂时无法下载，请稍后再试。')
    const max=250*1024*1024
    if(Number(res.headers.get('content-length'))>max) throw Error('视频超过 250 MB。')
    const blob=await res.blob()
    if(blob.size>max) throw Error('视频超过 250 MB。')
    const file=path==='gif'?await encode(blob,data.start,data.length):blob
    return new Response(file,{headers:{'Content-Disposition':'attachment; filename="X-'+name+'.'+path+'"'}})
  } catch(e) {
    if(e instanceof TypeError) throw Error('请确认当前网络能访问 FxTwitter 和 X 视频服务，再重试。')
    throw e
  }
}
