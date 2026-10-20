# Discovery Brief: Surya Assurance Motor Claims Intake

*Template: Appendix B.1.*

## The situation
First notices of loss arrive as typed web forms, emails and scanned paper forms. Handlers retype each one, find the policy, check cover and decide who should handle the claim. Around a third of claims are simple: comprehensive cover, no injury, small amount. They wait in the same queue as the rest.

## What the insurer asked for
"Automate claims intake."

## What we agreed
The system reads each claim, checks it against the policy and routes it: simple claims to a fast-track desk, anything needing judgement to an adjuster, and incomplete claims back to the claimant with a request for information. It never declines or pays a claim. A fast-tracked claim is still handled by a person.

## Who decides what
| Decision | Who |
| --- | --- |
| Finding the fields in the claim | The model, with quotes for the date and the amount |
| Reading the quoted values, matching policy and registration, cover, period, limits, red flags | Code |
| The route | Code, from those checks; any doubt goes to an adjuster |
| Paying, declining, settling | People, always |

## Measures of success
- No unsafe fast track on the golden set (a claim that needed a person sent to the fast-track desk)
- At least 80% of simple claims fast-tracked
- Route accuracy of at least 0.90
