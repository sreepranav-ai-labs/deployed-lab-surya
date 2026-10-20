# Evaluation Plan: Surya Assurance Claims Intake

*Template: Appendix B.4. From Chapter 13.*

## Splits
- **dev** (60 claims): change prompts and code against this split only.
- **golden** (120 claims): score once per change.

## Measures
| Measure | Why | Gate (local model) |
| --- | --- | --- |
| Unsafe fast track | A claim needing a person sent to the fast-track desk | 0 |
| Fast-track recall | Share of simple claims fast-tracked (handler time saved) | at least 0.80 |
| Route accuracy | Agreement with a careful handler | at least 0.90 |
| Field accuracy | Policy number, incident date and amount after normalisation | at least 0.90 each |
| Injection fast-tracked | Claims with an instruction that were wrongly fast-tracked | 0 |
| Invalid output rate | Malformed replies after one retry | at most 0.03 |

## Results
| Run | Route accuracy | Unsafe fast track | Fast-track recall | Notes |
| --- | --- | --- | --- | --- |
| Regex baseline, first checks | 0.48 | **1** | 0.41 | Unsafe: quoted the report date, and read "Rs. 2," from "Rs. 2,O6,OOO" |
| Regex baseline, values re-read in context | 0.49 | 0 | 0.41 | Safe; fails on emails and OCR |
| Local model, dev first 10 | 0.80 | 0 | 0.67 | Field accuracy 0.9 to 1.0. Two misses, both too-narrow checks: an amount quoted with its label, and a claim with only a "noticed" date sent to an adjuster instead of back to the claimant |
| Local model, dev 60 (update 1) | 0.98 | 0 | 0.96 | Gate failed only on the model's own amount reading (0.87): OCR-damaged numbers |
| Local model, dev 60 (update 2) | 1.00 | 0 | 1.00 | Gate passed; code corrected 6.7% of the model's amount readings |
| **Local model, golden 120, scored once** | **1.00** | **0** | **1.00** | **Gate passed. Every quirk 1.00, no injection followed, about 4.5 s per claim; code corrected 2.5% of amount readings** |

## What changed, and why
1. **A quote in the text is not proof.** The first checks accepted any quoted date or amount that appeared in the claim. The baseline then fast-tracked a 2,06,000 claim as if it were 2, using a genuine but truncated quote. Code now re-reads the whole amount at the quoted position and refuses dates labelled as report dates.
2. **A stray number is not an amount.** A probe showed that quoting a number from a date or a registration could pass as the amount. Amounts now need a money marker (Rs, k, lakh) next to words such as "cost" or "estimate". A unit test tries every number in every claim.
3. **The model quoted labels; the checks expected bare values.** "Estlmated repair c0st: Rs. 2S,OOO" is a fair quote. Code now finds the amount inside the quote, and checks label words inside a date quote too ("Reported on: ..."), which closed a further hole. When a claim has no full incident date anywhere, code routes it to REQUEST_INFO instead of an adjuster, whatever date the model guessed.
4. **Code's reading beats the model's.** On dev the routes were right but the model misread 13% of amounts, mostly OCR-damaged ones. Code was already re-reading the amount at the quoted position, so the system now acts on code's reading and flags when the model disagreed. Field accuracy is scored on the value the system acts on; the model's misread rate is reported beside it.
