# AI Assistance Log

**Tool Used:** ChatGPT (OpenAI)

AI assistance was used as a supplementary resource during development to cross-check architectural decisions, safety invariants, edge cases, testing strategies, and benchmark methodology.

Suggestions were reviewed against the challenge requirements and validated through implementation and local testing.

## Example of Suggestion Review

During Git cleanup, an initial command did not clearly verify whether the ignore rules were working. After reviewing the result, the verification approach was corrected using `git check-ignore -v --no-index`. This confirmed that the virtual environment and Python cache files were properly covered by the ignore rules.

The final implementation decisions, validation, and submission were reviewed by the developer.