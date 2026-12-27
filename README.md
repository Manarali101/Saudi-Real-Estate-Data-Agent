# Ask the Saudi Property Market

An AI agent that answers questions in Saudi dialect from 1.4 million property sales and 14.8 million rent contracts, and shows the query behind every number.

**[Try the live app](https://huggingface.co/spaces/manarkill/saudi-real-estate-agent)**

[![The app: every building is a district, one floor is 1,000 SAR per square metre](images/hero.png)](https://huggingface.co/spaces/manarkill/saudi-real-estate-agent)

Ask "وش اغلى 5 احياء سكنيه بالمتر في جده 2025؟" and the agent writes SQL, runs it, draws the answer and lights up the districts in a model of the city.

![An answer with its chart, its districts and its query](images/answer.png)

## Results

Three open models, the same 86 test questions, answers compared by value with reference answers computed beforehand:

| Model | Formal Arabic | Saudi dialect | Declined when it should | Total |
|---|---|---|---|---|
| **Gemma 4 12B** | 35/36 | 32/33 | 12/12 | **84/86 (98%)** |
| Qwen 3.5 9B | 26/36 | 25/33 | 11/12 | 67/86 (78%) |
| Qwen 2.5 Coder 7B | 24/36 | 18/33 | 9/12 | 56/86 (65%) |

The total includes five questions with a district name but no city, where the right move is to ask which city.

- With 86 questions, the 95% interval for Gemma is 92% to 99%.
- Finding places before the model writes SQL matters: without that step Qwen 3.5 falls from 67 to 55.
- Gemma's two misses: it ranked the cheapest districts to rent by price per square metre instead of yearly rent, and it added a fourth category with one deal to a comparison of three.

**Limits of this test.** The questions and the system come from the same project, so real visitors will find harder ones. The models ran 4-bit in Ollama; the live app runs Gemma at half precision.

### Questions from outside the project

To check that limit, ChatGPT wrote 30 questions knowing only what the data contains ([list](eval/outside_questions.txt)). The live app's answers to the first 13 were reviewed by hand:

| First attempt | Count | What happened |
|---|---|---|
| Right | 8 | |
| Correct query, misleading answer | 2 | A district with a handful of deals topped the price ranking at 117,767 SAR per square metre |
| Wrong | 2 | Ranked apartment rents per square metre instead of per year; could not compare shop rents |
| Declined, reasonably | 1 | "North Riyadh" is not an area in the data |

What changed as a result:

- A price or rent ranking of places now needs at least 30 deals or contracts, and the page says so.
- Home rents are per year unless the question mentions the metre.
- If the question names no year, the answer states the period it covers.
- After an empty result on shop or office rents, the model is told where those figures are.

These fixes were written after seeing the questions, so the 13 no longer count as unseen. The shop-rent fix and the other 17 questions are still to be checked on the live app. The table of 86 above is the original run, before these changes.

## How it works

1. **Find the places.** "بجده" becomes `city = 'جدة'`. A district that exists in several cities triggers a question back.
2. **Write SQL.** The model gets the table descriptions, the rules (median for prices, rents weighted by contracts) and four examples.
3. **Check it.** Only one `SELECT`, only three tables, only functions from a known list, on a read-only database with a time and memory limit.
4. **Run and repair.** An error or an empty result goes back to the model, at most twice.
5. **Show it.** Labels, units and chart type are read from the SQL. The model never writes a number.

## What the data needed

- One quarter of 2025 was a copy of the same quarter of 2024. The right file was in the source's history: 42,518 deals recovered.
- A deal of 13.0 billion SAR was written on each of its nine parcels, and one of 31.8 billion on two. Counted once, 2020 falls from 345 to 209 billion SAR.
- Commercial rents are per square metre while homes are per year, in the same column.
- The same place appears in several spellings, such as الصفا in sales and الصفاء in rents.

The 2025 total is 201,556 deals worth 219.0 billion SAR, within 2% of the [figures published from the Ministry's dashboard](https://www.alwatan.com.sa/article/1176707) (200,275 deals, 215.27 billion).

## Read the numbers with care

- Sales do not say whether a property is land, a villa or an apartment.
- A price change between years also reflects which properties were sold, not only what the same property is worth.
- District rents start in 2025. Shop and office rents stop at the end of 2024.
- In the city model, districts are ordered by number of deals, not by location.
- This is not a valuation or advice.

## Run it

```bash
pip install -r requirements.txt
python src/test_agent.py                          # guard, repair loop and scoring, no model needed
python src/test_places.py                         # place finder on 524 districts and 60 cities
python src/test_replay.py                         # rescore Gemma's recorded queries with today's code
ollama pull gemma4:12b && python eval/run_eval.py gemma4:12b
```

To rebuild the database, clone the [source data](https://github.com/civillizard/Saudi-Real-Estate-Data) with its history and run `python src/build.py <path>`, then `python src/check.py <path>`, which recomputes the main figures from the raw files with separate code.

| Folder | Content |
|---|---|
| `src/` | cleaning, agent, safety check, answer labels, tests |
| `eval/` | 113 questions with reference SQL (27 for development, 86 for testing), scoring |
| `results/` | every answer of every model |
| `sql/` | example analysis queries |
| `app/` | the website |

Built by Manar Alsubhi with AI assistance for code and review. Data: Ministry of Justice and Real Estate General Authority, KSA Open Data License. Code: MIT.
