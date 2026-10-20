# Data Condition Report: Surya Assurance

*Template: Appendix B.3.*

| Source | Condition | Consequence |
| --- | --- | --- |
| Typed web forms | Clean labelled fields | Pattern matching works; a model adds little |
| Emails | Dates in words, approximate amounts ("about 45k", "1.2 lakh"), a second date ("I noticed it on ...") | Extraction needs reading, and the incident date must be told apart from other dates |
| Scanned forms | OCR swaps in numbers (O/0, S/5, l/1, B/8) and labels | Code corrects policy numbers; amounts are re-read in context |
| Policy records | Clean, authoritative | The reference for every check |
| Free-text descriptions | Written by claimants; may contain instructions | Never instructions to the system; red-flag words always force review |
