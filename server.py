import ipaddress
import os, sys, json, re, time, tempfile, subprocess, threading, shutil, functools, webbrowser
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT=Path(__file__).resolve().parent
PORT=8765
HOME=f'http://127.0.0.1:{PORT}'
slots=threading.BoundedSemaphore(2)
limit=250*1024*1024

def fetch(url):
    return urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 LoopDrop/1.0'}),timeout=30)

def valid(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.netloc=='video.twimg.com' and p.path.endswith('.mp4')

@functools.lru_cache(64)
def lookup(s,period):
    if not isinstance(s,str) or len(s)>2048: raise ValueError('请输入有效的链接。')
    s=s.strip()
    p=urlsplit(s if '://' in s else 'https://'+s)
    if valid(s): return [('video',s)]
    m=re.fullmatch(r'/(?:[\w]+|i/web)/status(?:es)?/(\d{1,22})(?:/(?:video|photo)/(\d{1,2}))?/?',p.path)
    if not m or not re.fullmatch(r'(?:(?:www|mobile|m)\.)?(x|twitter)\.com',p.netloc.lower()) or p.scheme not in ('https','http'):
        raise ValueError('请粘贴 X 帖子链接，例如 https://x.com/用户名/status/帖子编号')
    ident=m[1]
    items=[]
    for url in ['https://api.fxtwitter.com/i/status/'+ident,'https://cdn.syndication.twimg.com/tweet-result?id='+ident+'&token=1']:
        try:
            with fetch(url) as f: data=json.loads(f.read(3000000))
            tweet=data.get('tweet') or data
            for media in (tweet.get('media') or {}).get('all',[]) or tweet.get('mediaDetails',[]):
                variants=media.get('variants') or media.get('video_info',{}).get('variants',[])
                choices=[(v.get('bitrate') or 0,v['url']) for v in variants if valid(v.get('url',''))]
                u=max(choices)[1] if choices else media.get('url','')
                if valid(u):items.append((ident+'-'+str(len(items)+1),u))
            if items:break
        except Exception: continue
    if not items:raise ValueError('未找到可下载的视频或动图。请确认帖子公开且包含视频，或稍后重试。')
    if m[2] and 1<=int(m[2])<=len(items):return [items[int(m[2])-1]]
    return items

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def sendfile(self,data,kind,name=None,status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data) if isinstance(data,bytes) else os.fstat(data.fileno()).st_size))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        if name:self.send_header('Content-Disposition','attachment; filename="X-'+name+'"')
        self.end_headers()
        if isinstance(data,bytes):self.wfile.write(data)
        else:shutil.copyfileobj(data,self.wfile)
    def do_GET(self):
        if self.path=='/':self.sendfile((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        else:self.send_error(404)
    def do_POST(self):
        host=f'{self.server.server_address[0]}:{PORT}'
        if self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.headers.get('Content-Type')!='application/json':
            return self.send_error(403)
        try:
            args=json.loads(self.rfile.read(max(0,min(8192,int(self.headers.get('Content-Length',0))))))
            items=lookup(args['url'],int(time.time()/600))
            if self.path=='/parse':return self.sendfile(json.dumps(items).encode(),'application/json')
            if self.path not in ['/gif','/mp4']:return self.send_error(404)
            name,url=items[int(args['index'])]
            with slots,tempfile.TemporaryDirectory() as d:
                src=Path(d)/'clip.mp4'
                with fetch(url) as f,src.open('wb') as out:
                    while True:
                        block=f.read(262144)
                        if not block:break
                        if out.tell()+len(block)>limit:raise ValueError('源视频超过 250 MB，请选择较短的视频。')
                        out.write(block)
                if self.path=='/gif':
                    start=max(0,min(86400,float(args['start'])))
                    length=max(.1,min(20,float(args['length'])))
                    import imageio_ffmpeg
                    dest=Path(d)/'loop.gif'
                    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-protocol_whitelist','file','-f','mov','-ss',str(start),'-t',str(length),'-i',str(src),'-vf',"fps=12,scale='min(540,iw)':'min(540,ih)':force_original_aspect_ratio=decrease:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=bayer",'-loop','0',str(dest)],check=True,timeout=120)
                    if dest.stat().st_size<32:raise ValueError('请检查截取时间。')
                    with dest.open('rb') as f:self.sendfile(f,'image/gif',name+'.gif')
                else:
                    with src.open('rb') as f:self.sendfile(f,'video/mp4',name+'.mp4')
        except (ConnectionResetError,BrokenPipeError):pass
        except Exception as e:
            msg=str(e) if type(e)==ValueError else '处理失败，请检查网络或截取时间后重试。'
            self.sendfile(msg.encode(),'text/plain; charset=utf-8',status=400)

if __name__=='__main__':
    try:server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    except OSError:
        with fetch(HOME) as f:
            if b'LoopDrop' not in f.read(1000):raise
        webbrowser.open(HOME)
        sys.exit()
    try:
        addr=subprocess.check_output(['/usr/sbin/ipconfig','getifaddr','en0'],text=True).strip()
        if any(ipaddress.ip_address(addr) in ipaddress.ip_network(net) for net in ['192.168.0.0/16','172.16.0.0/12','10.0.0.0/8']):
            lan=ThreadingHTTPServer((addr,PORT),Handler)
            threading.Thread(target=lan.serve_forever,daemon=True).start()
            print(f'手机连接同一 Wi-Fi 后打开 http://{addr}:{PORT}/',flush=True)
    except (OSError,subprocess.CalledProcessError,ValueError):
        print('局域网不可用，仅本机访问。')
    if '--open' in sys.argv:webbrowser.open(HOME)
    server.serve_forever()
