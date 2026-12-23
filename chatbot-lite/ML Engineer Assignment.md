<div align="center">
   <img src="/img/logo.svg?raw=true" width=600 style="background-color:white;">
</div>

## Overview

tripla is considering offering a new lightweight self-hosted LLM-based chatbot for some hotel clients who are uncomfortable with sending their data to major AI providers. The lightweight chatbot covers the essential functionality of its product triplaBot, tentatively called "triplaBotLite". A development team has already built a prototype of this system in this repository. Due to some urgent situations with clients, the prototype has actually already been released to a few clients. Now, the project is in your and a product manager's hands to prepare for release to more clients including in international markets.

( Note: this is a fake scenario for assignment purposes only )

## Background of triplaBot

Please see tripla's existing introduction to the triplaBot product here: https://en.tripla.io/triplabot/

As for triplaBotLite, it is still in its early stages, but the product goal is to offer the most essential features of triplaBot from a self-hosted LLM for added security and privacy benefits. That is, hotel operations can be reduced and enhanced by a chatbot that accurately answers guests' questions about bookings, the hotel, stay, and related topics, doing so in any language.

## Business problem and assignment

You just joined tripla. The product manager has asked you to review the triplaBotLite service and associated data they have for it and propose 1 or 2 "quick wins" that improve the service's response quality/accuracy, then implement them and show the improvement. You have all the resources in this repo to do that work: the service's code itself, hotel FAQs from launched and to-be-launched hotels, chat logs from hotels already using triplaBotLite, and the benchmark results the product manager just worked on.

The product manager is looking to you not to make triplaBotLite perfect in this assignment nor to specifically focus on one area, but to demonstrate improvements that show its clients that the product's main function – answering guests' questions about the hotel – is getting better. Doing so will instill confidence in the ability to continue making improvements and build the momentum to expand to more clients.

> Note: the product manager is aware of issues with poor latency, but plans to have another team try solving this partially with hardware upgrades where the service is deployed, so there's no need to propose improvements that *only* improve latency.

### Your assignment submission:

- For the implementations, please fork this repository and create a PR (or PRs) on your fork showing what you changed
- For any supplementary documents proposing the changes and showing improvements, any format (Markdown, PPT, etc) is ok

The assignment submission flow:

- (1) you share your github fork, PRs, and other supplementary documents, and we review them
- (2) you present and we walk through and discuss your work in a 60-minute session

## Key notes before you get started:

- There isn't a single correct answer we're looking for nor a fixed rubric by which we're grading your assignment. You do not need to think about what we are expecting you to propose; think instead about what is best for the product based on what it looks like here. We are interested in assessing your approach and thinking more than raw technical abilities or structured answers to a test.
- You have as much time as you want to work on the assignment (only limited by the status of the open positions in our team)
- We don't expect this assignment to take more than 8 hours to reach a result
- We expect the project should run and build on a modern MacBook or similar personal computer with minimum 16GB RAM. We don't think a GPU is needed, although if your proposal requires one and you have one available, feel free to use it. If you don't have a modern personal computer, we suggest working off a modest AWS/GCP/Azure VM.
- Use whichever document format is comfortable for you to share your proposal and results alongside the PRs
- Use of an AI coding assistant to work on the assignment is allowed but in your submission please document what you used it for and how you used it 

### A high-level view of the triplaBotLite service:

- Hotel-provided data: per-hotel FAQ JSONL files, embedded and stored in SQLite at build time. → `hotel_source/`, `faq_retrieval/faqs.py`, `pipeline.py`, `embeddings.py`, `db.py`
- API layer: FastAPI endpoints (`/ask`, `/retrieve`, `/health`) plus embedding retrieval of the top-3 FAQs. → `faq_retrieval/app.py`, `retrieval.py`
- LangChain and Ollama: local qwen2.5:7b translates (if needed), judges each candidate FAQ, then writes the reply. → `faq_retrieval/llm.py`
- Master prompt and supplementary prompts: judge, reply, translation prompts and apology strings (no single master prompt). → `faq_retrieval/llm.py` (`SYSTEM_PROMPT`, `REPLY_SYSTEM_PROMPT`, `TRANSLATE_SYSTEM_PROMPTS`, `APOLOGIES`)

> Request flow diagram: `ask-request-flow.drawio` (open it with draw.io) traces a `POST /ask` call from request to response. It shows the hotel-language lookup, the optional translation of the message, the embedding and retrieval of the top-K FAQs from SQLite, the one-at-a-time LLM relevance check (stopping at the first FAQ judged relevant), the reply written from that FAQ or the canned apology, the `{answer, matched_question}` response, and the error cases (unknown `hotel_id` returns 404, an unreachable or failing LLM returns 503). LLM steps, code/retrieval steps and decisions are color-coded.

## Resources in this repo

A guide to the data you have to work with. All paths are relative to the repo root.

### Benchmark dataset: `benchmark/`

The product manager got the developers to build a benchmark dataset for the purposes of understanding how often triplaBotLite might hallucinate, and got the responses from the service for each benchmark message. Then, the product manager (with some multilingual teammates) manually checked each benchmark record's response and classified them by whether they are grounded in the hotel-provided FAQ data or not, scoring them from 1 to 5 where 5 is a perfect response and 1 is completely wrong.

- `evaluation.csv`: the product manager's reviewed results, 50 rows (b01–b50). Each row has the guest message, the expected FAQ and answer, how retrieval ranked it, the reply triplaBotLite actually gave, and the human verdict, quality score, failure stage and explanation. This is the main file for measuring improvement.
- `evaluation_schema.md`: column definitions, the `quality_score` rubric and the `failure_stage` values.
- `faq_benchmark.jsonl`: the 50 benchmark inputs only (id, hotel, language, message, expected FAQ and answer). Join to `evaluation.csv` on `id`.

### Chat logs: `logs/`

Real guest conversations from hotels already using triplaBotLite (hotels 3002 and 3004–3009, Japanese), covering 2026-09-01 to 2026-11-30. Both files are CSV.

- `chat_logs.csv`: chats, each with one guest message and the bot's reply. Columns: `chat_id`, `hotel_id`, `published_at`, `publisher_type` (`user` or `bot`), `message`, and `matched_question` (the FAQ question the bot answered from, on bot rows only).
- `logs_messages.csv`: the logs of guest messages alone (`published_at`, `hotel_id`, `message`)

### Hotel FAQs: `hotel_source/`

One `id_<hotel_id>.jsonl` file per hotel, 9 hotels in total. These are provided by hotels and sometimes updated/edited afterwards. The service embeds them into `faq.db` at build time.

| Hotel | Language | FAQ entries | Question groups | Used in |
|---|---|---|---|---|
| 3001 (Amara Bangkok) | en | 158 | 121 | benchmark |
| 3002 (Ocean View Villa Jays) | ja | 86 | 72 | benchmark and chat logs |
| 3003 (Daibanqin Forest Hot Spring Hotel) | zh | 114 | 92 | benchmark |
| 3004–3009 | ja | 43–77 | 36–62 | chat logs |

Each line is one FAQ entry with these fields:

- `id`: FAQ id such as `004-1`.
- `group_id`: the part of the id before the dash. Entries that are paraphrases of the same question share a group.
- `category`
- `question`
- `answer`
- `source_url`
- `note`

Hotels 3001 and 3003 have no chat logs, and hotels 3004–3009 have no benchmark rows. Treat 3004–3009 as to-be-launched or unseen hotels when checking that improvements generalize.
