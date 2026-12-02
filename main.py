import os
import sqlite3
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_USER_ID", "0"))

MODELS = [
    "Seedance 2.5",
    "Kling 4.0",
    "Flux Video",
    "Nano Banana Pro",
    "ChatGPT Images 2.6 Sunburst"
]

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

db = sqlite3.connect("vortex.db")
db.execute("""
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    kind TEXT,
    model TEXT,
    description TEXT,
    status TEXT DEFAULT 'Beklemede'
)
""")
db.commit()


def is_admin(interaction):
    return interaction.user.id == ADMIN_ID and ADMIN_ID != 0


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"VORTEX AI aktif: {bot.user}")


@bot.tree.command(name="istek", description="Vortex AI üretim isteği oluştur")
@app_commands.describe(
    tur="Fotoğraf veya video",
    model="Kullanılacak model",
    aciklama="İsteğini açıkla",
    referans="İsteğe bağlı fotoğraf veya video"
)
@app_commands.choices(
    tur=[
        app_commands.Choice(name="Fotoğraf", value="Fotoğraf"),
        app_commands.Choice(name="Video", value="Video")
    ],
    model=[
        app_commands.Choice(name=m, value=m) for m in MODELS
    ]
)
async def istek(
    interaction: discord.Interaction,
    tur: app_commands.Choice[str],
    model: app_commands.Choice[str],
    aciklama: str,
    referans: discord.Attachment = None
):
    await interaction.response.defer(ephemeral=True)

    cursor = db.execute(
        "INSERT INTO requests (user_id, kind, model, description) VALUES (?, ?, ?, ?)",
        (interaction.user.id, tur.value, model.value, aciklama)
    )
    request_id = cursor.lastrowid
    db.commit()

    try:
        admin = await bot.fetch_user(ADMIN_ID)

        embed = discord.Embed(
            title=f"VORTEX AI | Yeni İstek #{request_id}",
            color=0x5865F2
        )
        embed.add_field(
            name="Kullanıcı",
            value=f"{interaction.user} (`{interaction.user.id}`)",
            inline=False
        )
        embed.add_field(name="Tür", value=tur.value)
        embed.add_field(name="Model", value=model.value)
        embed.add_field(name="Açıklama", value=aciklama, inline=False)
        embed.add_field(name="Durum", value="Beklemede")

        await admin.send(embed=embed)

        if referans:
            if referans.size <= 25 * 1024 * 1024:
                await admin.send(
                    content=f"İstek #{request_id} referans dosyası:",
                    file=await referans.to_file()
                )
            else:
                await admin.send(
                    f"İstek #{request_id}: Dosya büyük: {referans.url}"
                )

        await interaction.followup.send(
            f"✅ İsteğin alındı! Talep numaran: **#{request_id}**",
            ephemeral=True
        )

    except Exception as error:
        print("DM hatası:", error)
        await interaction.followup.send(
            f"Talep #{request_id} kaydedildi fakat yöneticiye ulaşılamadı.",
            ephemeral=True
        )


@bot.tree.command(name="modeller", description="Vortex AI modelleri")
async def modeller(interaction: discord.Interaction):
    await interaction.response.send_message(
        "**VORTEX AI MODELLERİ**\n" +
        "\n".join(f"• {m}" for m in MODELS),
        ephemeral=True
    )


@bot.tree.command(name="durum", description="Son talebinin durumunu göster")
async def durum(interaction: discord.Interaction):
    row = db.execute(
        "SELECT id, status FROM requests WHERE user_id=? ORDER BY id DESC LIMIT 1",
        (interaction.user.id,)
    ).fetchone()

    if not row:
        await interaction.response.send_message(
            "Henüz bir talebin yok.", ephemeral=True
        )
        return

    await interaction.response.send_message(
        f"Talep #{row[0]} | Durum: **{row[1]}**",
        ephemeral=True
    )


@bot.tree.command(name="tamamla", description="Talebi tamamlandı olarak işaretle")
async def tamamla(interaction: discord.Interaction, talep_no: int):
    if not is_admin(interaction):
        await interaction.response.send_message(
            "Bu komut sadece yöneticiye açık.", ephemeral=True
        )
        return

    row = db.execute(
        "SELECT user_id FROM requests WHERE id=?", (talep_no,)
    ).fetchone()

    if not row:
        await interaction.response.send_message(
            "Talep bulunamadı.", ephemeral=True
        )
        return

    db.execute(
        "UPDATE requests SET status='Tamamlandı' WHERE id=?",
        (talep_no,)
    )
    db.commit()

    try:
        user = await bot.fetch_user(row[0])
        await user.send(
            f"✅ **VORTEX AI**\nTalebin #{talep_no} tamamlandı!"
        )
        result = "Kullanıcıya DM gönderildi."
    except discord.HTTPException:
        result = "DM gönderilemedi."

    await interaction.response.send_message(
        result, ephemeral=True
    )


@bot.tree.command(name="reddet", description="Talebi reddet")
async def reddet(
    interaction: discord.Interaction,
    talep_no: int,
    sebep: str
):
    if not is_admin(interaction):
        await interaction.response.send_message(
            "Bu komut sadece yöneticiye açık.", ephemeral=True
        )
        return

    row = db.execute(
        "SELECT user_id FROM requests WHERE id=?", (talep_no,)
    ).fetchone()

    if not row:
        await interaction.response.send_message(
            "Talep bulunamadı.", ephemeral=True
        )
        return

    db.execute(
        "UPDATE requests SET status='Reddedildi' WHERE id=?",
        (talep_no,)
    )
    db.commit()

    try:
        user = await bot.fetch_user(row[0])
        await user.send(
            f"VORTEX AI\nTalebin #{talep_no} reddedildi.\nSebep: {sebep}"
        )
    except discord.HTTPException:
        pass

    await interaction.response.send_message(
        f"Talep #{talep_no} reddedildi.", ephemeral=True
    )


if not TOKEN or not ADMIN_ID:
    raise RuntimeError("DISCORD_TOKEN ve ADMIN_USER_ID ayarlanmalı!")

bot.run(TOKEN)
