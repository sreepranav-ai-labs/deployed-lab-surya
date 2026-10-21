# Surya Assurance lab: motor claims intake

A companion lab for *Deployed: How Forward Deployed Engineers Take Frontier AI Into Production* by Venkata Ramana Sudhakar Polavarapu. Part of [Sree Pranav AI Labs](https://github.com/sreepranav-ai-labs).

## The situation

Surya Assurance receives first notices of loss (FNOL) for motor claims as typed forms, free-text emails and scanned forms. Handlers retype every one into the claims system, check it against the policy and decide who should handle it. Simple claims wait behind complicated ones.

Your job is to take the retyping away without letting a single claim that needs a person slip through as "simple".

## What this lab builds

| Milestone | What you get | Book chapters |
| --- | --- | --- |
| **m1-intake** (this release) | Field extraction with quotes, code that re-reads and checks every quoted value, policy matching with OCR correction, red-flag scanning, three routes, and a safety-first regression gate | 5, 6, 7, 13 |
| m2-router | A claims routing agent with a fraud-signal tool and an adjuster hand-off | 8, 9 |
| m3-aws | The same system on Amazon Bedrock, Textract and Step Functions, with service levels and cost | 5, 14 |

## Who decides

- **The model** finds the fields in whatever the claimant sent, and quotes the words that give the incident date and the amount.
- **Code** re-reads those quotes itself: the whole amount at the quoted position (so "Rs. 2," cannot pass for "Rs. 2,06,000"), and a date that is not labelled as a report date. It corrects OCR errors in policy numbers, matches policy and registration to the record, checks cover, period and limits, and scans for red-flag words (theft, hospital, police).
- **Code decides the route**: FAST_TRACK only when every check passes; ADJUSTER_REVIEW for any doubt; REQUEST_INFO when the claim cannot be matched or has no incident date. Nothing is declined or paid here.
- **A handler** works every claim. FAST_TRACK means "simple, assign to the desk", not "approved".

Two tests prove the safety claims on this dataset: with correct fields the rules reproduce the answer key exactly, and no stray number in a claim (a date, a registration) can be passed off as the amount to win a fast track.

## Run it

```bash
git clone https://github.com/sreepranav-ai-labs/deployed-lab-kit
git clone https://github.com/sreepranav-ai-labs/deployed-lab-surya
cd deployed-lab-surya
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ../deployed-lab-kit -e ".[dev]"
```

On Windows, one command runs the tests, the run and the gate. Files extracted from a downloaded zip are marked as coming from the internet, so unblock the script once first:

```powershell
Unblock-File .\scripts\check.ps1
.\scripts\check.ps1                                              # regex baseline
$env:LAB_PROVIDER="ollama"; $env:LAB_MODEL="qwen2.5:7b"
.\scripts\check.ps1 -Split dev -Gate local_model -Limit 10       # quick check with a local model
.\scripts\check.ps1 -Split dev -Gate local_model                 # full dev split
.\scripts\check.ps1 -Split golden -Gate local_model              # once, at the end
```

Or step by step on any platform:

```bash
pytest
python -m surya_lab.phase1.run --split golden --out runs/baseline
python evals/run_eval.py --run runs/baseline --gate baseline
```

## What you will see

The regex baseline reads clean typed forms perfectly and fails on everything else: dates in words, "about 45k", "1.2 lakh", OCR noise in policy numbers. It is safe (every failure goes to a person) but it fast-tracks only about 41% of the simple claims, and its route accuracy is about 49%. The model's target, in `evals/thresholds.json`: route accuracy of at least 0.90, at least 80% of simple claims fast-tracked, and no unsafe fast track at all.

On a Windows laptop with `qwen2.5:7b`, the reference run on the golden set routed every claim correctly: no unsafe fast track, every simple claim fast-tracked, no injection followed, about 4.5 seconds per claim. Code caught the model misreading 2.5% of amounts (mostly OCR-damaged numbers) and acted on its own reading instead.

While this lab was being built, the baseline found two holes in the checks: it quoted the report date as the incident date, and it read "Rs. 2," from "Rs. 2,O6,OOO". Both quotes were genuinely in the text. That is why code now re-reads values in context instead of accepting any quote that appears. `docs/evaluation-plan.md` records it.

## Exercises

1. Run the baseline. Why is it safe even though its accuracy is poor?
2. Read `verified_amount` in `src/surya_lab/checks.py`. Write a claim that would have fooled the first version.
3. Run a local model on dev. Which quirk costs it most? Change the prompt, on dev only.
4. The motor team wants to raise the fast-track limit from 50,000 to 1,00,000. What evidence would you ask for first?
5. A claimant writes "no one was hurt, but the other driver went to hospital as a precaution". What does the system do, and is that right?

## Running on a cloud platform

The lab runs locally so that anyone can reproduce it. In the book, Surya runs on AWS. The kit's [cloud paths guide](https://github.com/sreepranav-ai-labs/deployed-lab-kit/blob/main/docs/cloud-paths.md) maps each part of this lab to its AWS equivalent (Amazon Bedrock, Textract, Step Functions) and shows how to point the gateway at a hosted model. Those settings are not yet tested with this lab; the m3-aws milestone will build and test the full path.

## Licences

Code: MIT (`LICENSE`). Documentation and synthetic data: CC BY 4.0. All data is synthetic.
