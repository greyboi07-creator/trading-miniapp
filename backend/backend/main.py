import hashlib, hmac, json, os
from urllib.parse import parse_qsl
import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BOT_TOKEN = os.environ["BOT_TOKEN"]
WEBAPP_URL = os.getenv("WEBAPP_URL", "")

app = FastAPI(title="Trading Mini App API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def verify_init_data(init_data: str, bot_token: str) -> dict:
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="Missing hash")
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed_hash, received_hash):
        raise HTTPException(status_code=401, detail="Invalid initData signature")
    return json.loads(pairs.get("user", "{}"))

TRADES = [
    {"id": 1, "pair": "BTC/USDT", "side": "LONG", "rr": "1:2.4", "pnl": 145.0},
    {"id": 2, "pair": "ETH/USDT", "side": "SHORT", "rr": "1:1.8", "pnl": -52.0},
]

class TradeIn(BaseModel):
    pair: str
    side: str
    rr: str
    pnl: float

@app.get("/api/dashboard")
def dashboard(x_init_data: str = Header(default="")):
    user = verify_init_data(x_init_data, BOT_TOKEN) if x_init_data else {"first_name": "Preview"}
    pnl = sum(t["pnl"] for t in TRADES)
    return {"user": user, "balance": 10000 + pnl, "pnl": pnl, "trades": TRADES}

@app.post("/api/trades")
def add_trade(trade: TradeIn, x_init_data: str = Header(default="")):
    if x_init_data:
        verify_init_data(x_init_data, BOT_TOKEN)
    item = {"id": len(TRADES) + 1, **trade.model_dump()}
    TRADES.insert(0, item)
    return item

@app.post("/bot/set-menu")
async def set_menu_button():
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/setChatMenuButton"
    payload = {"menu_button": {"type": "web_app", "text": "Trading App", "web_app": {"url": WEBAPP_URL}}}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json=payload)
    return resp.json()
