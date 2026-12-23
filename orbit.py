from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import os, time, secrets, subprocess, threading, webbrowser

root = Path(__file__).resolve().parent
token = '/' + secrets.token_hex(18) + '/'
lock = threading.Lock()
last = time.monotonic()
model = None

def separate(data):
    global model
    import numpy as np
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    if model is None:
        torch.set_num_threads(min(6, os.cpu_count() or 2))
        model = get_model('htdemucs').eval()
    x = torch.from_numpy(np.frombuffer(data, dtype='<f4').copy().reshape(2,-1))
    with torch.inference_mode():
        ref = x.mean(0)
        scale = ref.std().clamp_min(1e-6)
        x = (x-ref.mean())/scale
        stems = apply_model(model,x[None],device='cpu',split=True,overlap=.25,shifts=1)
        vocal = stems[0,model.sources.index('vocals')]*scale
        return vocal.contiguous().numpy().tobytes()

def reuse(data):
    import numpy as np
    import soundfile as sf
    original=np.frombuffer(data,dtype='<f4').reshape(2,-1)
    for mr in (root/'mr').glob('*-mr.wav'):
        voice=root/'voice'/(mr.name[:-7]+'-voice.wav')
        if not voice.is_file() or mr.is_symlink() or voice.is_symlink(): continue
        try:
            with sf.SoundFile(mr) as a, sf.SoundFile(voice) as b:
                if any(f.frames!=original.shape[1] or f.channels!=2 or f.samplerate!=44100 for f in (a,b)): continue
                for i in range(0,a.frames,65536):
                    mix=a.read(65536,dtype='float32')+b.read(65536,dtype='float32')
                    if not np.allclose(mix.T,original[:,i:i+65536],atol=2e-6,rtol=0): break
                else:
                    b.seek(0)
                    return b.read(dtype='float32').T.tobytes()
        except (OSError,RuntimeError):
            continue

def cached_audio(data,compute):
    import hashlib,tempfile
    folder=root/'.orbit-cache'
    folder.mkdir(exist_ok=True)
    path=folder/(hashlib.sha256(data).hexdigest()+'.f32')
    if path.is_file() and path.stat().st_size==len(data):
        return path.read_bytes()
    if not compute:
        return reuse(data)
    result=separate(data)
    try:
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
            f.write(result)
        Path(f.name).replace(path)
    except OSError:
        import traceback
        traceback.print_exc()
    return result

def save_audio(kind, name, data):
    import numpy as np
    import soundfile as sf
    import re
    folder=root/kind
    folder.mkdir(exist_ok=True)
    if folder.resolve()!=root/kind:
        raise ValueError('Invalid output folder')
    base=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', Path(name).stem)[:160].strip(' .') or 'track'
    samples=np.frombuffer(data,dtype='<f4').reshape(2,-1).T
    index=1
    while True:
        suffix='' if index==1 else f' ({index})'
        path=folder/f'{base}{suffix}-{kind}.wav'
        try:
            f=path.open('x+b')
            break
        except FileExistsError:
            if not path.is_symlink():
                try:
                    with sf.SoundFile(path) as old:
                        if old.samplerate==44100 and old.frames==len(samples) and old.channels==2 and all(
                            np.array_equal(old.read(65536,dtype='float32'),samples[i:i+65536])
                            for i in range(0,len(samples),65536)):
                            return path.name
                except (OSError,RuntimeError):
                    pass
            index+=1
    try:
        with f:
            sf.write(f,samples,44100,format='WAV',subtype='FLOAT')
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path.name

class Handler(BaseHTTPRequestHandler):
    def reply(self, body=b'', mime='text/plain', code=200):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global last
        if self.path not in (token,token+'ping'):
            return self.reply(code=404)
        last=time.monotonic()
        if self.path==token:
            return self.reply((root/'orbit.html').read_bytes(),'text/html; charset=utf-8')
        self.reply()

    def do_POST(self):
        action=self.path.removeprefix(token)
        if not self.path.startswith(token) or action not in ('lookup','separate','mr','voice','mash') or self.headers.get('Origin')!=origin:
            return self.reply(code=403)
        size=int(self.headers.get('Content-Length',0))
        if not 16<=size<=512*1024**2 or size%(4 if action=='mash' else 8):
            return self.reply(code=413)
        with lock:
            try:
                data=self.rfile.read(size)
                if len(data)!=size: return
                if action=='mash':
                    from mashup import mash
                    return self.reply(mash(data),'application/octet-stream')
                if action in ('mr','voice'):
                    from urllib.parse import unquote
                    name=unquote(self.headers.get('X-Track','track'))
                    saved=save_audio(action,name,data)
                    return self.reply(saved.encode('utf8'),'text/plain; charset=utf-8')
                result=cached_audio(data,action=='separate')
                if result is None: return self.reply(code=204)
            except Exception:
                import traceback
                traceback.print_exc()
                return self.reply(code=500)
            self.reply(result,'application/octet-stream')

if __name__=='__main__':
    import sys
    sys.stdout=sys.stderr=open(root/'orbit.log','w',encoding='utf8',buffering=1)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    origin='http://127.0.0.1:'+str(server.server_port)
    edge=Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
    if edge.exists():
        subprocess.Popen([str(edge),'--app='+origin+token,'--window-size=1160,800'])
    else:
        webbrowser.open(origin+token)
    server.timeout=5
    while lock.locked() or time.monotonic()-last<600:
        server.handle_request()

