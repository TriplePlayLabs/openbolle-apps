import base64,copy,io,json,unittest
from PIL import Image
from carflirt import Engine,Refused,profile,photo_normalize
A='a'*64;B='b'*64

def photo():
    out=io.BytesIO();im=Image.new('RGB',(110,100),'#9c496b');exif=Image.Exif();exif[270]='private-test-metadata';im.save(out,'JPEG',exif=exif)
    return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
def context(actor=A,driving=False,sharing=True):
    return {'persoon':actor,'plugin':'carflirt','installatie':'ins_'+actor[:8],'privacy_versie':0,'rijdt':driving,'instellingen':{'aan':True,'volwassen':True,'delen':sharing,'bijnaam':'TestVos','kenteken':'AA123B','nummer':'0600000000','foto':photo()},'locatie':{'lat':52.,'lon':5.,'richting':90,'weg':'A2'}}
class EngineTests(unittest.TestCase):
    def setUp(self):self.now=100.;self.e=Engine(lambda:self.now);self.a=context();self.b=context(B);self.e.refresh(self.b,{})
    def contact(self,**extra):return [{'persoon':B,**extra}]
    def get(self,target):return profile(self.b['instellingen'])
    def block(self,**extra):return self.e.block(self.a,self.contact(**extra),self.get)
    def test_off_and_age_gate(self):
        for k in ('aan','volwassen'):
            a=copy.deepcopy(self.a);a['instellingen'][k]=False;self.assertEqual(self.e.nearby(a),[]);self.assertEqual(self.e.block(a,[],self.get)['waarde'],'Uit')
    def test_nearby_heading_road_and_radius(self):
        self.assertEqual(self.e.nearby(self.a),[B])
        for loc in ({'richting':270},{'weg':'N9'},{'lat':53.}):
            b=copy.deepcopy(self.b);b['locatie'].update(loc);self.e.forget(B);self.e.refresh(b,{});self.assertEqual(self.e.nearby(self.a),[])
    def test_no_heading_when_driving(self):
        self.a['locatie'].pop('richting');self.a['rijdt']=True;self.assertEqual(self.e.nearby(self.a),[])
    def test_stationary_unknown_heading(self):
        self.a['locatie'].pop('richting');self.assertEqual(self.e.nearby(self.a),[B])
    def test_location_and_profile_expire(self):
        self.e.refresh(self.a,{});self.now+=21;self.e._expire();self.assertIsNone(self.e.people[B].position)
        self.now+=120;self.e._expire();self.assertFalse(self.e.people)
    def test_incoming_and_nearby_do_not_disclose_number(self):
        self.b['instellingen']['nummer']='0612345678'
        raw=json.dumps(self.block(inkomend=True));self.assertNotIn('0612345678',raw);self.assertIn('Afwijzen',raw);self.assertIn('TestVos',raw)
    def test_share_off_neutral_and_only_wave(self):
        self.b['instellingen']['delen']=False;raw=json.dumps(self.block());self.assertNotIn('AA123B',raw);self.assertNotIn('TestVos',raw);self.assertNotIn('flirt-',raw);self.assertNotIn('foto',raw);self.assertIn('zwaai-',raw)
    def test_own_share_off_no_flirt(self):
        self.a['instellingen']['delen']=False;self.assertNotIn('flirt-',json.dumps(self.block()))
    def test_driving_unknown_has_no_private_screen(self):
        for state in (True,None):
            self.a['rijdt']=state;raw=json.dumps(self.block(verbonden=True));self.assertNotIn('schermen',raw);self.assertNotIn('TestVos',raw);self.assertNotIn('0600000000',raw)
    def test_connected_no_wave_or_flirt_and_has_number(self):
        raw=json.dumps(self.block(verbonden=True));self.assertIn('0600000000',raw);self.assertNotIn('zwaai-',raw);self.assertNotIn('flirt-',raw);self.assertIn('verbreek-',raw)
    def test_daily_receipts_hide_buttons(self):
        raw=json.dumps(self.block(gezwaaid=True,flirt_vandaag=True));self.assertNotIn('zwaai-',raw);self.assertNotIn('flirt-',raw)
    def test_persistent_block_hidden(self):self.assertNotIn('TestVos',json.dumps(self.block(geblokkeerd=True)))
    def test_reject_and_owner_bound_action_handle(self):
        block=self.block(inkomend=True);act=block['schermen'][0]['vraag']['actie'];calls=[]
        self.e.action(self.a,self.contact(),act,'nee',lambda t,k:calls.append((t,k)) or {})
        self.assertEqual(calls,[(B,'afwijzen')])
        with self.assertRaises(Refused):self.e.action(self.b,self.contact(),act,'ja',lambda t,k:{})
    def test_stale_handle_driving_and_unknown_action(self):
        block=self.block();act=block['schermen'][0]['vraag']['actie']
        self.a['rijdt']=True
        with self.assertRaises(Refused) as e:self.e.action(self.a,self.contact(),act,'ja',lambda t,k:{})
        self.assertEqual(e.exception.status,409);self.a['rijdt']=False;self.now+=121
        with self.assertRaises(Refused):self.e.action(self.a,self.contact(),act,'ja',lambda t,k:{})
    def test_encounter_is_standard_yes_no_split(self):
        s=self.block()['schermen'][0];self.assertEqual(s['soort'],'vraag');self.assertIn('foto',s)
        v=s['vraag'];self.assertEqual((v['ja'],v['ja_pictogram'],v['nee'],v['nee_pictogram']),('Flirt','hart','Zwaai','hand'));self.assertEqual(v['uitleg'],'AA123B')
        for answer,kind in (('ja','flirt'),('nee','zwaai')):
            calls=[];self.e.action(self.a,self.contact(),v['actie'],answer,lambda t,k:calls.append((t,k)) or {});self.assertEqual(calls,[(B,kind)])
        with self.assertRaises(Refused):self.e.action(self.a,self.contact(),v['actie'],'tik',lambda t,k:{})
    def test_single_choice_is_standard_card_button(self):
        s=self.block(gezwaaid=True)['schermen'][0];self.assertEqual(s['soort'],'kaarten');self.assertEqual(s['kaarten'][0]['knop']['pictogram'],'hart')
        for k in ('profiel','feest','kenteken','knoppen'):self.assertNotIn(k,s)
    def test_portrait_is_small_round_and_current_consent_checked(self):
        ref=self.block()['schermen'][0]['foto'];raw=self.e.photo(self.a,ref,64,self.get);self.assertEqual(len(raw),64*64*3);self.assertEqual(raw[8192],0)
        self.b['instellingen']['delen']=False
        with self.assertRaises(Refused):self.e.photo(self.a,ref,64,self.get)
    def test_photo_owner_bound_driving_and_expiry(self):
        ref=self.block()['schermen'][0]['foto']
        with self.assertRaises(Refused):self.e.photo(self.b,ref,64,self.get)
        self.a['rijdt']=True
        with self.assertRaises(Refused):self.e.photo(self.a,ref,64,self.get)
        self.a['rijdt']=False;self.now+=31
        with self.assertRaises(Refused):self.e.photo(self.a,ref,64,self.get)
    def test_exif_removed_and_oversized_or_nonjpeg_rejected(self):
        clean=photo_normalize(photo());raw=base64.b64decode(clean.split(',')[1]);self.assertNotIn(b'private-test-metadata',raw)
        with Image.open(io.BytesIO(raw)) as im:self.assertEqual(im.size,(160,160));self.assertFalse(im.getexif())
        for val in ('data:image/png;base64,aGVsbG8=','bad','data:image/jpeg;base64,'+'a'*20000):
            with self.assertRaises(ValueError):photo_normalize(val)
    def test_profile_fields_validated_no_real_names(self):
        for key,value in (('bijnaam','Real Name'),('nummer','123'),('kenteken','bad')):
            bad=copy.deepcopy(self.a['instellingen']);bad[key]=value
            with self.assertRaises(ValueError):profile(bad)
    def test_revision_change_and_old_context_rejected(self):
        self.e.refresh(self.a,{});self.a['privacy_versie']=1;self.e.refresh(self.a,{})
        self.a['privacy_versie']=0
        with self.assertRaises(Refused):self.e.refresh(self.a,{})
    def test_position_sweep_rejected(self):
        self.e.refresh(self.a,{});self.a['locatie']['lat']=53;self.assertEqual(self.e.nearby(self.a),[])

    def test_latest_notice_is_generic_and_stable_while_driving(self):
        self.a['rijdt']=True
        contacts=[{'persoon':B,'bericht':{'id':'new-notice','soort':'flirt','tot':200}}, {'persoon':'c'*64,'bericht':{'id':'older-notice','soort':'buurt','tot':100}}]
        first=self.e.block(self.a,contacts,self.get);again=self.e.block(self.a,contacts,self.get)
        self.assertEqual(first['melding']['id'],'new-notice');self.assertEqual(first['melding'],again['melding'])
        self.assertNotIn('TestVos',json.dumps(first));self.assertNotIn('schermen',first)

class ProtocolTests(unittest.TestCase):
    def test_static_setup_contract_without_identity_or_mutation(self):
        from app import Service
        service=Service();status,value,kind=service.call('/blok/ontmoeten',{'context':{'instellingen':{},'aanroep_token':'x'}})
        self.assertEqual(status,200);self.assertEqual(value['waarde'],'Uit');self.assertFalse(service.engine.people)
    def test_no_personal_voice_tools(self):
        from app import Service
        status,value,kind=Service().call('/mcp',{'method':'tools/list','id':1})
        self.assertEqual(value['result']['tools'],[])

class PrivacyFixes(unittest.TestCase):
    def test_jump_twice_and_ttl_expiry_remain_quarantined(self):
        now=[100.];e=Engine(lambda:now[0]);a=context(A);b=context(B);b['locatie']['lat']=53.
        e.refresh(a,{});e.refresh(b,{})
        a['locatie']['lat']=53.;self.assertEqual(e.nearby(a),[]);self.assertEqual(e.nearby(a),[])
        self.assertEqual(e.people[A].position,(52.,5.))
        now[0]=121.;self.assertEqual(e.nearby(a),[]);e.refresh(b,{})
        self.assertFalse(e._near(e.people[A],e.people[B]))
        now[0]=401.;e.refresh(b,{});self.assertEqual(e.nearby(a),[B])
    def test_sharing_off_viewer_never_resolves_profile_or_photo(self):
        from unittest.mock import Mock
        e=Engine();a=context(sharing=False);get=Mock(side_effect=AssertionError('No shared profile fetch'))
        raw=json.dumps(e.block(a,[{'persoon':B}],get));self.assertNotIn('TestVos',raw);self.assertNotIn('foto',raw);self.assertNotIn('flirt-',raw);get.assert_not_called()
        with self.assertRaises(Refused):e.photo(a,'f'*24,64,get)
    def test_decompression_bomb_warning_is_error(self):
        from unittest.mock import patch
        with patch.object(Image,'MAX_IMAGE_PIXELS',8000):
            with self.assertRaises(ValueError):photo_normalize(photo())
    def test_more_than_512_people_and_spatial_grid(self):
        from unittest.mock import patch
        e=Engine(lambda:100.);base=context(sharing=False)
        for i in range(1000):
            c=copy.deepcopy(base);c['persoon']=format(i+100,'064x');c['installatie']='ins_'+c['persoon'];c['locatie']['lat']=10+i*.01;e.refresh(c,{})
        self.assertEqual(len(e.people),1000)
        a=context(A);b=context(B);e.refresh(b,{})
        with patch.object(e,'_visible',wraps=e._visible) as check:
            self.assertEqual(e.nearby(a),[B]);self.assertLess(check.call_count,10)
