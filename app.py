import gradio as gr
import json
import os
import threading
import time
import requests
from groq import Groq
from web3 import Web3
from dotenv import load_dotenv

load_dotenv()

w3 = Web3(Web3.HTTPProvider(os.getenv("RPC_URL")))
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
WALLET = os.getenv("WALLET_ADDRESS")

price_history = []
trade_log = []
agent_running = False

def get_eth_price():
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": "ethereum", "vs_currencies": "usd"},
            timeout=10
        )
        return response.json()["ethereum"]["usd"]
    except:
        return None

def get_wallet_balance():
    try:
        balance_wei = w3.eth.get_balance(WALLET)
        return float(w3.from_wei(balance_wei, "ether"))
    except:
        return 0.0

def ai_decision(price, history, balance):
    history_str = ", ".join([f"${p}" for p in history[-10:]])
    prompt = f"""You are ArbiAgent, an AI trading agent on Arbitrum Sepolia testnet.

Current ETH price: ${price}
Price history (last 10): {history_str}
Wallet balance: {balance:.4f} ETH

Note: This is a paper trading simulation. Make BUY/SELL/HOLD decisions based purely on price trends, ignore the wallet balance.
Analyze and decide. Respond ONLY in this JSON format:
{{
    "action": "BUY" or "SELL" or "HOLD",
    "confidence": "low" or "medium" or "high",
    "reasoning": "2 sentence reasoning",
    "price_trend": "bullish" or "bearish" or "neutral"
}}"""

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200
    )
    try:
        return json.loads(response.choices[0].message.content)
    except:
        return {"action": "HOLD", "confidence": "low", "reasoning": "Error parsing response", "price_trend": "neutral"}

def run_agent_loop():
    global agent_running, price_history, trade_log
    while agent_running:
        price = get_eth_price()
        balance = get_wallet_balance()
        if price:
            price_history.append(price)
            if len(price_history) >= 3:
                decision = ai_decision(price, price_history, balance)
                trade = {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "price": price,
                    "balance": balance,
                    "action": decision["action"],
                    "confidence": decision["confidence"],
                    "reasoning": decision["reasoning"],
                    "trend": decision["price_trend"]
                }
                trade_log.append(trade)
                with open("trade_log.json", "w") as f:
                    json.dump(trade_log, f, indent=2)
        time.sleep(30)

def start_agent():
    global agent_running
    agent_running = True
    thread = threading.Thread(target=run_agent_loop, daemon=True)
    thread.start()
    return "Agent started! Updating every 30 seconds..."

def stop_agent():
    global agent_running
    agent_running = False
    return "Agent stopped."

def get_dashboard():
    price = get_eth_price()
    balance = get_wallet_balance()
    connected = w3.is_connected()
    
    status = f"""
## ArbiAgent Dashboard

**Network:** Arbitrum Sepolia {"✅ Connected" if connected else "❌ Disconnected"}
**Wallet:** `{WALLET[:6]}...{WALLET[-4:]}`
**ETH Balance:** {balance:.4f} ETH
**Current ETH Price:** ${price if price else "N/A"}
**Agent Status:** {"🟢 Running" if agent_running else "🔴 Stopped"}
**Total Decisions Made:** {len(trade_log)}
"""
    return status

def get_trade_log():
    if not trade_log:
        return "No trades yet. Start the agent to begin."
    
    log = "## Recent Decisions\n\n"
    for trade in reversed(trade_log[-10:]):
        action_emoji = "🟢" if trade["action"] == "BUY" else "🔴" if trade["action"] == "SELL" else "🟡"
        log += f"{action_emoji} **{trade['timestamp']}** | ETH: ${trade['price']} | {trade['action']} ({trade['confidence']})\n"
        log += f"_{trade['reasoning']}_\n\n"
    return log

def refresh():
    return get_dashboard(), get_trade_log()

with gr.Blocks(title="ArbiAgent") as app:
    gr.Markdown("""
# ⚡ ArbiAgent
### AI-Powered Trading Agent on Arbitrum
*Autonomous on-chain decision making powered by LLaMA 3.3 + Arbitrum Sepolia*
""")

    with gr.Row():
        start_btn = gr.Button("▶ Start Agent", variant="primary")
        stop_btn = gr.Button("⏹ Stop Agent", variant="secondary")
        refresh_btn = gr.Button("🔄 Refresh", variant="secondary")

    status_msg = gr.Markdown("Agent is stopped. Click Start to begin.")

    with gr.Row():
        with gr.Column():
            dashboard = gr.Markdown(get_dashboard())
        with gr.Column():
            trade_display = gr.Markdown(get_trade_log())

    start_btn.click(start_agent, outputs=[status_msg])
    stop_btn.click(stop_agent, outputs=[status_msg])
    refresh_btn.click(refresh, outputs=[dashboard, trade_display])

app.launch(server_name="0.0.0.0", server_port=7860)