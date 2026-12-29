# RevisionWatch

Standalone GenVM v0.4 contract for reviewing a grant or reporting rule tied to annual population growth. It pins the first observed World Bank WDI population pair for an economy or aggregate. A later observer can test whether revisions to either year change the original threshold result. No payment, scheduled polling or historical vintage reconstruction.

## Interface

- register(nonce, area, year, min_bps). Example arguments ["case1","USA","2023","80"]. Use a lowercase alphanumeric nonce of 1–32 characters unique to the sender, a three-letter uppercase World Bank area, a completed year from 1961 onward and a signed whole basis-point threshold from -10000 to 10000. Returns a sender-scoped key. Missing or invalid baselines revert.
- recheck(key) is permissionless after 300 seconds since the latest observation. The cooldown applies to the entire case, including unavailable results.
- get_case(key, "0") returns the original observation. Supply a numeric index or "latest" to read subsequent results. Unknown cases return an empty dictionary.

Each validator reads the World Bank SP.POP.TOTL series and checks the indicator, area, units, observation flags, positive integer values, unique years and dataset date. Strict equality compares the normalized dataset date and ordered values. Disagreement can prevent a write. The date describes the dataset, not a per-observation revision time. The source is a single publisher.

The inclusive rule is (current population - prior population) * 10000 >= prior population * min_bps. No floating-point rounding. Changes are ordered prior year then current year, relative to the initial pair. UNCHANGED means equal values even if the dataset date changed. REVISED means changed values without a decision flip. NOW_MET and NO_LONGER_MET compare to the original rule. STALE covers backward or future dataset dates. INSUFFICIENT covers unusable data. Neither invalid observation replaces the high-water date.

## Reproduce

Run python test_contract.py for offline tests or python test_contract.py --live for read-only HTTP checks. The harness substitutes local storage, a synthetic sender and a single execution for consensus. live.jsonl contains local results only. The 2022–23 USA example met 80 bps but missed 90 bps. Both decision flips were tested with synthetic revisions only.

[World Bank example](https://api.worldbank.org/v2/country/USA/indicator/SP.POP.TOTL?date=2022:2023&format=json)

## GenLayer StudioNet

[Contract 0xFb1D77ea808895C96e3c7E39A4b5dF76a1919977](https://explorer-studio.genlayer.com/address/0xFb1D77ea808895C96e3c7E39A4b5dF76a1919977)

[Transaction hashes and results](studio.json) / [Receipt checks and readbacks](consensus.json)

With genlayer-py 0.19.0, run `python check_evidence.py` from this directory for read-only verification. It checks the source hash, deployment address, finality, execution, majority votes and stored reports. The fixture assertions target this recorded run. For a fresh deployment use a separate copy without studio.json or consensus.json. Running `python studio.py --send` there funds an ephemeral StudioNet account and sends test transactions. Keep the original evidence files intact.

- [deploy](https://explorer-studio.genlayer.com/transactions/0x95fc42a1dfb0107809a049dbcbb68eaebda1291a04912bebca29adfc695f1323)
- [register base, USA, 2023, 80](https://explorer-studio.genlayer.com/transactions/0x0afe6bb8ca92746e31f87e4911e49caed031b7df0ac8b85f441f4cfccad342bf)
- [register higher, USA, 2023, 90](https://explorer-studio.genlayer.com/transactions/0x1f4a0125d467bc784c23a1930076460a2c4612c76840456242e39ba89175f46f)
- [recheck 0x042b2bec4fcb0278a233d099c8171d5701a47f6f-base](https://explorer-studio.genlayer.com/transactions/0x81387cbee5465f99e1f970c6e1c3f4a57bef45485d52f7781030749b0e6664ff)

StudioNet recorded two USA baselines for 2022-23. Growth of 0.826% rounded met 80 bps and missed 90 bps. A recheck 313 seconds later returned UNCHANGED. Decision flips were simulated offline only.
