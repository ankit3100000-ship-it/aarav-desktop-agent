# Looking things up: design (approved by the owner on 2026-12-26)

**Why:** the owner wants proper knowledge, not a chat bot. Alone, the small model invented 4 of 6 answers.

**Approaches:** (1) free known sources: Wikipedia, Google News, Open-Meteo. Chosen: quick, free, the
source can be shown. (2) Full web search: more coverage, but good ones cost money and any page may be
wrong. (3) A larger offline model: too slow for 4 GB, and it does not know today's news.

**How:** `tools/questions.py` decides with fixed rules whether a question may go online.
`tools/lookup.py` fetches. News and weather are worded by code. For facts the model writes the search
words and then an answer from the passages; numbers that are not in the passages are refused.

**Never sent:** voice, memories, files, chat history, talk about oneself or feelings, anything with an
e-mail address or a long number, and everything in private chat. The menu switches it off.

**Not a goal:** legal, medical or money advice; web pages; the owner's PDFs (perhaps next).
