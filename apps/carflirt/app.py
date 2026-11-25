"""Private CarFlirt app protocol. Browser/device traffic MUST go through the broker.
The only public response is health/tools metadata. No request values are logged.
"""
import json, os, re, threading, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from carflirt import Engine, Refused

MAX_BODY=32768
class Broker:
    def __init__(self,url=None):self.url=(url or os.environ.get('BROKER_URL','http://plugins:8000')).rstrip('/')
    def request(self,token,path,method='GET',body=None):
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9_-]{24,128}',token):raise Refused(403,'Geen geldige aanroep.')
        data=None if body is None else json.dumps(body).encode()
        rq=urllib.request.Request(self.url+path,data=data,method=method,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(rq,timeout=2) as response:raw=response.read(65537)
            if len(raw)>65536:raise ValueError('size')
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            e.close();raise Refused(e.code if e.code in (400,401,403,404,409,429) else 503,'Contact niet beschikbaar.' if e.code in (401,403,404) else 'Kan alleen als je stilstaat.' if e.code==409 else 'Even rustig. Probeer later opnieuw.' if e.code==429 else 'Aanroep niet beschikbaar.') from None
        except Exception:raise Refused(503,'Platform tijdelijk niet beschikbaar.') from None
    def context(self,envelope,mode='aanroep'):
        supplied=envelope.get('context')
        if not isinstance(supplied,dict):raise Refused(403,'Geen geldige aanroep.')
        token=supplied.get('aanroep_token');authoritative=self.request(token,'/plugin/v1/context')
        if not isinstance(authoritative,dict) or authoritative.get('plugin')!='carflirt' or authoritative.get('installatie')!=supplied.get('installatie') or authoritative.get('modus','aanroep')!=mode:
            raise Refused(403,'Geen geldige aanroep.')
        return {**authoritative,'aanroep_token':token}
    def contacts(self,ctx):return self.request(ctx['aanroep_token'],'/plugin/v1/contacten').get('contacten',[])
    def act(self,ctx,target,kind):return self.request(ctx['aanroep_token'],'/plugin/v1/contacten/'+target+'/'+kind,'POST',{})
    def profile(self,ctx,target):return self.request(ctx['aanroep_token'],'/plugin/v1/contacten/'+target+'/profiel')

class Service:
    def __init__(self,broker=None,engine=None):self.broker=broker or Broker();self.engine=engine or Engine()
    def call(self,path,envelope):
        if not isinstance(envelope,dict):raise Refused(400,'Ongeldig verzoek.')
        if path=='/mcp':
            if envelope.get('method')=='tools/list':return 200,{'jsonrpc':'2.0','id':envelope.get('id'),'result':{'tools':[]}},'application/json'
            raise Refused(404,'Geen spraaktools voor persoonsgegevens.')
        if path=='/verwijderen':
            ctx=self.broker.context(envelope,'verwijderen')
            with self.engine.lock:
                current=self.engine.people.get(ctx.get('persoon',''))
                if current and (current.installation==ctx['installatie'] and current.revision<=ctx.get('privacy_versie',0)):
                    self.engine.forget(ctx['persoon'])
            return 200,{'ok':True},'application/json'
        # Public static setup placeholder only: catalog contract probes have no broker.
        # Never mutate profiles or use supplied identity/settings on this path.
        if path=='/blok/ontmoeten' and isinstance(envelope.get('context'),dict) and (envelope['context'].get('instellingen') or {}).get('aan') is not True:
            return 200,{'blok':'ontmoeten','titel':'CarFlirt','waarde':'Uit','regels':['Stel CarFlirt in via Chrome.']},'application/json'
        ctx=self.broker.context(envelope,'actie' if path=='/actie' else 'aanroep')
        get=lambda target:self.broker.profile(ctx,target)
        match=re.fullmatch(r'/foto/([0-9a-f]{24})\?px=([0-9]{2,3})',path)
        if match:return 200,self.engine.photo(ctx,match[1],int(match[2]),get),'application/octet-stream'
        if path not in ('/blok/ontmoeten','/actie'):raise Refused(404,'Niet gevonden.')
        try:
            peers=self.engine.nearby(ctx);contacts=self.broker.contacts(ctx)
            blocked={c['persoon'] for c in contacts if c.get('geblokkeerd')}
            for target in peers:
                if target in blocked:continue
                try:self.broker.act(ctx,target,'gezien')
                except Refused:pass  # independently verified broker location/consent always wins
            contacts=self.broker.contacts(ctx)
            if path=='/blok/ontmoeten':return 200,self.engine.block(ctx,contacts,get),'application/json'
            result=self.engine.action(ctx,contacts,envelope.get('actie',''),envelope.get('antwoord',''),lambda target,kind:self.broker.act(ctx,target,kind))
            return 200,result,'application/json'
        except Refused:
            self.engine.forget(ctx.get('persoon',''));raise

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,handler,service=None):
        self.service=service or Service();self.slots=threading.BoundedSemaphore(16)
        super().__init__(address,handler)
    def process_request(self,request,address):
        request.settimeout(5)
        if not self.slots.acquire(False):self.shutdown_request(request);return
        try:super().process_request(request,address)
        except Exception:self.slots.release();raise
    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()
    def handle_error(self,request,address):pass

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,status,value,kind='application/json'):
        data=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def parse_request(self):
        if not super().parse_request():return False
        if sum(len(k)+len(v) for k,v in self.headers.items())>16384:self.send(431,{'fout':'Verzoek te groot.'});return False
        return True
    def do_GET(self):self.send(200,{'ok':True}) if self.path=='/gezond' else self.send(404,{'fout':'Niet gevonden.'})
    def do_POST(self):
        try:
            lengths=self.headers.get_all('Content-Length') or []
            if len(lengths)!=1 or not lengths[0].isdigit() or self.headers.get('Transfer-Encoding'):raise Refused(400,'Ongeldig verzoek.')
            n=int(lengths[0])
            if n<=0 or n>MAX_BODY:raise Refused(413,'Verzoek te groot.')
            raw=self.rfile.read(n)
            if len(raw)!=n:raise Refused(400,'Onvolledig verzoek.')
            value=json.loads(raw);status,result,kind=self.server.service.call(self.path,value)
            self.send(status,result,kind)
        except Refused as e:self.send(e.status,{'fout':e.text})
        except (ValueError,TypeError,KeyError):self.send(400,{'fout':'Ongeldig verzoek.'})
        except Exception:self.send(503,{'fout':'CarFlirt is even niet beschikbaar.'})

def sweep(engine,stop):
    while not stop.wait(1):
        with engine.lock:engine._expire()

if __name__=='__main__':
    service=Service();stop=threading.Event()
    thread=threading.Thread(target=sweep,args=(service.engine,stop),daemon=True);thread.start()
    try:Server(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler,service).serve_forever()
    finally:stop.set();thread.join(timeout=2)
