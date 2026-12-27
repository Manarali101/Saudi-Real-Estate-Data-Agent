"""اسأل سوق العقار: web app for Hugging Face Spaces (ZeroGPU). The page is plain HTML, Gradio only carries the /ask call."""
import json, os, re, sys, threading
from collections import OrderedDict
from pathlib import Path
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from gradio import Server

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from boot import boot, view
from engine import Agent, norm

MODEL = "google/gemma-4-12B-it"
if os.environ.get("STUB_LLM"):                     # local checks without a model
    generate = lambda messages: json.dumps({"plan": "", "action": "sql", "sql": os.environ["STUB_LLM"], "message": ""})
else:
    import spaces, torch
    from transformers import AutoModelForMultimodalLM, AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForMultimodalLM.from_pretrained(MODEL, dtype=torch.bfloat16).to("cuda").eval()

    @spaces.GPU(duration=20)
    def generate(messages):
        x = tokenizer.apply_chat_template(messages, tokenize=True, return_dict=True, return_tensors="pt",
                                          add_generation_prompt=True, enable_thinking=False).to("cuda")
        with torch.inference_mode():
            y = model.generate(**x, max_new_tokens=700, do_sample=False)
        return tokenizer.decode(y[0][x["input_ids"].shape[-1]:], skip_special_tokens=True)

agent = Agent(ROOT / "data/realestate.duckdb", generate)
BOOT = boot()
LOCK, CACHE = threading.Lock(), OrderedDict()
KEEP = ("question", "places", "action", "sql", "message", "options", "note", "columns", "rows")

def pack(out):
    o = {k: out.get(k) for k in KEEP} | {"steps": [{"attempt": s["attempt"]} for s in out["steps"]]}
    return o | {"view": view(agent.con, o)}

class Replay:
    """The model's own answers from the published test, so asking a tested question again costs no GPU time."""
    def __init__(self):
        rows = json.load(open(ROOT / "results/run_gemma4_12b.json", encoding="utf-8"))
        self.runs = {norm(r["question"]): r for r in rows if r["ok"] and r["action"] != "clarify"}
    def get(self, q):
        r = self.runs.get(norm(q))
        if not r: return None
        if r["action"] == "answer":
            from engine import run
            r = r | dict(zip(("columns", "rows"), run(agent.con, r["sql"])))
        return pack(r)
replay = Replay()

app = Server(title="اسأل سوق العقار السعودي")
app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

@app.get("/")
def home(): return FileResponse(ROOT / "app/static/index.html", headers={"Cache-Control": "no-cache"})

@app.get("/boot")
def start(): return JSONResponse(BOOT)

@app.api(name="ask", concurrency_limit=2)
def ask(question: str) -> str:
    q = re.sub(r"\s+", " ", str(question)).strip()[:300]
    if len(norm(q)) < 3: return json.dumps({"question": q, "action": "failed", "message": "اكتب سؤالك أولًا.", "places": "", "steps": [], "view": {}}, ensure_ascii=False)
    k = norm(q)
    with LOCK:
        if k in CACHE: CACHE.move_to_end(k); return CACHE[k]
    out = replay.get(q) or pack(agent.ask(q))
    out["question"] = q
    text = json.dumps(out, ensure_ascii=False)
    if out["action"] != "failed":
        with LOCK:
            CACHE[k] = text
            while len(CACHE) > 500: CACHE.popitem(last=False)
    return text

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)), show_error=False)
