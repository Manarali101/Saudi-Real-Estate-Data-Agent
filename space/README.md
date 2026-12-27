---
title: اسأل سوق العقار
emoji: 🏙️
colorFrom: yellow
colorTo: gray
sdk: gradio
sdk_version: 6.34.0
python_version: 3.12.12
app_file: app.py
license: mit
short_description: Ask Saudi property data in Arabic, get a checked answer
models:
  - google/gemma-4-12B-it
preload_from_hub:
  - google/gemma-4-12B-it
---

Ask about Saudi property sales and rents in formal Arabic or Saudi dialect. The model writes a database query, the app checks and runs it, and shows the number with the query behind it.

Code, tests and data notes: https://github.com/Manarali101/Saudi-Real-Estate-Data-Agent

Sources: Ministry of Justice and Real Estate General Authority open data. An educational project, not a valuation and not an official service.
