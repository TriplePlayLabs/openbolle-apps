import http.client,json,threading,unittest
from app import Server,Handler
class Protocol(unittest.TestCase):
 def setUp(self):
  self.s=Server(('127.0.0.1',0),Handler);self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start()
 def tearDown(self):self.s.shutdown();self.s.server_close();self.t.join()
 def request(self,path,body,headers=None):
  c=http.client.HTTPConnection('127.0.0.1',self.s.server_port,timeout=2);c.request('POST',path,body,headers or {'Content-Type':'application/json'});r=c.getresponse();raw=r.read();c.close();return r.status,json.loads(raw)
 def test_bounded_malformed_json_and_unknown_request(self):
  self.assertEqual(self.request('/actie','{bad-json')[0],400)
  self.assertEqual(self.request('/actie','x'*32769)[0],413)
  self.assertEqual(self.request('/actie','[]')[0],400)
  self.assertEqual(self.request('/actie','{}',{'Transfer-Encoding':'chunked','Content-Length':'2'})[0],400)
 def test_public_tools_and_setup_have_no_profiles(self):
  status,body=self.request('/mcp',json.dumps({'method':'tools/list','id':1}));self.assertEqual(status,200);self.assertEqual(body['result']['tools'],[])
  status,body=self.request('/blok/ontmoeten',json.dumps({'context':{'instellingen':{}}}));self.assertEqual(status,200);self.assertNotIn('schermen',body)
 def test_active_profile_requires_broker_authority(self):
  status,body=self.request('/actie',json.dumps({'context':{'instellingen':{'aan':True},'installatie':'fake','aanroep_token':'short'}}));self.assertEqual(status,403);self.assertNotIn('short',json.dumps(body))
 def test_malformed_photo_path_and_missing_authority(self):
  for path in ('/actie','/verwijderen','/foto/'+'a'*24+'?px=64'):
   self.assertEqual(self.request(path,json.dumps({'context':{'installatie':'ins_fake','instellingen':{'aan':True},'aanroep_token':'bad'}}))[0],403)
