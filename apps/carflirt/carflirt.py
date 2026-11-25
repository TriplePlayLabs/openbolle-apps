"""CarFlirt matching engine. No network, disk, logging or real-name fields.

Only pseudonyms, consent flags and short-lived positions are cached here. Personal
profiles are resolved from the broker on demand; durable consent belongs to its vault.
"""
from collections import OrderedDict
from dataclasses import dataclass
import base64
import io
import math
import re
import secrets
import threading
import time
import warnings
from PIL import Image, ImageOps, ImageDraw

POSITION_TTL = 20
PROFILE_TTL = 120
PHOTO_TTL = 30
RADIUS_M = 150
MAX_PEOPLE = 16384
JUMP_LOCK = 300
MAX_PHOTO = 8192
MAX_LINKS = 32768
MAX_PORTRAITS = 16384

class Refused(Exception):
    def __init__(self, status, text): self.status, self.text = status, text

@dataclass
class Person:
    actor: str
    installation: str
    sharing: bool
    driving: bool
    seen: float
    revision: int
    position: tuple | None
    heading: float | None
    road: str
    positioned: float


def distance(a, b):
    la, lo, lb, lob = map(math.radians, (*a, *b))
    d = math.sin((lb-la)/2)**2 + math.cos(la)*math.cos(lb)*math.sin((lob-lo)/2)**2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(d)))


PHOTO_PX=160  # stored/re-encoded size; Bolle shows a 148-168 px round avatar

def photo_normalize(value):
    """Defence in depth: JPEG only, bounded decode, fresh image without metadata."""
    if not isinstance(value, str) or not value.startswith('data:image/jpeg;base64,'): raise ValueError('foto')
    try: raw = base64.b64decode(value.split(',',1)[1], validate=True)
    except Exception: raise ValueError('foto') from None
    if len(raw) > MAX_PHOTO: raise ValueError('foto')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            return _photo_clean(raw)
    except Exception: raise ValueError('foto') from None

def _photo_clean(raw):
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format != 'JPEG' or max(source.size)>512: raise ValueError('foto')
            im = ImageOps.fit(ImageOps.exif_transpose(source).convert('RGB'), (PHOTO_PX,PHOTO_PX), Image.Resampling.LANCZOS)
            # New raster object drops EXIF, comments and ICC metadata.
            clean=Image.new('RGB',(PHOTO_PX,PHOTO_PX));clean.paste(im)
            for q in (65,50,38):
                out=io.BytesIO();clean.save(out,'JPEG',quality=q,optimize=True)
                if len(out.getvalue())<=MAX_PHOTO:break
    except Exception: raise ValueError('foto') from None
    if len(out.getvalue())>MAX_PHOTO: raise ValueError('foto')
    return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()


def profile(settings):
    sharing=settings.get('delen') is True
    result={'delen':sharing}
    if not sharing: return result
    nick=settings.get('bijnaam','');plate=re.sub(r'[- ]','',str(settings.get('kenteken',''))).upper()
    phone=re.sub(r'[ -]','',str(settings.get('nummer','')))
    if phone.startswith('+316'):phone='06'+phone[4:]
    if not isinstance(nick,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,12}',nick):raise ValueError('bijnaam')
    if not re.fullmatch(r'[A-Z0-9]{6,8}',plate):raise ValueError('kenteken')
    if not re.fullmatch(r'06[0-9]{8}',phone):raise ValueError('nummer')
    result.update(bijnaam=nick,kenteken=plate,nummer=phone,foto=photo_normalize(settings.get('foto')))
    return result


class Engine:
    def __init__(self, clock=time.monotonic):
        self.clock=clock;self.lock=threading.RLock()
        self.people=OrderedDict();self.selected={};self.links={};self.photos={};self.quarantine={};self.grid={};self.last_expire=-1e9

    def _expire(self):
        now=self.clock()
        if now-self.last_expire<1:return
        self.last_expire=now
        self.quarantine={k:v for k,v in self.quarantine.items() if v>now}
        for actor,p in list(self.people.items()):
            if now-p.positioned>POSITION_TTL:
                self._ungrid(p);p.position=None;p.heading=None;p.road=''
            if now-p.seen>PROFILE_TTL:self._forget(actor)
        for mapping in (self.links,self.photos):
            for key,item in list(mapping.items()):
                if item[-1]<=now:mapping.pop(key,None)

    def _forget(self,actor,reset_rates=True):
        old=self.people.pop(actor,None)
        if old:self._ungrid(old)
        self.selected.pop(actor,None)
        for mapping in (self.links,self.photos):
            for key,item in list(mapping.items()):
                if actor in item[:2]:mapping.pop(key,None)
        for who,other in list(self.selected.items()):
            if other==actor:self.selected.pop(who,None)

    def forget(self,actor):
        with self.lock:self._forget(actor)

    def _cell(self,position):
        lat,lon=map(math.radians,position);r=6371000/200
        return (math.floor(r*math.cos(lat)*math.cos(lon)),math.floor(r*math.cos(lat)*math.sin(lon)),math.floor(r*math.sin(lat)))

    def _ungrid(self,p):
        if p.position:
            key=self._cell(p.position);bucket=self.grid.get(key)
            if bucket is not None:
                bucket.discard(p.actor)
                if not bucket:self.grid.pop(key,None)

    def _near(self,a,b):
        now=self.clock()
        if self.quarantine.get(a.actor,0)>now or self.quarantine.get(b.actor,0)>now:return False
        if a.actor==b.actor or not a.position or not b.position:return False
        if now-a.positioned>POSITION_TTL or now-b.positioned>POSITION_TTL:return False
        if distance(a.position,b.position)>RADIUS_M:return False
        if a.road and b.road and a.road!=b.road:return False
        if a.heading is not None and b.heading is not None:
            if abs((a.heading-b.heading+180)%360-180)>60:return False
        elif a.driving or b.driving:
            # No claiming same-direction traffic from unknown GPS headings.
            return False
        return True

    def _visible(self,a,b):return self._near(a,b)
    def refresh(self,ctx,state):
        """Caller supplies AUTHORITATIVE broker context, never a public request body."""
        self._expire();now=self.clock();actor=ctx.get('persoon');iid=ctx.get('installatie')
        if not isinstance(actor,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}',actor) or not isinstance(iid,str):raise Refused(403,'Geen geldig profiel.')
        settings=ctx.get('instellingen') or {}
        if settings.get('aan') is not True or settings.get('volwassen') is not True:
            self._forget(actor);return None
        try:data=profile(settings)
        except ValueError:self._forget(actor);return None
        previous=self.people.get(actor);revision=ctx.get('privacy_versie',0)
        if previous and revision<previous.revision:raise Refused(409,'Instellingen zijn gewijzigd.')
        if previous and (previous.sharing != data['delen'] or previous.installation!=iid or revision!=previous.revision):
            self._forget(actor,reset_rates=False);previous=None
        if actor not in self.people and len(self.people)>=MAX_PEOPLE:self._forget(next(iter(self.people)))
        loc=ctx.get('locatie') or {};position=None;heading=None;road=''
        try:
            lat,lon=float(loc['lat']),float(loc['lon'])
            if math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180:position=(lat,lon)
            h=loc.get('richting')
            if type(h) in (int,float) and math.isfinite(h) and 0<=h<360:heading=float(h)
            r=loc.get('weg','')
            if isinstance(r,str) and re.fullmatch(r'[ANES][0-9]{1,4}',r):road=r
        except (ValueError,TypeError,KeyError):pass
        positioned=now
        if previous and previous.position and position:
            # Resist fast map sweeping; this is not hardware/GPS attestation.
            elapsed=max(.1,now-previous.positioned)
            if distance(previous.position,position)>200+70*elapsed:
                self.quarantine[actor]=now+JUMP_LOCK
                position=previous.position;heading=previous.heading;road=previous.road
                positioned=previous.positioned
        if self.quarantine.get(actor,0)>now:
            position=previous.position if previous else None
            heading=previous.heading if previous else None;road=previous.road if previous else ''
            positioned=previous.positioned if previous else now
        p=Person(actor,iid,data['delen'],ctx.get('rijdt') is not False,now,revision,position,heading,road,positioned)
        old=self.people.pop(actor,None)
        if old:self._ungrid(old)
        self.people[actor]=p
        if p.position:self.grid.setdefault(self._cell(p.position),set()).add(actor)
        return p

    def _link(self,owner,target):
        # The device only sees a pair-bound, expiring action handle, never installation IDs.
        for token,value in self.links.items():
            if value[:2]==(owner,target) and value[2]>self.clock()+5:return token
        token=secrets.token_hex(8);self.links[token]=(owner,target,self.clock()+PROFILE_TTL)
        if len(self.links)>MAX_LINKS:self.links.pop(next(iter(self.links)))
        return token

    def _photo(self,owner,target):
        for token,value in self.photos.items():
            if value[:2]==(owner,target) and value[2]>self.clock()+5:return token
        token=secrets.token_hex(12);self.photos[token]=(owner,target,self.clock()+PHOTO_TTL)
        if len(self.photos)>MAX_PORTRAITS:self.photos.pop(next(iter(self.photos)))
        return token

    def _nearby(self,p):
        if not p.position:return []
        from itertools import product
        cell=self._cell(p.position);candidates=set()
        for offset in product((-1,0,1),repeat=3):candidates.update(self.grid.get(tuple(a+b for a,b in zip(cell,offset)),()))
        peers=[self.people[actor] for actor in candidates if actor in self.people and self._visible(p,self.people[actor])]
        peers.sort(key=lambda q:distance(p.position,q.position))
        return peers

    def nearby(self,ctx):
        with self.lock:
            p=self.refresh(ctx,{})
            return [q.actor for q in self._nearby(p)][:8] if p else []

    def block(self,ctx,contacts,get_profile):
        with self.lock:
            p=self.refresh(ctx,{})
            result={'blok':'ontmoeten','titel':'CarFlirt','kleur':'#D8446E','waarde':'','regels':[]}
            if not p:
                result.update(waarde='Uit',schermen=[{'soort':'waarde','titel':'CarFlirt','waarde':'Uit','regel':'Stel in via Chrome'}]);return result
            contacts=[c for c in contacts if not c.get('geblokkeerd')]
            notices=[c['bericht'] for c in contacts if c.get('bericht')]
            if notices:
                event=max(notices,key=lambda n:n.get('tot',0));label={'buurt':'Een Bolle in de buurt','zwaai':'Iemand zwaait naar je','flirt':'Iemand flirt met je','verbonden':'Wederzijdse flirt'}.get(event['soort'],'CarFlirt')
                result['melding']={'id':event['id'],'titel':label[:23],'icoon':'hart','kleur':'#D8446E','geluid':'SFX_MSG','vorm':'bericht'}
            # No identities, photos, number or action handles in a driving/unknown-motion response.
            if p.driving:return result
            if not contacts:
                result['schermen']=[{'soort':'waarde','titel':'CarFlirt','waarde':'Rustig','regel':'Niemand in de buurt'}];return result
            selected=self.selected.get(p.actor)
            c=next((x for x in contacts if x['persoon']==selected),contacts[0]);target=c['persoon'];self.selected[p.actor]=target
            data=get_profile(target) if p.sharing else {'delen':False};handle=self._link(p.actor,target);photo={}
            if data.get('delen') and data.get('foto'):photo={'foto':self._photo(p.actor,target)}
            nick=data.get('bijnaam','Een Bolle dichtbij')
            # Standard BolleOS screens only: the yes/no split (photo round on the split line), a card, buttons.
            plate=data.get('kenteken','') if data.get('delen') else ''
            plate=plate if isinstance(plate,str) and re.fullmatch(r'[A-Z0-9-]{1,8}',plate) else ''
            screens=[]
            if c.get('verbonden'):
                # Connected people no longer get wave/flirt requests: a standard card with photo, nickname and number.
                screens.append({'soort':'kaarten','titel':'Verbonden',**photo,'kaarten':[{'titel':nick,'tekst':data.get('nummer','Delen staat uit'),'bron':'Alleen met elkaar gedeeld'}]})
            else:
                if c.get('inkomend') and not c.get('flirt_vandaag') and data.get('delen') and p.sharing:
                    screens.append({'soort':'vraag','titel':'CarFlirt',**photo,'vraag':{'tekst':'Iemand flirt met je','uitleg':'Afwijzen verbergt voorgoed','ja':'Flirt','ja_pictogram':'hart','nee':'Afwijzen','actie':'flirt-'+handle}})
                wave=not c.get('gezwaaid');flirt=bool(data.get('delen') and p.sharing and not c.get('flirt_vandaag'))
                if wave and flirt:
                    # One yes/no split: Flirt (yes half, app colour) and Zwaai (no half); 'ontmoet' maps the half.
                    screens.append({'soort':'vraag','titel':nick,**photo,'vraag':{'tekst':nick,'uitleg':plate or 'In de buurt','ja':'Flirt','ja_pictogram':'hart','nee':'Zwaai','nee_pictogram':'hand','actie':'ontmoet-'+handle}})
                else:
                    card={'titel':nick}
                    if plate:card['tekst']=plate
                    if c.get('gezwaaid'):card['bron']='Vandaag al gezwaaid'
                    if wave:card['knop']={'tekst':'Zwaai','pictogram':'hand','actie':'zwaai-'+handle}
                    elif flirt:card['knop']={'tekst':'Flirt','pictogram':'hart','actie':'flirt-'+handle}
                    screens.append({'soort':'kaarten','titel':'CarFlirt',**photo,'kaarten':[card]})
            screens.append({'soort':'knoppen','titel':'Veilig contact','knoppen':[
                {'tekst':'Verbreek' if c.get('verbonden') else 'Afwijzen','actie':('verbreek-' if c.get('verbonden') else 'afwijzen-')+handle,'pictogram':'kruis'},
                {'tekst':'Blokkeer','actie':'blokkeer-'+handle,'pictogram':'slot'},
                {'tekst':'Meld misbruik','actie':'meld-'+handle,'pictogram':'info'},
                {'tekst':'Volgende','actie':'volgende','pictogram':'pijl'}]})
            result['schermen']=screens[:4];return result

    def action(self,ctx,contacts,action,answer,perform):
        with self.lock:
            p=self.refresh(ctx,{})
            if not p:raise Refused(403,'Stel CarFlirt eerst in.')
            if p.driving:raise Refused(409,'Kan alleen als je stilstaat.')
            peers=[c['persoon'] for c in contacts if not c.get('geblokkeerd')]
            if action=='volgende':
                if peers:
                    old=self.selected.get(p.actor);i=peers.index(old) if old in peers else -1
                    self.selected[p.actor]=peers[(i+1)%len(peers)]
                return {'tekst':'Volgend profiel.'}
            try:kind,token=action.split('-',1);owner,target,until=self.links[token]
            except (ValueError,KeyError):raise Refused(404,'Dit contact is verlopen.') from None
            if owner!=p.actor or until<=self.clock() or target not in peers:raise Refused(404,'Dit contact is verlopen.')
            if answer not in ('tik','ja','nee'):raise Refused(400,'Onbekend antwoord.')
            if kind=='ontmoet':
                if answer not in ('ja','nee'):raise Refused(400,'Onbekend antwoord.')
                kind='flirt' if answer=='ja' else 'zwaai'
            if kind=='flirt' and answer=='nee':kind='afwijzen'
            if kind not in ('zwaai','flirt','afwijzen','blokkeer','meld','verbreek'):raise Refused(400,'Onbekende actie.')
            result=perform(target,kind)
            return {'tekst':result.get('tekst','Doorgegeven.')}

    def photo(self,ctx,token,px,get_profile):
        with self.lock:
            self._expire()
            if ctx.get('rijdt') is not False:raise Refused(409,'Kan alleen als je stilstaat.')
            if (ctx.get('instellingen') or {}).get('delen') is not True:raise Refused(404,'Foto niet beschikbaar.')
            owner,target,until=self.photos.get(token,('', '',0))
            if owner!=ctx.get('persoon') or until<=self.clock():raise Refused(404,'Foto niet beschikbaar.')
            if type(px) is not int or not 16<=px<=192:raise Refused(400,'Ongeldige fotoafmeting.')
            # Resolve current broker consent on EVERY fetch. A cached reference is not permission.
            data=get_profile(target)
            if not data.get('delen'):raise Refused(404,'Foto niet beschikbaar.')
            try:raw=base64.b64decode(photo_normalize(data['foto']).split(',',1)[1])
            except (ValueError,KeyError):raise Refused(404,'Foto niet beschikbaar.') from None
            with Image.open(io.BytesIO(raw)) as source:im=ImageOps.fit(source.convert('RGB'),(px,px),Image.Resampling.LANCZOS)
            alpha=Image.new('L',(px*4,px*4));ImageDraw.Draw(alpha).ellipse((0,0,px*4-1,px*4-1),fill=255)
            alpha=alpha.resize((px,px),Image.Resampling.LANCZOS);rgb=bytearray()
            pixels=im.tobytes()
            for i in range(0,len(pixels),3):
                r,g,b=pixels[i:i+3]
                v=((r>>3)<<11)|((g>>2)<<5)|(b>>3);rgb.extend((v&255,v>>8))
            return bytes(rgb)+alpha.tobytes()
