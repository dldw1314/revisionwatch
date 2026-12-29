from pathlib import Path
import json, hashlib, sys
from genlayer_py import create_client, create_account
from genlayer_py.chains import studionet

src=Path("RevisionWatch.py").read_bytes()
file=Path("studio.json")
account=create_account()
c=create_client(chain=studionet,account=account)
digest=hashlib.sha256(src).hexdigest()
log=json.loads(file.read_text()) if file.exists() else dict(sha256=digest,transactions=[])
assert log["sha256"]==digest

def save():
    file.write_text(json.dumps(log,indent=2))

def finish(row):
    r=c.wait_for_transaction_receipt(row["hash"],wait_until="finalized",interval=4000,retries=100)
    row.update(state=r["lifecycle"]["state"],outcome=r["lifecycle"]["outcome"],execution=r["txExecutionResultName"])
    if row["method"]=="deploy" and row["execution"]=="FINISHED_WITH_RETURN":
        log["address"]=r["data"]["contract_address"]
    save()
    print(row["state"],row["outcome"],row["execution"],log.get("address"))
    if (row["state"],row["outcome"],row["execution"])!=("finalized","accepted","FINISHED_WITH_RETURN"):
        raise RuntimeError("Inspect receipt before proceeding")

import time

def send(method,args):
    est=c.estimate_transaction_fees()
    fees={k:est[k] for k in ("distribution","feeValue","messageAllocations") if k in est}
    if method=="deploy":
        h=c.deploy_contract(code=src,args=[],fees=fees)
    else:
        h=c.write_contract(address=log["address"],function_name=method,args=args,fees=fees)
    row=dict(method=method,args=args,hash=h,sender=account.address)
    log["transactions"].append(row)
    save()
    print(method,h)
    finish(row)


def read(args):
    return c.read_contract(address=log["address"],function_name="get_case",args=args)

def step(i,method,args):
    if len(log["transactions"])==i:
        if sys.argv[1:]!=['--send']:
            raise RuntimeError('Missing transaction')
        if not getattr(step,'funded',False):
            c.fund_account(account.address,10**18)
            step.funded=True
        send(method,args)
    row=log['transactions'][i]
    assert row['method']==method and row['args']==args
    if not row.get("state") or sys.argv[1:]!=['--send']:
        finish(row)
    assert (row["state"],row["outcome"],row["execution"])==("finalized","accepted","FINISHED_WITH_RETURN")
    return row

def check(row,args):
    d=read(args)
    print(d,flush=True)
    assert d and d['key']==args[0]
    if 'result' in row:
        assert row['result']==d
    row['result']=d
    save()
    return d

if __name__=='__main__':
    step(0,'deploy',[])

    base=step(1,'register',['base','USA','2023','80'])
    key=base['sender'].lower()+'-base'
    first=check(base,[key,'0'])
    second=step(2,'register',['higher','USA','2023','90'])
    check(second,[second['sender'].lower()+'-higher','0'])
    if sys.argv[1:]==['--send']:
        time.sleep(max(0,first['ts']+310-time.time()))
    review=step(3,'recheck',[key])
    latest=check(review,[key,'1'])
    assert latest==read([key,'latest']) and first==read([key,'0'])
    assert latest['ts']-first['ts']>=300 and latest['baseline']==first['baseline']
