# -*- coding: utf-8 -*-
"""
🤖 DEOBFUSCATOR DISCORD BOT (v2 - WeAreDevs/Prometheus Support)
- يفك: Hex / Decimal / Base64 / string.char / loadstring
- يكشف ويفك: WeAreDevs / Prometheus (عبر أداة تلقائية)
- يكشف: Voltfuscator / Moonveil / Luraph / Moonsec / Hidelat / Clyde / Ironbrew
"""

import os
import re
import io
import sys
import base64
import asyncio
import subprocess
import zipfile
import urllib.request
from datetime import datetime

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

# ═══════════════════════════════════════════════
#             الإعدادات
# ═══════════════════════════════════════════════
TOKEN = os.environ.get("DISCORD_TOKEN", "")
PREFIX = os.environ.get("PREFIX", "!")

if not TOKEN:
    print("❌ ضع DISCORD_TOKEN في Environment Variables")
    sys.exit(1)

# ═══════════════════════════════════════════════
#             أنماط كشف VM Obfuscators
# ═══════════════════════════════════════════════
VM_PATTERNS = {
    "WeAreDevs":     r"[Ww]e[Aa]re[Dd]evs|wearedevs",
    "Prometheus":    r"[Pp]rometheus|prometheus_constants",
    "Voltfuscator":  r"[Vv]olt[Ff]uscator|voltfuscator",
    "Moonveil":      r"[Mm]oon[Vv]eil|moonveil|MoonVeil",
    "Luraph":        r"Luraph|LPH~|luraph",
    "Moonsec":       r"[Mm]oonsec|MoonSecV",
    "Hidelat":       r"[Hh]idelat",
    "Clyde":         r"[Cc]lyde",
    "Ironbrew":      r"[Ii]ronbrew",
}

def detect_vm(code: str) -> list:
    found = []
    for name, pattern in VM_PATTERNS.items():
        try:
            if re.search(pattern, code):
                found.append(name)
        except Exception:
            pass
    return found

# ═══════════════════════════════════════════════
#             أداة WeAreDevs / Prometheus
# ═══════════════════════════════════════════════
WEAREDEVS_DIR = os.path.join(os.getcwd(), "wearedevs_tool")
WEAREDEVS_SCRIPT = os.path.join(WEAREDEVS_DIR, "deobfuscate.py")

def ensure_wearedevs_tool():
    if os.path.exists(WEAREDEVS_SCRIPT):
        return True
    try:
        print("⏳ تحميل أداة WeAreDevs...")
        url = "https://github.com/Melodieshusband/WeAreDevs-Prometheus-Deobfuscator/archive/refs/heads/main.zip"
        zip_path = "wearedevs.zip"
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(".")
        if os.path.exists("WeAreDevs-Prometheus-Deobfuscator-main"):
            os.rename("WeAreDevs-Prometheus-Deobfuscator-main", WEAREDEVS_DIR)
        os.remove(zip_path)
        return True
    except Exception as e:
        print(f"❌ فشل تحميل الأداة: {e}")
        return False

def run_wearedevs_deobf(code):
    if not ensure_wearedevs_tool():
        return None, "فشل تحميل الأداة، جرب لاحقاً."
    
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "script.lua")
        with open(input_file, "w", encoding="utf-8") as f:
            f.write(code)
        
        try:
            print("⚙️ تشغيل أداة WeAreDevs...")
            result = subprocess.run(
                [sys.executable, WEAREDEVS_SCRIPT, input_file, "-o", tmpdir],
                cwd=WEAREDEVS_DIR,
                capture_output=True, text=True, timeout=180
            )
            
            out_file = os.path.join(tmpdir, "script.script.lua")
            if os.path.exists(out_file):
                with open(out_file, "r", encoding="utf-8") as f:
                    return f.read(), None
            
            for f_name in os.listdir(tmpdir):
                if f_name.endswith(".script.lua"):
                    with open(os.path.join(tmpdir, f_name), "r", encoding="utf-8") as f:
                        return f.read(), None
                        
            return None, f"لم يتم إنشاء ملف النتيجة. تفاصيل: {result.stdout[-200:] if result.stdout else 'خطأ غير معروف'}"
        except subprocess.TimeoutExpired:
            return None, "⏱ انتهت المهلة (الأداة أخذت وقت طويل جداً)."
        except Exception as e:
            return None, f"فشل التشغيل: {e}"

# ═══════════════════════════════════════════════
#             دوال الفك البسيط
# ═══════════════════════════════════════════════
def decode_hex(code: str) -> tuple:
    n = [0]
    def r(m):
        n[0] += 1
        return chr(int(m.group(1), 16))
    return re.sub(r"\\x([0-9a-fA-F]{2})", r, code), n[0]

def decode_decimal(code: str) -> tuple:
    n = [0]
    def r(m):
        v = int(m.group(1))
        if 0 <= v <= 255:
            n[0] += 1
            return chr(v)
        return m.group(0)
    return re.sub(r"\\(\d{1,3})", r, code), n[0]

def decode_unicode(code: str) -> tuple:
    n = [0]
    def r(m):
        try:
            n[0] += 1
            return chr(int(m.group(1), 16))
        except Exception:
            return m.group(0)
    return re.sub(r"\\u\{([0-9a-fA-F]+)\}", r, code), n[0]

def decode_string_char(code: str) -> tuple:
    n = [0]
    def r(m):
        nums = re.findall(r"\d+", m.group(1))
        if not nums:
            return m.group(0)
        n[0] += 1
        chars = "".join(chr(int(x) % 256) for x in nums)
        esc = chars.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return '"' + esc + '"'
    return re.sub(r"string\s*\.\s*char\s*\(([\d,\s]+)\)", r, code), n[0]

def decode_loadstring(code: str) -> tuple:
    m = re.match(
        r'^\s*(loadstring|load)\s*\(\s*("(?:[^"\\]|\\.)*")\s*\)\s*\(\s*\)\s*$',
        code.strip(),
    )
    if not m:
        return code, False
    inner = m.group(2)[1:-1]
    inner = inner.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
    inner = inner.replace('\\"', '"').replace("\\\\", "\\")
    inner = decode_hex(inner)[0]
    inner = decode_decimal(inner)[0]
    return inner, True

def decode_base64(code: str) -> tuple:
    try:
        s = re.sub(r"\s+", "", code)
        if len(s) % 4 != 0:
            return code, False
        if not re.match(r"^[A-Za-z0-9+/]+={0,2}$", s):
            return code, False
        return base64.b64decode(s).decode("utf-8", errors="replace"), True
    except Exception:
        return code, False

def full_deobfuscate(code: str) -> tuple:
    result = code
    notes = []

    r, ok = decode_loadstring(result)
    if ok:
        result = r
        notes.append("✅ loadstring")

    r, n = decode_string_char(result)
    if n:
        result = r
        notes.append(f"✅ {n}x string.char")

    r, n = decode_hex(result)
    if n:
        result = r
        notes.append(f"✅ {n}x Hex")

    r, n = decode_unicode(result)
    if n:
        result = r
        notes.append(f"✅ {n}x Unicode")

    r, n = decode_decimal(result)
    if n:
        result = r
        notes.append(f"✅ {n}x Decimal")

    r, ok = decode_base64(result)
    if ok:
        result = r
        notes.append("✅ Base64")

    return result, notes

def normalize_url(url: str) -> str:
    url = url.strip()
    if re.match(r"^[A-Za-z0-9]{8}$", url):
        return f"https://pastebin.com/raw/{url}"
    if "github.com" in url and "/blob/" in url:
        url = url.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url

async def fetch_url(url: str, timeout: int = 30) -> tuple:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=timeout),
                headers={"User-Agent": "Mozilla/5.0 DeobfBot/1.0"},
            ) as resp:
                if resp.status != 200:
                    return None, f"HTTP {resp.status}: {resp.reason}"
                return await resp.text(errors="replace"), None
    except asyncio.TimeoutError:
        return None, "⏱ انتهت المهلة"
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

# ═══════════════════════════════════════════════
#             البوت
# ═══════════════════════════════════════════════
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

@bot.event
async def on_ready():
    print(f"✅ [{bot.user}] متصل!")
    print(f"   السيرفرات: {len(bot.guilds)}")
    for guild in bot.guilds:
        try:
            bot.tree.copy_global_to(guild=guild)
            synced = await bot.tree.sync(guild=guild)
            print(f"   ✅ {len(synced)} commands → {guild.name}")
        except Exception as e:
            print(f"   ⚠️ {guild.name}: {e}")

async def send_result(interaction, title, code, notes=None):
    if len(code) > 3500:
        file = discord.File(
            io.BytesIO(code.encode("utf-8")),
            filename="deobfuscated.lua",
        )
        embed = discord.Embed(
            title=f"✅ {title}",
            description=f"**الحجم:** {len(code):,} حرف\n**مرفق أدناه** ⬇️",
            color=0x3C78FF,
            timestamp=datetime.now(),
        )
        if notes:
            embed.add_field(name="ملاحظات", value="\n".join(notes)[:1020], inline=False)
        await interaction.followup.send(embed=embed, file=file)
    else:
        embed = discord.Embed(
            title=f"✅ {title}",
            description=f"```lua\n{code}\n```",
            color=0x3C78FF,
            timestamp=datetime.now(),
        )
        if notes:
            embed.add_field(name="ملاحظات", value="\n".join(notes)[:1020], inline=False)
        embed.set_footer(text=f"الحجم: {len(code):,} حرف")
        await interaction.followup.send(embed=embed)

# ═══════════════════════════════════════════════
#             الأوامر
# ═══════════════════════════════════════════════
@bot.tree.command(name="deobf", description="فك كود مشفّر مباشرة")
@app_commands.describe(code="الكود المشفّر")
async def cmd_deobf(interaction: discord.Interaction, code: str):
    await interaction.response.defer(thinking=True)

    vm = detect_vm(code)
    if vm:
        if "WeAreDevs" in vm or "Prometheus" in vm:
            await interaction.followup.send("⏳ كُشف `WeAreDevs/Prometheus`. جاري تشغيل الأداة المتخصصة... (قد تأخذ دقيقة)")
            loop = asyncio.get_event_loop()
            result_code, err = await loop.run_in_executor(None, run_wearedevs_deobf, code)
            if result_code:
                await send_result(interaction, "فك WeAreDevs/Prometheus", result_code, ["✅ تم الفك بنجاح"])
            else:
                await interaction.followup.send(f"❌ فشل الفك: {err}")
            return

        embed = discord.Embed(
            title="⚠️ كُشف VM Obfuscator",
            description=(
                "**الأداة:** " + ", ".join(f"`{v}`" for v in vm) + "\n\n"
                "❌ **لا يمكن فكها في البوت حالياً**\n"
                "💡 يدعم البوت حالياً فك: WeAreDevs, Prometheus"
            ),
            color=0xFFB43C,
        )
        await interaction.followup.send(embed=embed)
        return

    result, notes = full_deobfuscate(code)
    if not notes:
        embed = discord.Embed(
            title="⚠️ لم يُكتشف تشفير",
            description=(
                "**المدعوم:**\n"
                "• Hex (`\\x48\\x65`)\n"
                "• Decimal (`\\72\\101`)\n"
                "• Unicode (`\\u{48}`)\n"
                "• `string.char(72,101)`\n"
                "• `loadstring(\"...\")()`\n"
                "• Base64\n"
                "• WeAreDevs / Prometheus (VM)"
            ),
            color=0xFFB43C,
        )
        await interaction.followup.send(embed=embed)
        return

    await send_result(interaction, "فك ناجح", result, notes)


@bot.tree.command(name="url", description="فك من رابط (Pastebin/GitHub/أي رابط)")
@app_commands.describe(url="الرابط أو Pastebin ID")
async def cmd_url(interaction: discord.Interaction, url: str):
    await interaction.response.defer(thinking=True)

    norm_url = normalize_url(url)
    await interaction.followup.send(f"⏳ تحميل: `{norm_url[:100]}`")

    content, err = await fetch_url(norm_url)
    if err:
        embed = discord.Embed(
            title="❌ فشل التحميل",
            description=f"`{err}`",
            color=0xFF5050,
        )
        await interaction.followup.send(embed=embed)
        return

    vm = detect_vm(content)
    if vm:
        if "WeAreDevs" in vm or "Prometheus" in vm:
            await interaction.followup.send("⏳ كُشف `WeAreDevs/Prometheus`. جاري تشغيل الأداة المتخصصة...")
            loop = asyncio.get_event_loop()
            result_code, err = await loop.run_in_executor(None, run_wearedevs_deobf, content)
            if result_code:
                await send_result(interaction, "فك WeAreDevs/Prometheus (من URL)", result_code, ["✅ تم الفك بنجاح"])
            else:
                await interaction.followup.send(f"❌ فشل الفك: {err}")
            return

        embed = discord.Embed(
            title="⚠️ كُشف VM Obfuscator",
            description=(
                "**الأداة:** " + ", ".join(f"`{v}`" for v in vm) + "\n\n"
                "❌ لا يمكن فكها في البوت حالياً\n"
                f"**الحجم:** {len(content):,} حرف"
            ),
            color=0xFFB43C,
        )
        await interaction.followup.send(embed=embed)
        return

    result, notes = full_deobfuscate(content)
    if not notes:
        await interaction.followup.send("⚠️ لم يُكتشف تشفير")
        return

    await send_result(interaction, "فك من URL", result, notes)


@bot.tree.command(name="file", description="فك ملف مرفق")
@app_commands.describe(file="ملف .lua أو .txt")
async def cmd_file(interaction: discord.Interaction, file: discord.Attachment):
    await interaction.response.defer(thinking=True)

    if file.size > 5 * 1024 * 1024:
        await interaction.followup.send("❌ الملف أكبر من 5MB")
        return

    try:
        content = (await file.read()).decode("utf-8", errors="replace")
    except Exception as e:
        await interaction.followup.send(f"❌ فشل قراءة الملف: {e}")
        return

    vm = detect_vm(content)
    if vm:
        if "WeAreDevs" in vm or "Prometheus" in vm:
            await interaction.followup.send("⏳ كُشف `WeAreDevs/Prometheus`. جاري تشغيل الأداة المتخصصة...")
            loop = asyncio.get_event_loop()
            result_code, err = await loop.run_in_executor(None, run_wearedevs_deobf, content)
            if result_code:
                await send_result(interaction, f"فك {file.filename}", result_code, ["✅ تم الفك بنجاح"])
            else:
                await interaction.followup.send(f"❌ فشل الفك: {err}")
            return

        embed = discord.Embed(
            title="⚠️ كُشف VM Obfuscator",
            description=(
                "**الأداة:** " + ", ".join(f"`{v}`" for v in vm) + "\n\n"
                f"**الملف:** `{file.filename}`\n"
                "❌ لا يمكن فكها في البوت حالياً"
            ),
            color=0xFFB43C,
        )
        await interaction.followup.send(embed=embed)
        return

    result, notes = full_deobfuscate(content)
    if not notes:
        await interaction.followup.send("⚠️ لم يُكتشف تشفير")
        return

    await send_result(interaction, f"فك: {file.filename}", result, notes)


@bot.tree.command(name="detect", description="كشف نوع التشفير فقط")
@app_commands.describe(code="الكود")
async def cmd_detect(interaction: discord.Interaction, code: str):
    vm = detect_vm(code)
    simple = []

    simple_patterns = {
        "Hex":         r"\\x[0-9a-fA-F]{2}",
        "Decimal":     r"\\\d{1,3}",
        "Unicode":     r"\\u\{[0-9a-fA-F]+\}",
        "string.char": r"string\s*\.\s*char\s*\(",
        "loadstring":  r"^\s*(loadstring|load)\s*\(",
    }
    for name, pattern in simple_patterns.items():
        try:
            if re.search(pattern, code, re.MULTILINE):
                simple.append(name)
        except Exception:
            pass

    stripped = re.sub(r"\s+", "", code)
    if (len(stripped) >= 8 and len(stripped) % 4 == 0
            and re.match(r"^[A-Za-z0-9+/]+={0,2}$", stripped)
            and re.search(r"[A-Z]", stripped) and re.search(r"[a-z]", stripped)):
        simple.append("Base64")

    if not vm and not simple:
        await interaction.response.send_message("⚠️ لم يُكتشف تشفير معروف")
        return

    embed = discord.Embed(title="🔍 نتيجة الكشف", color=0x8C46F0)
    if vm:
        embed.add_field(
            name="⚠️ VM Obfuscators",
            value="\n".join(f"• `{v}`" for v in vm),
            inline=False,
        )
    if simple:
        embed.add_field(
            name="✅ تشفير بسيط",
            value="\n".join(f"• {s}" for s in simple),
            inline=False,
        )
    embed.set_footer(text=f"الحجم: {len(code):,} حرف")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="tools", description="قائمة الأدوات المدعومة للكشف")
async def cmd_tools(interaction: discord.Interaction):
    embed = discord.Embed(
        title="⚙️ الأدوات المدعومة",
        description="البوت يكشف هذي الأدوات، ويفك WeAreDevs/Prometheus تلقائياً",
        color=0x8C46F0,
    )
    vm_list = "\n".join(f"• `{v}`" for v in VM_PATTERNS.keys())
    embed.add_field(name="VM Obfuscators", value=vm_list[:1020], inline=False)
    embed.add_field(
        name="✅ فك بسيط",
        value="\n".join(["Hex", "Decimal", "Unicode", "string.char", "loadstring", "Base64"]),
        inline=False,
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="help", description="مساعدة")
async def cmd_help(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🔓 Deobfuscator Bot",
        description="فك تشفير السكربتات من Discord",
        color=0x3C78FF,
    )
    embed.add_field(
        name="📝 الأوامر",
        value=(
            "`/deobf <code>` — فك كود مباشر\n"
            "`/url <link>` — فك من رابط\n"
            "`/file <attachment>` — فك ملف\n"
            "`/detect <code>` — كشف النوع فقط\n"
            "`/tools` — قائمة الأدوات\n"
            "`/help` — هذه القائمة"
        ),
        inline=False,
    )
    embed.add_field(
        name="💡 ملاحظة",
        value=(
            "البوت يفك WeAreDevs و Prometheus تلقائياً.\n"
            "باقي الـ VM Obfuscators يكشفها فقط."
        ),
        inline=False,
    )
    await interaction.response.send_message(embed=embed)

if __name__ == "__main__":
    print("🚀 بدء البوت...")
    bot.run(TOKEN)
