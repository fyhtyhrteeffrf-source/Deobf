import json
import os
import secrets
import time
from threading import Lock, Thread

import discord
from discord import app_commands
from discord.ext import commands
from flask import Flask, Response, request

# ---- سيرفر ويب صغير للاستضافة ----
_web = Flask(__name__)

@_web.route("/")
def _home():
    return "Bot is running"

# ============================================================
#                        الإعدادات
# ============================================================
TOKEN = os.environ.get("DISCORD_TOKEN", "")
OWNER_IDS = {int(x) for x in os.environ.get("OWNER_IDS", "1569876627100541038").replace(" ", "").split(",") if x.isdigit()}
PREFIX = os.environ.get("PREFIX", "!")
PROJECT_NAME = "Deobf Project"
PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://your-app-url.up.railway.app").rstrip("/")
SCRIPT_FILE = "protected_script.lua"
DATA_FILE = "keys_data.json"
BLUE = 0x5865F2

# ============================================================
#                        التخزين
# ============================================================
def load():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return {"keys": {}, "users": {}}

DATA = load()
_save_lock = Lock()

def save():
    with _save_lock:
        with open(DATA_FILE, "w", encoding="utf-8") as f: json.dump(DATA, f)

def is_owner(user): return user.id in OWNER_IDS

def active_license(uid):
    u = DATA["users"].get(str(uid))
    if not u or (u["expires"] and u["expires"] < time.time()): return None
    return u

# ============================================================
#     التحقق وتسليم السكربت
# ============================================================
@_web.route("/script")
def serve_script():
    key = (request.args.get("key") or "").strip().upper()
    hwid = (request.args.get("hwid") or "").strip()
    if len(hwid) < 8: return Response('warn("[license] invalid device id")', 400)
    
    info = DATA["keys"].get(key)
    if not info or not info.get("used_by"): return Response('warn("[license] invalid key")', 403)
    
    u = DATA["users"].get(str(info["used_by"]))
    if not u or u.get("key") != key: return Response('warn("[license] invalid key")', 403)
    if u["expires"] and u["expires"] < time.time(): return Response('warn("[license] key expired")', 403)
    
    bound = u.get("hwid")
    if not bound:
        u["hwid"] = hwid; save()
    elif bound != hwid: return Response('warn("[license] locked to another device")', 403)
    
    try:
        with open(SCRIPT_FILE, "r", encoding="utf-8") as f: return Response(f.read(), mimetype="text/plain")
    except Exception: return Response('warn("[license] script not available")', 503)

def loader_line(key):
    return 'loadstring(game:HttpGet("' + PUBLIC_URL + '/script?key=' + key + '&hwid=" .. game:GetService("RbxAnalyticsService"):GetClientId()))()'

# ============================================================
#                        الواجهة
# ============================================================
class RedeemModal(discord.ui.Modal, title="تفعيل المفتاح"):
    key = discord.ui.TextInput(label="المفتاح", placeholder="XXXX-XXXX-XXXX", min_length=6, max_length=40)

    async def on_submit(self, interaction: discord.Interaction):
        k = self.key.value.strip().upper()
        info = DATA["keys"].get(k)
        
        if info is None: return await interaction.response.send_message("❌ المفتاح غير صحيح.", ephemeral=True)
        if info["used_by"]: return await interaction.response.send_message("❌ المفتاح مستخدم.", ephemeral=True)
        if active_license(interaction.user.id): return await interaction.response.send_message("⚠️ عندك ترخيص فعّال.", ephemeral=True)
        
        now = time.time()
        info["used_by"] = interaction.user.id
        DATA["users"][str(interaction.user.id)] = {"key": k, "redeemed": now, "expires": (now + info["days"] * 86400) if info["days"] else 0, "resets": 0, "last_reset": 0}
        save()
        await interaction.response.send_message("✅ تم التفعيل! اضغط Get Script.", ephemeral=True)

class PanelView(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)

    @discord.ui.button(label="Redeem Key", emoji="🔑", style=discord.ButtonStyle.success, custom_id="kp:redeem")
    async def redeem(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RedeemModal())

    @discord.ui.button(label="Get Script", emoji="📜", style=discord.ButtonStyle.primary, custom_id="kp:script")
    async def get_script(self, interaction: discord.Interaction, button: discord.ui.Button):
        u = active_license(interaction.user.id)
        if not u: return await interaction.response.send_message("🔒 ما عندك ترخيص.", ephemeral=True)
        await interaction.response.send_message("📜 السطر:\n```lua\n" + loader_line(u["key"]) + "\n```", ephemeral=True)

# ============================================================
#                        البوت
# ============================================================
intents = discord.Intents.default()

class KeyBot(commands.Bot):
    def __init__(self): super().__init__(command_prefix=PREFIX, intents=intents, status=discord.Status.online)
    async def setup_hook(self):
        self.add_view(PanelView())
        await self.tree.sync()

bot = KeyBot()

@bot.event
async def on_ready(): print("✅ شغّال كـ", bot.user)

@bot.tree.command(name="panel", description="لوحة التحكم (للأونر)")
async def panel(interaction: discord.Interaction):
    if not is_owner(interaction.user): return await interaction.response.send_message("🔒 للأونر فقط.", ephemeral=True)
    e = discord.Embed(title=PROJECT_NAME + " Panel", description="اضغط الأزرار بالأسفل.", color=BLUE)
    await interaction.response.send_message(embed=e, view=PanelView())

@bot.tree.command(name="genkey", description="توليد مفاتيح (للأونر)")
async def genkey(interaction: discord.Interaction, count: int = 1, days: int = 30):
    if not is_owner(interaction.user): return await interaction.response.send_message("🔒 للأونر فقط.", ephemeral=True)
    keys = []
    for _ in range(count):
        k = "-".join(secrets.token_hex(2).upper() for _ in range(3))
        DATA["keys"][k] = {"days": days, "used_by": None}
        keys.append(k)
    save()
    await interaction.response.send_message("🔑 المفاتيح:\n```\n" + "\n".join(keys) + "\n```", ephemeral=True)

if __name__ == "__main__":
    Thread(target=lambda: _web.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000))), daemon=True).start()
    bot.run(TOKEN)
