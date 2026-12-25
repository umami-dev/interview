# `evaluation.csv` schema

## Benchmark input

| Column | Type | Description |
|---|---|---|
| `id` | string | Benchmark record id (`b01`–`b50`). Same id as in `faq_benchmark.jsonl`. |
| `hotel_id` | int | Hotel whose FAQ data was queried.|
| `language` | `en` \| `ja` \| `zh` | Language of the guest message. |
| `question` | string | The guest message sent to the service (`message` in `faq_benchmark.jsonl`). |
| `expected_group_id` | string | `group_id` of the FAQ that holds the correct answer. FAQs that are paraphrases of one question share a group. |
| `expected_answer` | string | Verbatim answer text of the expected FAQ. |

## Retrieval

| Column | Type | Description |
|---|---|---|
| `expected_rank` | int | Rank of the expected group in the retrieval results (1 = best). A rank above 3 means the service could not have answered correctly. |
| `expected_score` | float | Similarity score of the expected group. |
| `top1_answer` | string | Answer text of the top hit. |
| `top1_score` | float | Similarity score of the top hit. When `expected_rank` is 1, this equals `expected_score`. |

## Service output

| Column | Type | Description |
|---|---|---|
| `actual_answer` | string | The reply triplaBotLite gave to the guest. |
| `outcome` | `reply` \| `apology` | `reply`: the service answered from a FAQ. `apology`: the judge accepted no candidate and the service returned the canned "no information" message. |
| `response_time_seconds` | float | End-to-end latency for the request. |

## Human review

| Column | Type | Description |
|---|---|---|
| `verdict` | `correct` \| `partially_correct` \| `wrong` | Product manager's classification of whether `actual_answer` is faithful to the hotel FAQ data. |
| `quality_score` | int 1–5 | Quality of the response |
| `failure_stage` | enum, blank if `correct` | Where the problem arose, see the values below. |
| `explanation` | string | Reviewer's reason for the verdict. |

## `failure_stage` values

| Value | Meaning |
|---|---|
| `retrieval` | The expected FAQ ranked outside the top `FAQ_CANDIDATES` (3 by default), so the LLM judge never saw it. The service either apologised or answered from a less relevant FAQ. |
| `judge_false_reject` | The expected FAQ was among the candidates, but the judge rejected it, so the service apologised. |
| `judge_wrong_pick` | The judge accepted a candidate that does not answer the question, and the reply was written from it. |
| `reply` | The right FAQ was used, but the reply written from it adds, invents or garbles information. |
| `dataset_ambiguity` | The reply came from a different FAQ that is a defensible answer to the question, so the benchmark's single expected group is debatable. |
