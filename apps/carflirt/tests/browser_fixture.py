"""Local-only real broker/vault fixture. No .env, hardware, external API or real profiles."""
import argparse,json,sys,tempfile,base64,io
from pathlib import Path
import yaml
from cryptography.fernet import Fernet
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--bolle',required=True);p.add_argument('--bundle',required=True);p.add_argument('--wasm',required=True);a=p.parse_args()
sys.path.insert(0,str(Path(a.bolle)/'platform/plugins'));sys.path.insert(0,str(ROOT))
import broker,kluis,instellingen
from carflirt import Engine
m=yaml.safe_load((ROOT/'app.yaml').read_text());tmp=tempfile.TemporaryDirectory();broker.DB=str((Path(tmp.name)/'fixture.db').resolve());kluis._f=Fernet(Fernet.generate_key());broker.manifesten['carflirt']=m
# Mirror broker startup: initialize the seed before request write transactions.
with broker.db() as db:
 kluis.persoon_init(db)
 db.execute('INSERT INTO installatie VALUES (?,?,?,?,1,?,?)',('ins_browser','test-device','carflirt','{}','0.1.0',0))
out=io.BytesIO();Image.open(ROOT/'tests/portrait.png').save(out,'JPEG');jpeg='data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
ctx={'persoon':'a'*64,'installatie':'ins_screenshot','rijdt':False,'instellingen':{'aan':True,'volwassen':True,'delen':True,'bijnaam':'TestVos','kenteken':'DEMO01','nummer':'0600000000','foto':jpeg}}
engine=Engine();peer={'delen':True,'bijnaam':'TestVos','kenteken':'DEMO01','nummer':'0600000000','foto':jpeg}
fixtures={kind:engine.block(ctx,[{'persoon':'b'*64,**extra}],lambda target:peer) for kind,extra in [('ontmoeten',{}),('verbonden',{'verbonden':True}),('flirt',{'inkomend':True})]}
fixtures['zwaaien']=engine.block({**ctx,'instellingen':{**ctx['instellingen'],'delen':False}},[{'persoon':'c'*64}],lambda target:peer) # wave-only: neutral profile
# review only: a plain yes/no question as any other app sends it (no photo), to compare with the encounter split
fixtures['vergelijk']={'blok':'garage','titel':'CarFlirt','kleur':'#D8446E','schermen':[{'soort':'vraag','titel':'Thuis','vraag':{'tekst':'Garage staat open. Dicht doen?','uitleg':'Garagedeur · sinds 18:02','ja':'Dicht','nee':'Laat','actie':'garage-dicht'}}]}
class H(broker.H):
 def gateway_ok(self):return True # authenticated device boundary is explicit in this USB fixture
 def do_GET(self):
  path=self.path.split('?')[0]
  if path=='/':return self.html(200,'<!doctype html><meta charset="utf-8"><div id="root"></div><canvas id="bolle" width="466" height="466"></canvas><script src="/bundle.js"></script>')
  if path=='/bundle.js':return self.send(200,Path(a.bundle).read_bytes(),'text/javascript')
  if path in ('/bollesim.js','/bollesim.wasm'):return self.send(200,(Path(a.wasm)/path[1:]).read_bytes(),'text/javascript' if path.endswith('.js') else 'application/wasm')
  if path=='/portrait.png':return self.send(200,(ROOT/'tests/portrait.png').read_bytes(),'image/png')
  if path=='/fixtures':return self.send(200,fixtures)
  if path=='/check':
   with broker.db() as db:
    values=instellingen.zicht(db,'ins_browser',m,json.loads(db.execute('SELECT instellingen FROM installatie').fetchone()[0]));values['plaintext_secret']=any('base64' in row[0] or '0600000000' in row[0] for row in db.execute('SELECT instellingen FROM installatie'))
   return self.send(200,values)
  self.headers['X-Bolle-Apparaat']='test-device';return super().do_GET()
 def do_PUT(self):self.headers['X-Bolle-Apparaat']='test-device';return super().do_PUT()
 def do_DELETE(self):self.headers['X-Bolle-Apparaat']='test-device';return super().do_DELETE()
server=broker.BoundedHTTPServer(('127.0.0.1',0),H);print(json.dumps({'port':server.server_port}),flush=True)
try:server.serve_forever()
finally:server.server_close();tmp.cleanup()
