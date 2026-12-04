#!/usr/bin/env python3
"""MIDxCYBERZONE BR Rank Web Dashboard."""
import asyncio
import os
import sys
from pathlib import Path
from aiohttp import web

ROOT = Path(__file__).resolve().parent
ACCS_FILE = ROOT / "accs.txt"
current_process = None
log_subscribers = set()
recent_logs = []
MAX_RECENT_LOGS = 200


def broadcast_log(line: str):
    recent_logs.append(line)
    if len(recent_logs) > MAX_RECENT_LOGS:
        recent_logs.pop(0)
    for queue in list(log_subscribers):
        try:
            queue.put_nowait(line)
        except Exception:
            pass


async def read_stream(stream, prefix=""):
    while True:
        line = await stream.readline()
        if not line:
            break
        broadcast_log(f"{prefix}{line.decode('utf-8', errors='replace').rstrip()}")


def load_saved_accounts():
    if not ACCS_FILE.exists():
        return []
    results = []
    with open(ACCS_FILE, "r", encoding="utf-8", errors="ignore") as f:
        for idx, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("|")
            results.append({"index": idx, "raw": line, "uid": parts[0],
                            "region": parts[2] if len(parts) > 2 and parts[2] else "IND"})
    return results


HTML_PAGE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MIDxCYBERZONE - BR Rank Web Panel</title>
<script src="https://cdn.tailwindcss.com"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Inter:wght@400;600;700&display=swap');
body{font-family:Inter,sans-serif;background:#0b0f19;color:#f3f4f6}.mono{font-family:'JetBrains Mono',monospace}
.neon-border{border:1px solid rgba(59,130,246,.4);box-shadow:0 0 15px rgba(59,130,246,.15)}
.terminal-scroll::-webkit-scrollbar{width:6px}.terminal-scroll::-webkit-scrollbar-thumb{background:#374151;border-radius:4px}
</style></head>
<body class="min-h-screen p-4 sm:p-6 lg:p-8"><div class="max-w-6xl mx-auto space-y-6">
<header class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-gray-900/90 p-5 rounded-2xl neon-border">
<div class="flex items-center space-x-3"><div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-blue-600 flex items-center justify-center font-bold text-xl">⚡</div><div><h1 class="text-2xl font-bold text-cyan-400">MIDxCYBERZONE</h1><p class="text-xs text-gray-400">BR Rank Squad Control Web Dashboard</p></div></div>
<div class="mt-4 sm:mt-0 flex items-center space-x-3"><div id="statusBadge" class="flex items-center space-x-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-semibold"><span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span><span id="statusText">System Ready</span></div><button onclick="stopProcess()" id="stopBtn" class="hidden px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold">⏹ Stop Task</button></div></header>
<div class="grid grid-cols-1 lg:grid-cols-3 gap-6"><div class="space-y-6">
<div class="bg-gray-900/80 p-5 rounded-2xl border border-gray-800 space-y-4"><div class="flex items-center justify-between"><h2 class="font-bold">🎯 Start BR Matches</h2><span class="text-xs text-blue-400">BR RANK</span></div><p class="text-xs text-gray-400">Runs parallel squad matches using accounts from accs.txt.</p><label class="block text-xs">Matches per Squad<input type="number" id="matchRounds" value="5" min="1" max="1000" class="mt-1 w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-sm"></label><button onclick="startMatches()" class="w-full bg-gradient-to-r from-blue-600 to-indigo-600 text-white font-semibold py-2.5 rounded-xl">🚀 Launch BR Matches</button></div>
<div class="bg-gray-900/80 p-5 rounded-2xl border border-gray-800 space-y-4"><div class="flex items-center justify-between"><h2 class="font-bold">👤 Guest Generator</h2><span class="text-xs text-cyan-400">Fast Gen</span></div><div class="grid grid-cols-2 gap-3"><label class="text-xs">Count<input type="number" id="genCount" value="4" min="1" max="20" class="mt-1 w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-sm"></label><label class="text-xs">Name<input type="text" id="genName" value="Guest" class="mt-1 w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-sm"></label></div><button onclick="generateAccounts()" class="w-full bg-gradient-to-r from-cyan-600 to-teal-600 text-white font-semibold py-2.5 rounded-xl">⚡ Generate Guest Accounts</button></div>
<div class="bg-gray-900/80 p-5 rounded-2xl border border-gray-800 space-y-4"><div class="flex items-center justify-between"><h2 class="font-bold">🏰 Guild Join</h2><span class="text-xs text-violet-400">GUILD</span></div><p class="text-xs text-gray-400">Enter the Guild ID and the Guild Join menu choice configured in app.py.</p><label class="block text-xs">Guild ID<input type="text" id="guildId" required maxlength="64" placeholder="Enter Guild ID" class="mt-1 w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-sm"></label><label class="block text-xs">app.py menu choice for Guild Join<input type="number" id="guildMenuChoice" required min="1" max="99" placeholder="Menu option" class="mt-1 w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-sm"></label><button onclick="joinGuild()" class="w-full bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white font-semibold py-2.5 rounded-xl shadow-lg transition">🏰 Guild Join</button></div>
<div class="bg-gray-900/80 p-5 rounded-2xl border border-gray-800 space-y-3"><h2 class="font-bold">➕ Add Account</h2><input type="text" id="newAccountLine" placeholder="UID|PASSWORD||IND||||||4" class="w-full bg-gray-950 border border-gray-700 rounded-xl px-3 py-2 text-xs"><button onclick="addAccount()" class="w-full bg-gray-800 text-gray-200 py-2 rounded-xl text-xs">Save to accs.txt</button></div>
</div><div class="space-y-6 lg:col-span-2"><div class="bg-gray-950 rounded-2xl border border-gray-800 shadow-2xl overflow-hidden flex flex-col h-[420px]"><div class="bg-gray-900 px-4 py-2.5 border-b border-gray-800 flex items-center justify-between"><span class="text-xs text-gray-400 mono">live-console.log</span><button onclick="clearConsole()" class="text-xs text-gray-400">Clear Logs</button></div><div id="consoleOutput" class="flex-1 p-4 overflow-y-auto terminal-scroll mono text-xs leading-relaxed space-y-1 text-emerald-400"><div class="text-gray-500">--- Live Terminal Output Ready ---</div></div></div>
<div class="bg-gray-900/80 p-5 rounded-2xl border border-gray-800 space-y-3"><div class="flex justify-between items-center"><h2 class="font-bold">📋 Saved Accounts (<span id="accCount">0</span>)</h2><button onclick="fetchAccounts()" class="text-xs text-cyan-400">Refresh</button></div><div id="accountsTable" class="max-h-48 overflow-y-auto terminal-scroll divide-y divide-gray-800 text-xs"><p class="text-gray-500 py-3 text-center">Loading accounts...</p></div></div></div></div></div>
<script>
const consoleBox=document.getElementById('consoleOutput'),statusText=document.getElementById('statusText'),statusBadge=document.getElementById('statusBadge'),stopBtn=document.getElementById('stopBtn');
function appendLog(line){const el=document.createElement('div');el.textContent=line;consoleBox.appendChild(el);consoleBox.scrollTop=consoleBox.scrollHeight}
function clearConsole(){consoleBox.innerHTML='<div class="text-gray-500">--- Console cleared ---</div>'}
function connectSSE(){const source=new EventSource('/api/logs/stream');source.onmessage=e=>{if(e.data)appendLog(e.data)};source.onerror=()=>{source.close();setTimeout(connectSSE,3000)}}
async function checkStatus(){try{const d=await(await fetch('/api/status')).json();if(d.running){statusText.textContent='Process Running: '+d.task;statusBadge.className='flex items-center space-x-2 px-3 py-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-400 text-xs font-semibold';stopBtn.classList.remove('hidden')}else{statusText.textContent='System Ready (Idle)';statusBadge.className='flex items-center space-x-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-semibold';stopBtn.classList.add('hidden')}}catch(e){}}
async function fetchAccounts(){try{const list=await(await fetch('/api/accounts')).json();document.getElementById('accCount').textContent=list.length;const c=document.getElementById('accountsTable');if(!list.length){c.innerHTML='<p class="text-gray-500 py-3 text-center">No accounts found in accs.txt.</p>';return}c.innerHTML=list.map(a=>`<div class="py-2 flex items-center justify-between"><div class="flex items-center space-x-2"><span class="text-gray-500 mono">#${a.index}</span><span class="text-gray-200 mono">UID: ${a.uid}</span><span class="px-1.5 py-0.5 rounded bg-gray-800 text-gray-400">${a.region}</span></div><button onclick="deleteAccount(${a.index})" class="text-red-400 text-xs">Remove</button></div>`).join('')}catch(e){}}
async function postAction(url,body,label){appendLog('[PANEL] '+label);try{const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}),d=await r.json();if(!r.ok)appendLog('[PANEL] '+(d.error||'Failed to start task'));checkStatus()}catch(e){appendLog('[PANEL] Request failed: '+e.message)}}
function startMatches(){const rounds=parseInt(document.getElementById('matchRounds').value||'5',10);return postAction('/api/run/matches',{rounds},`Requesting ${rounds} BR match(es)...`)}
function generateAccounts(){const count=parseInt(document.getElementById('genCount').value||'4',10),name=document.getElementById('genName').value||'Guest';return postAction('/api/run/generate',{count,name},`Requesting ${count} guest account(s)...`)}
function joinGuild(){const guildId=document.getElementById('guildId').value.trim(),menuChoice=parseInt(document.getElementById('guildMenuChoice').value,10);if(!guildId){alert('Enter a Guild ID');return}if(!Number.isInteger(menuChoice)||menuChoice<1||menuChoice>99){alert('Enter the Guild Join menu choice used by app.py');return}return postAction('/api/run/guild-join',{guild_id:guildId,menu_choice:menuChoice},`Starting Guild Join for ID ${guildId} (app.py menu choice ${menuChoice})...`)}
async function stopProcess(){await fetch('/api/run/stop',{method:'POST'});appendLog('[PANEL] Stop signal sent.');setTimeout(checkStatus,1000)}
async function addAccount(){const input=document.getElementById('newAccountLine'),val=input.value.trim();if(!val)return;await fetch('/api/accounts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({line:val})});input.value='';fetchAccounts()}
async function deleteAccount(idx){if(!confirm('Remove account #'+idx+'?'))return;await fetch('/api/accounts?index='+idx,{method:'DELETE'});fetchAccounts()}
connectSSE();fetchAccounts();setInterval(checkStatus,3000);
</script></body></html>"""


async def index_handler(request):
    return web.Response(text=HTML_PAGE, content_type="text/html")


async def status_handler(request):
    running = current_process is not None and current_process.returncode is None
    task_name = getattr(current_process, "_task_name", "Running") if running else "Idle"
    return web.json_response({"running": running, "task": task_name})


async def accounts_get_handler(request):
    return web.json_response(load_saved_accounts())


async def accounts_post_handler(request):
    data = await request.json()
    line = data.get("line", "").strip()
    if line:
        with open(ACCS_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return web.json_response({"success": True})


async def accounts_delete_handler(request):
    try:
        idx = int(request.query.get("index", -1))
    except ValueError:
        idx = -1
    accounts = load_saved_accounts()
    if 1 <= idx <= len(accounts):
        del accounts[idx - 1]
        with open(ACCS_FILE, "w", encoding="utf-8") as f:
            for acc in accounts:
                f.write(acc["raw"] + "\n")
    return web.json_response({"success": True})


async def start_process(script, task_name, input_data, start_message, finish_message):
    global current_process
    if current_process is not None and current_process.returncode is None:
        return None
    broadcast_log(start_message)
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-u", str(ROOT / script), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=str(ROOT))
    proc._task_name = task_name
    current_process = proc
    if proc.stdin:
        proc.stdin.write(input_data.encode("utf-8"))
        await proc.stdin.drain()
        proc.stdin.close()
    asyncio.create_task(read_stream(proc.stdout))
    asyncio.create_task(read_stream(proc.stderr, "[ERR] "))

    async def wait_done():
        global current_process
        await proc.wait()
        broadcast_log(f"{finish_message} (Exit code {proc.returncode}) ---")
        if current_process == proc:
            current_process = None

    asyncio.create_task(wait_done())
    return proc


async def run_matches_handler(request):
    try:
        data = await request.json()
        rounds = int(data.get("rounds", 5))
        if not 1 <= rounds <= 1000:
            raise ValueError
    except (ValueError, TypeError):
        return web.json_response({"error": "Rounds must be between 1 and 1000"}, status=400)
    proc = await start_process("app.py", f"BR Matches ({rounds})", f"3\n{rounds}\n0\n",
                               f"--- Starting BR Matches ({rounds} rounds) ---", "--- Match Process Finished")
    if proc is None:
        return web.json_response({"error": "Another task is already running"}, status=400)
    return web.json_response({"started": True, "rounds": rounds})


async def run_generate_handler(request):
    try:
        data = await request.json()
        count = int(data.get("count", 4))
        name = str(data.get("name", "Guest")).strip()[:64]
        if not 1 <= count <= 20 or not name:
            raise ValueError
    except (ValueError, TypeError):
        return web.json_response({"error": "Count must be 1-20 and name cannot be empty"}, status=400)
    proc = await start_process("generate_accounts.py", f"Gen Accounts ({count})", f"{count}\n{name}\n",
                               f"--- Generating {count} Guest Account(s) ---", "--- Account Generation Finished")
    if proc is None:
        return web.json_response({"error": "Another task is already running"}, status=400)
    return web.json_response({"started": True, "count": count})


async def run_guild_join_handler(request):
    """Run app.py's Guild Join menu flow and stream its stdout/stderr to the dashboard."""
    try:
        data = await request.json()
        guild_id = str(data.get("guild_id", "")).strip()
        menu_choice = int(data.get("menu_choice"))
        if not guild_id or len(guild_id) > 64 or "\n" in guild_id or "\r" in guild_id:
            raise ValueError
        if not 1 <= menu_choice <= 99:
            raise ValueError
    except (ValueError, TypeError):
        return web.json_response({"error": "Provide a valid Guild ID and app.py menu choice (1-99)"}, status=400)
    proc = await start_process("app.py", f"Guild Join ({guild_id})",
                               f"{menu_choice}\n{guild_id}\n0\n",
                               f"--- Starting Guild Join for Guild ID {guild_id} (menu choice {menu_choice}) ---",
                               "--- Guild Join Process Finished")
    if proc is None:
        return web.json_response({"error": "Another task is already running"}, status=400)
    return web.json_response({"started": True, "guild_id": guild_id})


async def run_stop_handler(request):
    if current_process and current_process.returncode is None:
        try:
            current_process.terminate()
            broadcast_log("--- Sent SIGTERM to running process ---")
        except Exception as e:
            broadcast_log(f"[ERR] Failed to terminate: {e}")
    return web.json_response({"success": True})


async def sse_logs_handler(request):
    response = web.StreamResponse(status=200, headers={
        "Content-Type": "text/event-stream", "Cache-Control": "no-cache",
        "Connection": "keep-alive", "Access-Control-Allow-Origin": "*"})
    await response.prepare(request)
    queue = asyncio.Queue()
    log_subscribers.add(queue)
    try:
        for line in recent_logs:
            await response.write(f"data: {line}\n\n".encode("utf-8"))
        while True:
            line = await queue.get()
            await response.write(f"data: {line}\n\n".encode("utf-8"))
    except (asyncio.CancelledError, ConnectionResetError):
        pass
    finally:
        log_subscribers.discard(queue)
    return response


def create_app():
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/status", status_handler)
    app.router.add_get("/api/accounts", accounts_get_handler)
    app.router.add_post("/api/accounts", accounts_post_handler)
    app.router.add_delete("/api/accounts", accounts_delete_handler)
    app.router.add_post("/api/run/matches", run_matches_handler)
    app.router.add_post("/api/run/generate", run_generate_handler)
    app.router.add_post("/api/run/guild-join", run_guild_join_handler)
    app.router.add_post("/api/run/stop", run_stop_handler)
    app.router.add_get("/api/logs/stream", sse_logs_handler)
    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"Starting MIDxCYBERZONE Web Panel on port {port}...")
    web.run_app(create_app(), host="0.0.0.0", port=port)
