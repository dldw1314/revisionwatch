"""Offline unit tests. python test_contract.py --live performs read-only HTTP checks."""
import json,unittest,sys
from datetime import datetime as DT,timezone
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.request import Request,urlopen

NAME='RevisionWatch'

class Clock:
    fromisoformat=DT.fromisoformat
    seconds=0
    @classmethod
    def now(cls,tz):
        return DT.fromtimestamp(1800000000+cls.seconds,tz)

def contract(live=False):
    def get(url,headers):
        if not live:
            raise ValueError()
        with urlopen(Request(url,headers=headers),timeout=18) as r:
            return NS(status=r.status,body=r.read())
    ident=lambda fn:fn
    gl=NS(vm=NS(UserError=ValueError),public=NS(view=ident,write=ident),message=NS(sender_address='0xABC'),
          nondet=NS(web=NS(get=get)),contract=NS(Contract=object),eq_principle=NS(strict_eq=lambda fn:fn()))
    env=dict(gl=gl,TreeMap=dict)
    exec(Path(__file__).with_name(NAME+'.py').read_text().replace('import genlayer as gl','').replace('from genlayer.storage import TreeMap',''),env)
    if not live:
        env['datetime']=Clock
    obj=env[NAME]()
    obj.cases={};obj.history={};obj.heads={}
    return obj,env

def reply(data):
    return NS(status=200,body=json.dumps(data).encode())
class Tests(unittest.TestCase):
    def setUp(self):
        self.c,self.e=contract()
        Clock.seconds=0
        self.data=[dict(sourceid="2",pages=1,total=2,lastupdated="2026-01-01"),
            [dict(countryiso3code="USA",indicator=dict(id="SP.POP.TOTL"),date=str(y),value=n,unit="",obs_status="") for y,n in [(2022,10000),(2023,10100)]]]
        self.e['gl'].nondet.web.get=lambda *a,**k:reply(self.data)
        self.args=['a','USA','2023','100']
    def test_history(self):
        row=self.c.register(*self.args)
        self.assertTrue(row['met'])
        k=row['key']
        with self.assertRaises(ValueError):self.c.register(*self.args)
        with self.assertRaises(ValueError):self.c.recheck(k)
        for value,status in [(10100,'UNCHANGED'),(10099,'NO_LONGER_MET'),(10101,'REVISED')]:
            Clock.seconds+=300
            self.data[1][1]['value']=value
            r=self.c.recheck(k)
            self.assertEqual(r['status'],status)
            self.assertEqual(self.c.get_case(k,'latest'),r)
        self.assertEqual(self.c.get_case(k,'0'),row)
    def test_denominator(self):
        self.args[-1]='101'
        k=self.c.register(*self.args)['key']
        Clock.seconds+=300
        self.data[1][0]['value']=9999
        self.assertEqual(self.c.recheck(k)['status'],'NOW_MET')
    def test_stale(self):
        k=self.c.register(*self.args)['key']
        for date,status in [('2026-07-01','UNCHANGED'),('2026-03-01','STALE'),('2099-01-01','STALE')]:
            Clock.seconds+=300
            self.data[0]['lastupdated']=date
            self.assertEqual(self.c.recheck(k)['status'],status)
        Clock.seconds+=300
        self.data=None
        self.assertEqual(self.c.recheck(k)['status'],'INSUFFICIENT')
    def test_bad_data(self):
        for change in [dict(value=True),dict(value=0),dict(value=None),dict(date='2023'),dict(countryiso3code='GBR'),dict(indicator={'id':'GDP'})]:
            orig=self.data[1][0]
            self.data[1][0]=dict(orig,**change)
            with self.assertRaises(ValueError):self.c.register(*self.args)
            self.data[1][0]=orig
        self.assertFalse(self.c.heads)
    def test_inputs(self):
        for i,v in enumerate([' ','A/B','1960','-10001']):
            args=self.args.copy();args[i]=v
            with self.assertRaises(ValueError):self.c.register(*args)
    def test_consensus(self):
        self.e['gl'].eq_principle.strict_eq=lambda fn:1/0
        with self.assertRaises(ZeroDivisionError):self.c.register(*self.args)
        self.assertFalse(self.c.history)

if __name__=='__main__':
    if '--live' in sys.argv:
        c,e=contract(True)
        for i,bps in enumerate(['80','90']):
            row=c.register(str(i),'USA','2023',bps)
            print(json.dumps(row))
    else:unittest.main()

