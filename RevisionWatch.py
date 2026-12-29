# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
import json
import re
import genlayer as gl
from genlayer.storage import TreeMap
from datetime import datetime, timezone


def require(ok):
    if not ok:
        raise gl.vm.UserError("Invalid watch, unavailable baseline or early recheck")


def source(area, year):
    return f"https://api.worldbank.org/v2/country/{area}/indicator/SP.POP.TOTL?date={year-1}:{year}&format=json"


def observe(area, year):
    try:
        r = gl.nondet.web.get(source(area, year), headers={"Accept":"application/json"})
        if r.status != 200:
            return "null"
        meta, rows = json.loads(r.body.decode())
        if (meta["sourceid"] != "2" or meta["pages"] != 1 or meta["total"] != 2
                or len(rows) != 2):
            return "null"
        vintage = meta["lastupdated"]
        if datetime.fromisoformat(vintage).date().isoformat() != vintage:
            return "null"
        values = {}
        for row in rows:
            n = row["value"]
            if (row["countryiso3code"] != area or row["indicator"]["id"] != "SP.POP.TOTL"
                    or row["obs_status"] != "" or row["unit"] != ""
                    or type(n) is not int or n <= 0 or row["date"] in values):
                return "null"
            values[row["date"]] = n
        return json.dumps([vintage, values[str(year-1)], values[str(year)]])
    except Exception:
        return "null"


def margin(pair, bps):
    return (pair[2]-pair[1])*10000 - pair[1]*bps


def assess(base, current, bps):
    if not current:
        return {"status":"INSUFFICIENT"}
    if current[0] < base[0]:
        return {"status":"STALE"}
    before, after = margin(base,bps), margin(current,bps)
    status = "UNCHANGED" if base[1:] == current[1:] else "REVISED"
    if (before >= 0) != (after >= 0):
        status = "NOW_MET" if after >= 0 else "NO_LONGER_MET"
    return dict(status=status, baseline_met=before>=0, met=after>=0,
                changes=[current[i]-base[i] for i in (1,2)])


class RevisionWatch(gl.contract.Contract):
    history: TreeMap[str,str]
    heads: TreeMap[str,str]

    def __init__(self):
        pass

    @gl.public.write
    def register(self, nonce: str, area: str, year: str, min_bps: str) -> dict:
        key = str(gl.message.sender_address).lower()+"-"+nonce
        now = datetime.now(timezone.utc)
        require(re.fullmatch("[a-z0-9]{1,32}",nonce) and key not in self.heads)
        require(re.fullmatch("[A-Z]{3}",area) and re.fullmatch("[0-9]{4}",year)
                and 1961 <= int(year) < now.year)
        require(re.fullmatch("0|-?[1-9][0-9]{0,4}",min_bps) and abs(int(min_bps))<=10000)
        y, b = int(year), int(min_bps)
        base = json.loads(gl.eq_principle.strict_eq(lambda: observe(area,y)))
        require(base and base[0]<=now.date().isoformat())
        row = dict(key=key,area=area,year=y,min_bps=b,source=source(area,y),baseline=base,
                   index=0,status="BASELINE",met=margin(base,b)>=0,ts=int(now.timestamp()),latest_vintage=base[0])
        self.history[key+":0"] = json.dumps(row)
        self.heads[key] = "0"
        return row

    @gl.public.write
    def recheck(self, key: str) -> dict:
        require(key in self.heads)
        first = json.loads(self.history[key+":0"])
        prev = json.loads(self.history[key+":"+self.heads[key]])
        now = datetime.now(timezone.utc)
        require(int(now.timestamp()) >= prev["ts"]+300)
        area,y = first["area"],first["year"]
        current = json.loads(gl.eq_principle.strict_eq(lambda: observe(area,y)))
        latest = prev["latest_vintage"]
        base = first["baseline"]
        if current and not latest <= current[0] <= now.date().isoformat():
            result = dict(status="STALE")
        else:
            result = assess(base,current,first["min_bps"])
            if current:
                latest = current[0]
        i = prev["index"]+1
        row = dict(result,key=key,index=i,ts=int(now.timestamp()),observed=current,
                   baseline=base,latest_vintage=latest,min_bps=first["min_bps"],source=first["source"])
        self.history[key+":"+str(i)] = json.dumps(row)
        self.heads[key] = str(i)
        return row

    @gl.public.view
    def get_case(self, key: str, index: str) -> dict:
        if key not in self.heads:
            return {}
        if index=="latest":
            index=self.heads[key]
        require(re.fullmatch("[0-9]{1,12}",index))
        k=key+":"+index
        return json.loads(self.history[k]) if k in self.history else {}
