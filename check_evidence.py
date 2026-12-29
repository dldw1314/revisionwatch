"""Read-only verification of the recorded StudioNet run."""
import json
from pathlib import Path
from collections import Counter
from studio import c, log

rows = log["transactions"]
notice = rows[1]["method"] == "verify"
assert len(rows) == (5 if notice else 4)
evidence = []
for i, row in enumerate(rows):
    tx = c.get_transaction(row["hash"])
    assert tx["lifecycle"]["state"] == "finalized"
    assert tx["lifecycle"]["outcome"] == "accepted"
    assert tx["txExecutionResultName"] == "FINISHED_WITH_RETURN"
    assert not tx["leader_only"]
    votes = tx["consensus_data"]["votes"]
    counts = Counter(votes.values())
    assert counts["agree"] > len(votes) // 2
    report = dict(hash=row["hash"], method=row["method"], lifecycle=tx["lifecycle"],
                  execution=tx["txExecutionResultName"], votes=votes, counts=counts,
                  initial_validators=tx["num_of_initial_validators"], leader_only=tx["leader_only"])
    if not i:
        assert tx["data"]["contract_address"].lower() == log["address"].lower()
    else:
        result = row["result"]
        args = [result["key"]]
        if not notice:
            args.append(str(result["index"]))
        actual = c.read_contract(address=log["address"], function_name="get_case", args=args)
        assert actual == result
        report.update(read_args=args, readback=actual)
        if notice:
            assert [actual[k] for k in ("paper","notice","expected")] == row["args"][1:]
            kind = ["retraction","correction","correction",None][i-1]
            assert actual["directions"] == ([[kind],[kind]] if kind else [[],[]])
            assert actual["status"] == ["CONFIRMED","CONFIRMED","TYPE_MISMATCH","NO_LINK"][i-1]
        elif i <= 2:
            assert actual["area"] == "USA" and actual["year"] == 2023
            assert actual["baseline"] == rows[1]["result"]["baseline"]
            _, a, b = actual["baseline"]
            assert actual["met"] == ((b-a)*10000 >= a*actual["min_bps"]) == (i == 1)
        else:
            base = rows[1]["result"]
            assert actual["ts"] >= base["ts"] + 300 and actual["key"] == base["key"]
            assert actual["observed"] == base["baseline"] and actual["status"] == "UNCHANGED"
    print(i, dict(counts), flush=True)
    evidence.append(report)
Path("consensus.json").write_text(json.dumps(dict(address=log["address"], receipts=evidence), indent=2))
