import logging
import json
import os
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler

# ============ SOZLAMALAR ============
TOKEN = "8905162836:AAGpAGD-AVlGUpneVv3gvpBGbdrtNkcI7Sg"
ADMIN_ID = 1995341769

# Conversation states
(REG_ISMI, REG_TELEFON, REG_MASHINA, REG_RAQAM,
 MASHINA_SEL, MOY_SEL, FILIAL_SEL, KUN_SEL, SOAT_SEL, TEL_SEL, TASDIQ,
 QARZ_MIJOZ, QARZ_SUMMA, QARZ_MUDDAT, QARZ_IZOH) = range(15)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============ MA'LUMOTLAR BAZASI (JSON fayl) ============
DB_FILE = "avex_db.json"

def db_load():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"mijozlar": {}, "bronlar": [], "qarzlar": []}

def db_save(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# ============ FILIALLAR ============
FILIALLAR = [
    {"id": "juma", "nom": "1-Filial — Juma shahri", "manzil": "Pastdarg'om tumani, Juma shahri", "telefon": "+998 91 549 53 35", "ish_vaqti": "08:00-18:00"},
    {"id": "qoraganda", "nom": "2-Filial — Qoraganda", "manzil": "Pastdarg'om tumani, Qoraganda", "telefon": "+998 91 549 53 35", "ish_vaqti": "08:00-18:00"},
    # Yangi filial qo'shish: {"id": "yangi", "nom": "3-Filial — Nom", "manzil": "Manzil", "telefon": "+998...", "ish_vaqti": "08:00-18:00"},
]

MASHINALAR = {
    "nexia1": {"nom": "Nexia 1", "hajm": 3.5},
    "nexia2": {"nom": "Nexia 2", "hajm": 3.5},
    "cobalt": {"nom": "Cobalt", "hajm": 3.5},
    "matiz": {"nom": "Matiz", "hajm": 3.0},
    "spark": {"nom": "Spark", "hajm": 3.5},
    "lacetti": {"nom": "Lacetti", "hajm": 4.0},
    "gentra": {"nom": "Gentra", "hajm": 3.5},
    "damas": {"nom": "Damas/Labo", "hajm": 2.5},
    "tracker": {"nom": "Tracker", "hajm": 4.5},
    "malibu": {"nom": "Malibu", "hajm": 5.0},
    "captiva": {"nom": "Captiva", "hajm": 5.5},
    "camry": {"nom": "Camry", "hajm": 4.8},
    "prius": {"nom": "Prius", "hajm": 4.2},
    "boshqa": {"nom": "Boshqa", "hajm": 4.0},
}

MOY_TURLARI = {
    "mineral": {"nom": "🟤 Mineral", "narx": 45000, "tavsif": "3-5 ming km", "mos": ["nexia1", "damas"]},
    "yarim": {"nom": "🟡 Yarim sintetik", "narx": 80000, "tavsif": "7-10 ming km", "mos": ["nexia2", "cobalt", "matiz", "spark", "lacetti", "gentra"]},
    "sintetik": {"nom": "🟢 Sintetik", "narx": 120000, "tavsif": "10-15 ming km", "mos": ["tracker", "malibu", "captiva", "camry", "prius"]},
}

FILTR_NARX = {
    "nexia1": 25000, "nexia2": 25000, "cobalt": 30000, "matiz": 20000,
    "spark": 25000, "lacetti": 35000, "gentra": 30000, "damas": 20000,
    "tracker": 45000, "malibu": 40000, "captiva": 50000, "camry": 55000,
    "prius": 60000, "boshqa": 35000,
}
ISHCHI_HAQI = 30000

def fmt(n): return f"{int(n):,}".replace(",", " ")
def filial_by_id(fid): return next((f for f in FILIALLAR if f["id"] == fid), FILIALLAR[0])
def hisob(mid, moid):
    h = MASHINALAR[mid]["hajm"]
    mn = int(h * MOY_TURLARI[moid]["narx"])
    fn = FILTR_NARX.get(mid, 35000)
    return {"moy": mn, "filtr": fn, "ishchi": ISHCHI_HAQI, "jami": mn + fn + ISHCHI_HAQI, "hajm": h}

def mijoz_get(uid):
    db = db_load()
    return db["mijozlar"].get(str(uid))

def mijoz_save(uid, data):
    db = db_load()
    db["mijozlar"][str(uid)] = data
    db_save(db)

# ============ START ============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    uid = update.effective_user.id
    mijoz = mijoz_get(uid)

    if mijoz:
        await bosh_menyu(update, context, mijoz)
    else:
        await update.message.reply_text(
            "⚙️ *AVEX AUTO OIL ga xush kelibsiz!*\n"
            "━━━━━━━━━━━━━━━\n"
            "🏆 36 yillik tajriba\n"
            "📍 Pastdarg'om tumani\n\n"
            "Birinchi marta kelganingiz uchun ro'yxatdan o'tamiz.\n\n"
            "👤 *Ismingizni kiriting:*",
            parse_mode="Markdown"
        )
        return REG_ISMI

async def bosh_menyu(update, context, mijoz=None):
    uid = update.effective_user.id
    if not mijoz:
        mijoz = mijoz_get(uid)
    
    nom = mijoz["ismi"] if mijoz else "Mehmon"
    mashina = mijoz.get("mashina_nom", "—") if mijoz else "—"
    
    keyboard = [
        [InlineKeyboardButton("🛢️ Narx hisoblash", callback_data="narx"),
         InlineKeyboardButton("📅 Bron qilish", callback_data="bron")],
        [InlineKeyboardButton("📋 Barcha narxlar", callback_data="narxlar"),
         InlineKeyboardButton("📍 Filiallar", callback_data="manzil")],
        [InlineKeyboardButton("👤 Mening ma'lumotlarim", callback_data="mening"),
         InlineKeyboardButton("📞 Operator", callback_data="operator")],
    ]
    
    text = (
        f"👋 Salom, *{nom}*!\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🚗 Mashina: *{mashina}*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"Xizmat turini tanlang:"
    )
    
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    elif update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ============ RO'YXATDAN O'TISH ============
async def reg_ismi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["reg_ismi"] = update.message.text
    keyboard = [[KeyboardButton("📱 Raqamni yuborish", request_contact=True)]]
    await update.message.reply_text(
        f"✅ *{update.message.text}*, yaxshi!\n\n📞 Telefon raqamingizni yuboring:",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True),
        parse_mode="Markdown"
    )
    return REG_TELEFON

async def reg_telefon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.contact:
        tel = update.message.contact.phone_number
    else:
        tel = update.message.text
    context.user_data["reg_tel"] = tel
    
    keyboard = []
    row = []
    for mid, m in MASHINALAR.items():
        row.append(InlineKeyboardButton(m["nom"], callback_data=f"reg_m_{mid}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    await update.message.reply_text(
        "🚗 *Mashina turingizni tanlang:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return REG_MASHINA

async def reg_mashina(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    mid = query.data.replace("reg_m_", "")
    context.user_data["reg_mashina_id"] = mid
    context.user_data["reg_mashina_nom"] = MASHINALAR[mid]["nom"]
    
    await query.edit_message_text(
        f"✅ *{MASHINALAR[mid]['nom']}* tanlandi!\n\n🔢 Mashina raqamingizni kiriting:\n_(Masalan: 01 A 123 BC)_",
        parse_mode="Markdown"
    )
    return REG_RAQAM

async def reg_raqam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    mijoz_data = {
        "ismi": context.user_data["reg_ismi"],
        "telefon": context.user_data["reg_tel"],
        "telegram_id": uid,
        "mashina_id": context.user_data["reg_mashina_id"],
        "mashina_nom": context.user_data["reg_mashina_nom"],
        "mashina_raqam": update.message.text,
        "sana": datetime.now().strftime("%d/%m/%Y"),
    }
    mijoz_save(uid, mijoz_data)
    
    await update.message.reply_text(
        f"🎉 *Ro'yxatdan o'tdingiz!*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👤 Ism: *{mijoz_data['ismi']}*\n"
        f"📞 Tel: *{mijoz_data['telefon']}*\n"
        f"🚗 Mashina: *{mijoz_data['mashina_nom']}*\n"
        f"🔢 Raqam: *{mijoz_data['mashina_raqam']}*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"Endi xizmatlardan foydalanishingiz mumkin!",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )
    await bosh_menyu(update, context, mijoz_data)
    return ConversationHandler.END

# ============ NARX HISOBLASH ============
async def narx_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["jarayon"] = "narx"
    uid = query.from_user.id
    mijoz = mijoz_get(uid)
    
    if mijoz and mijoz.get("mashina_id"):
        mid = mijoz["mashina_id"]
        context.user_data["mashina_id"] = mid
        keyboard = [
            [InlineKeyboardButton(f"✅ {mijoz['mashina_nom']} (mening mashinam)", callback_data=f"m_{mid}")],
            [InlineKeyboardButton("🔄 Boshqa mashina tanlash", callback_data="boshqa_mashina")],
            [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")],
        ]
        await query.edit_message_text(
            f"🚗 Mashina tanlang:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
    else:
        await mashina_korsат(query)
    return MASHINA_SEL

async def mashina_korsат(query):
    keyboard = []
    row = []
    for mid, m in MASHINALAR.items():
        row.append(InlineKeyboardButton(m["nom"], callback_data=f"m_{mid}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")])
    await query.edit_message_text("🚗 *Mashina turini tanlang:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def mashina_tanlandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    mid = query.data.replace("m_", "")
    context.user_data["mashina_id"] = mid
    m = MASHINALAR[mid]
    
    tavsiya = ""
    for moid, moy in MOY_TURLARI.items():
        if mid in moy["mos"]:
            tavsiya = f"\n✅ Tavsiya: *{moy['nom']}*"
            break
    
    keyboard = [
        [InlineKeyboardButton("🟤 Mineral — 45,000/litr", callback_data="moy_mineral")],
        [InlineKeyboardButton("🟡 Yarim sintetik — 80,000/litr", callback_data="moy_yarim")],
        [InlineKeyboardButton("🟢 Sintetik — 120,000/litr", callback_data="moy_sintetik")],
        [InlineKeyboardButton("◀️ Orqaga", callback_data="qayta_mashina")],
    ]
    await query.edit_message_text(
        f"✅ *{m['nom']}* | Hajm: *{m['hajm']} litr*{tavsiya}\n\nMoy turini tanlang:",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )
    return MOY_SEL

async def moy_tanlandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    moid = query.data.replace("moy_", "")
    context.user_data["moy_id"] = moid
    mid = context.user_data["mashina_id"]
    h = hisob(mid, moid)
    jarayon = context.user_data.get("jarayon", "narx")
    
    natija = (
        f"💰 *NARX HISOBI*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🚗 *{MASHINALAR[mid]['nom']}* | {MOY_TURLARI[moid]['nom']}\n"
        f"📦 Hajm: {h['hajm']} litr\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🛢️ Moy: *{fmt(h['moy'])} so'm*\n"
        f"🔧 Filtr: *{fmt(h['filtr'])} so'm*\n"
        f"👨‍🔧 Ishchi haqi: *{fmt(h['ishchi'])} so'm*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"💵 *JAMI: {fmt(h['jami'])} so'm*\n"
        f"⏱️ ~15-20 daqiqa"
    )
    
    if jarayon == "bron":
        keyboard = [[InlineKeyboardButton("📅 Filial va vaqt tanlash", callback_data="filial_sel")],
                    [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
    else:
        keyboard = [[InlineKeyboardButton("📅 Bron qilish", callback_data="filial_sel")],
                    [InlineKeyboardButton("🔄 Qayta", callback_data="narx")],
                    [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
    
    await query.edit_message_text(natija, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return ConversationHandler.END

# ============ BRON ============
async def bron_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["jarayon"] = "bron"
    uid = query.from_user.id
    mijoz = mijoz_get(uid)
    if mijoz and mijoz.get("mashina_id"):
        context.user_data["mashina_id"] = mijoz["mashina_id"]
        keyboard = [
            [InlineKeyboardButton(f"✅ {mijoz['mashina_nom']} (mening mashinam)", callback_data=f"m_{mijoz['mashina_id']}")],
            [InlineKeyboardButton("🔄 Boshqa mashina", callback_data="boshqa_mashina")],
        ]
        await query.edit_message_text("🚗 Mashina tanlang:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await mashina_korsат(query)
    return MASHINA_SEL

async def filial_sel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton(f["nom"], callback_data=f"fil_{f['id']}")] for f in FILIALLAR]
    keyboard.append([InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")])
    matn = "🏢 *Filial tanlang:*\n\n" + "\n".join([f"📍 *{f['nom']}*\n{f['manzil']}" for f in FILIALLAR])
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return FILIAL_SEL

async def filial_tanlandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["filial_id"] = query.data.replace("fil_", "")
    bugun = datetime.now()
    keyboard = []
    row = []
    for i in range(7):
        kun = bugun + timedelta(days=i)
        kn = ["Du","Se","Ch","Pa","Ju","Sh","Ya"][kun.weekday()]
        row.append(InlineKeyboardButton(f"{kn} {kun.day}/{kun.month}", callback_data=f"kun_{kun.strftime('%Y%m%d')}"))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await query.edit_message_text("📅 *Kun tanlang:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return KUN_SEL

async def kun_tanlandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["sana"] = query.data.replace("kun_", "")
    soatlar = ["09:00","09:30","10:00","10:30","11:00","11:30","12:00","12:30","13:00","13:30","14:00","14:30","15:00","15:30","16:00","16:30","17:00","17:30"]
    keyboard = []
    row = []
    for s in soatlar:
        row.append(InlineKeyboardButton(s, callback_data=f"soat_{s}"))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    await query.edit_message_text("⏰ *Vaqt tanlang:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return SOAT_SEL

async def soat_tanlandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["soat"] = query.data.replace("soat_", "")
    uid = query.from_user.id
    mijoz = mijoz_get(uid)
    
    if mijoz and mijoz.get("telefon"):
        context.user_data["telefon"] = mijoz["telefon"]
        await bron_tasdiq_korsат(query, context, mijoz)
        return TASDIQ
    else:
        keyboard = [[KeyboardButton("📱 Raqam yuborish", request_contact=True)]]
        await query.message.reply_text("📞 Telefon raqamingizni yuboring:", reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True))
        return TEL_SEL

async def bron_tasdiq_korsат(query, context, mijoz=None):
    mid = context.user_data.get("mashina_id", "boshqa")
    moid = context.user_data.get("moy_id", "yarim")
    filial = filial_by_id(context.user_data.get("filial_id", FILIALLAR[0]["id"]))
    sana = context.user_data.get("sana", "")
    soat = context.user_data.get("soat", "")
    tel = context.user_data.get("telefon", "—")
    h = hisob(mid, moid)
    d = datetime.strptime(sana, "%Y%m%d") if sana else datetime.now()
    
    ismi = mijoz["ismi"] if mijoz else "Mehmon"
    mashina_raqam = mijoz.get("mashina_raqam", "—") if mijoz else "—"
    
    matn = (
        f"✅ *BRON TASDIQLASH*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👤 {ismi}\n"
        f"🚗 {MASHINALAR[mid]['nom']} | {mashina_raqam}\n"
        f"🛢️ {MOY_TURLARI[moid]['nom']}\n"
        f"🏢 {filial['nom']}\n"
        f"📅 {d.day}/{d.month}/{d.year} — {soat}\n"
        f"📞 {tel}\n"
        f"━━━━━━━━━━━━━━━\n"
        f"💵 *JAMI: {fmt(h['jami'])} so'm*"
    )
    keyboard = [
        [InlineKeyboardButton("✅ Tasdiqlash", callback_data="bron_ok"),
         InlineKeyboardButton("❌ Bekor", callback_data="bosh")]
    ]
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def tel_keldi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tel = update.message.contact.phone_number if update.message.contact else update.message.text
    context.user_data["telefon"] = tel
    uid = update.effective_user.id
    mijoz = mijoz_get(uid)
    
    await update.message.reply_text("✅", reply_markup=ReplyKeyboardRemove())
    
    mid = context.user_data.get("mashina_id", "boshqa")
    moid = context.user_data.get("moy_id", "yarim")
    filial = filial_by_id(context.user_data.get("filial_id", FILIALLAR[0]["id"]))
    sana = context.user_data.get("sana", "")
    soat = context.user_data.get("soat", "")
    h = hisob(mid, moid)
    d = datetime.strptime(sana, "%Y%m%d") if sana else datetime.now()
    ismi = mijoz["ismi"] if mijoz else "Mehmon"
    mashina_raqam = mijoz.get("mashina_raqam", "—") if mijoz else "—"
    
    matn = (
        f"✅ *BRON TASDIQLASH*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👤 {ismi}\n"
        f"🚗 {MASHINALAR[mid]['nom']} | {mashina_raqam}\n"
        f"🛢️ {MOY_TURLARI[moid]['nom']}\n"
        f"🏢 {filial['nom']}\n"
        f"📅 {d.day}/{d.month}/{d.year} — {soat}\n"
        f"📞 {tel}\n"
        f"━━━━━━━━━━━━━━━\n"
        f"💵 *JAMI: {fmt(h['jami'])} so'm*"
    )
    keyboard = [[InlineKeyboardButton("✅ Tasdiqlash", callback_data="bron_ok"),
                 InlineKeyboardButton("❌ Bekor", callback_data="bosh")]]
    await update.message.reply_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return TASDIQ

async def bron_ok(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    mijoz = mijoz_get(uid)
    
    mid = context.user_data.get("mashina_id", "boshqa")
    moid = context.user_data.get("moy_id", "yarim")
    filial = filial_by_id(context.user_data.get("filial_id", FILIALLAR[0]["id"]))
    sana = context.user_data.get("sana", "")
    soat = context.user_data.get("soat", "")
    tel = context.user_data.get("telefon", "—")
    h = hisob(mid, moid)
    d = datetime.strptime(sana, "%Y%m%d") if sana else datetime.now()
    
    db = db_load()
    bron_id = f"#{len(db['bronlar'])+1:04d}"
    db["bronlar"].append({
        "id": bron_id, "uid": uid,
        "ismi": mijoz["ismi"] if mijoz else "Mehmon",
        "mashina": MASHINALAR[mid]["nom"],
        "mashina_raqam": mijoz.get("mashina_raqam", "—") if mijoz else "—",
        "moy": MOY_TURLARI[moid]["nom"],
        "filial": filial["nom"],
        "sana": f"{d.day}/{d.month}/{d.year}",
        "soat": soat, "telefon": tel,
        "jami": h["jami"],
        "vaqt": datetime.now().strftime("%d/%m/%Y %H:%M")
    })
    db_save(db)
    
    # Admin ga xabar
    admin_xabar = (
        f"🔔 *YANGI BRON!*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🆔 {bron_id}\n"
        f"👤 {mijoz['ismi'] if mijoz else 'Mehmon'}\n"
        f"🚗 {MASHINALAR[mid]['nom']} | {mijoz.get('mashina_raqam','—') if mijoz else '—'}\n"
        f"🛢️ {MOY_TURLARI[moid]['nom']}\n"
        f"🏢 {filial['nom']}\n"
        f"📅 {d.day}/{d.month}/{d.year} — {soat}\n"
        f"📞 {tel}\n"
        f"💵 {fmt(h['jami'])} so'm"
    )
    try:
        await query.bot.send_message(ADMIN_ID, admin_xabar, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Admin xabar: {e}")
    
    keyboard = [[InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
    await query.edit_message_text(
        f"🎉 *Bron qabul qilindi!*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🆔 *{bron_id}*\n"
        f"🏢 {filial['nom']}\n"
        f"📅 *{d.day}/{d.month}/{d.year} — {soat}*\n\n"
        f"Operator tez orada bog'lanadi!\n"
        f"📞 {filial['telefon']}",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )
    return ConversationHandler.END

# ============ MENING MA'LUMOTLARIM ============
async def mening(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    mijoz = mijoz_get(uid)
    
    if not mijoz:
        await query.edit_message_text("❌ Ma'lumot topilmadi. /start bosing.")
        return
    
    db = db_load()
    mening_bronlar = [b for b in db["bronlar"] if b.get("uid") == uid]
    bron_matn = f"\n📋 Bronlar soni: *{len(mening_bronlar)}*" if mening_bronlar else ""
    
    keyboard = [
        [InlineKeyboardButton("✏️ Ma'lumotlarni yangilash", callback_data="reg_yangi")],
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")],
    ]
    await query.edit_message_text(
        f"👤 *MENING MA'LUMOTLARIM*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"Ism: *{mijoz['ismi']}*\n"
        f"📞 Tel: *{mijoz['telefon']}*\n"
        f"🚗 Mashina: *{mijoz['mashina_nom']}*\n"
        f"🔢 Raqam: *{mijoz.get('mashina_raqam','—')}*\n"
        f"📅 Qo'shilgan: *{mijoz.get('sana','—')}*"
        f"{bron_matn}",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )

# ============ ADMIN PANEL ============
async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Ruxsat yo'q!")
        return
    
    keyboard = [
        [InlineKeyboardButton("📋 Bronlar", callback_data="adm_bronlar"),
         InlineKeyboardButton("👥 Mijozlar", callback_data="adm_mijozlar")],
        [InlineKeyboardButton("💰 Qarz qo'shish", callback_data="adm_qarz"),
         InlineKeyboardButton("📊 Qarzdorlar", callback_data="adm_qarzdorlar")],
        [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")],
    ]
    await update.message.reply_text(
        "⚙️ *ADMIN PANEL*\n━━━━━━━━━━━━━━━",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )

async def adm_bronlar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = db_load()
    bronlar = db["bronlar"][-10:][::-1]
    
    if not bronlar:
        matn = "📋 *Bronlar yo'q*"
    else:
        matn = "📋 *OXIRGI 10 BRON:*\n━━━━━━━━━━━━━━━\n"
        for b in bronlar:
            matn += f"\n🆔 {b['id']} | {b['sana']} {b['soat']}\n👤 {b['ismi']} | 🚗 {b['mashina']}\n🏢 {b['filial']} | 💵 {fmt(b['jami'])}\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Admin panel", callback_data="adm_panel")]]
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def adm_mijozlar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = db_load()
    mijozlar = list(db["mijozlar"].values())
    
    if not mijozlar:
        matn = "👥 *Mijozlar yo'q*"
    else:
        matn = f"👥 *MIJOZLAR ({len(mijozlar)} ta):*\n━━━━━━━━━━━━━━━\n"
        for m in mijozlar[-20:]:
            matn += f"\n👤 {m['ismi']} | 📞 {m['telefon']}\n🚗 {m['mashina_nom']} | {m.get('mashina_raqam','—')}\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Admin panel", callback_data="adm_panel")]]
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def adm_qarz_boshlash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["jarayon"] = "qarz"
    
    db = db_load()
    mijozlar = list(db["mijozlar"].values())
    
    if not mijozlar:
        await query.edit_message_text("❌ Hali mijozlar yo'q!")
        return ConversationHandler.END
    
    keyboard = []
    for m in mijozlar:
        keyboard.append([InlineKeyboardButton(f"👤 {m['ismi']} | {m['mashina_nom']}", callback_data=f"qm_{m['telegram_id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Orqaga", callback_data="adm_panel")])
    
    await query.edit_message_text("💰 *Qarz qo'shish — Mijoz tanlang:*", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return QARZ_MIJOZ

async def qarz_mijoz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = int(query.data.replace("qm_", ""))
    context.user_data["qarz_uid"] = uid
    mijoz = mijoz_get(uid)
    context.user_data["qarz_mijoz_ismi"] = mijoz["ismi"]
    
    await query.edit_message_text(
        f"👤 *{mijoz['ismi']}* tanlandi\n\n💰 Qarz summasini kiriting (so'mda):\n_(Masalan: 150000)_",
        parse_mode="Markdown"
    )
    return QARZ_SUMMA

async def qarz_summa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        summa = int(update.message.text.replace(" ", "").replace(",", ""))
        context.user_data["qarz_summa"] = summa
        await update.message.reply_text(
            f"💰 Summa: *{fmt(summa)} so'm*\n\n📅 Necha kun muddatli? (raqam kiriting):",
            parse_mode="Markdown"
        )
        return QARZ_MUDDAT
    except:
        await update.message.reply_text("❌ Faqat raqam kiriting. Masalan: 150000")
        return QARZ_SUMMA

async def qarz_muddat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        muddat = int(update.message.text)
        context.user_data["qarz_muddat"] = muddat
        await update.message.reply_text(f"📅 Muddat: *{muddat} kun*\n\n📝 Izoh kiriting (qaysi xizmat):", parse_mode="Markdown")
        return QARZ_IZOH
    except:
        await update.message.reply_text("❌ Faqat raqam kiriting.")
        return QARZ_MUDDAT

async def qarz_izoh(update: Update, context: ContextTypes.DEFAULT_TYPE):
    izoh = update.message.text
    uid = context.user_data["qarz_uid"]
    mijoz = mijoz_get(uid)
    summa = context.user_data["qarz_summa"]
    muddat = context.user_data["qarz_muddat"]
    tugash = (datetime.now() + timedelta(days=muddat)).strftime("%d/%m/%Y")
    
    db = db_load()
    qarz_id = f"Q{len(db['qarzlar'])+1:03d}"
    db["qarzlar"].append({
        "id": qarz_id,
        "uid": uid,
        "ismi": mijoz["ismi"],
        "telefon": mijoz["telefon"],
        "summa": summa,
        "muddat": muddat,
        "tugash": tugash,
        "izoh": izoh,
        "holat": "active",
        "qoshilgan": datetime.now().strftime("%d/%m/%Y"),
    })
    db_save(db)
    
    # Mijozga xabar (botda bo'lsa)
    try:
        await update.message.bot.send_message(
            uid,
            f"⚠️ *Eslatma — Avex Auto Oil*\n"
            f"━━━━━━━━━━━━━━━\n"
            f"Hurmatli *{mijoz['ismi']}*,\n"
            f"Sizda *{fmt(summa)} so'm* qarz mavjud.\n"
            f"📝 {izoh}\n"
            f"📅 Muddat: *{tugash}* gacha\n\n"
            f"📞 +998 91 549 53 35",
            parse_mode="Markdown"
        )
        xabar_holat = "✅ Mijozga xabar yuborildi"
    except:
        xabar_holat = f"⚠️ Mijoz botda yo'q. Qo'lda xabardor qiling:\n📞 {mijoz['telefon']}"
    
    keyboard = [[InlineKeyboardButton("◀️ Admin panel", callback_data="adm_panel")]]
    await update.message.reply_text(
        f"✅ *Qarz qo'shildi!*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🆔 {qarz_id}\n"
        f"👤 {mijoz['ismi']}\n"
        f"💰 {fmt(summa)} so'm\n"
        f"📅 Muddat: {tugash}\n\n"
        f"{xabar_holat}",
        reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown"
    )
    return ConversationHandler.END

async def adm_qarzdorlar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = db_load()
    faol = [q for q in db["qarzlar"] if q["holat"] == "active"]
    
    if not faol:
        matn = "✅ *Hozir qarzdor yo'q!*"
    else:
        matn = f"💰 *QARZDORLAR ({len(faol)} ta):*\n━━━━━━━━━━━━━━━\n"
        for q in faol:
            tugash = datetime.strptime(q["tugash"], "%d/%m/%Y")
            qoldi = (tugash - datetime.now()).days
            status = "🔴 O'tib ketdi!" if qoldi < 0 else f"⏰ {qoldi} kun qoldi"
            matn += f"\n🆔 {q['id']} | 👤 {q['ismi']}\n💰 {fmt(q['summa'])} so'm | {status}\n📞 {q['telefon']}\n"
    
    keyboard = [
        [InlineKeyboardButton("✅ Qarz to'landi", callback_data="adm_tolandi")],
        [InlineKeyboardButton("🔔 Hammaga eslatma", callback_data="adm_eslatma")],
        [InlineKeyboardButton("◀️ Admin panel", callback_data="adm_panel")],
    ]
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def adm_tolandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = db_load()
    faol = [q for q in db["qarzlar"] if q["holat"] == "active"]
    
    if not faol:
        await query.edit_message_text("✅ Qarzdor yo'q!")
        return
    
    keyboard = [[InlineKeyboardButton(f"✅ {q['ismi']} — {fmt(q['summa'])} so'm", callback_data=f"tol_{q['id']}")] for q in faol]
    keyboard.append([InlineKeyboardButton("◀️ Orqaga", callback_data="adm_qarzdorlar")])
    await query.edit_message_text("Qaysi qarz to'landi?", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def qarz_tolandi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    qarz_id = query.data.replace("tol_", "")
    db = db_load()
    
    for q in db["qarzlar"]:
        if q["id"] == qarz_id:
            q["holat"] = "tolandi"
            q["tolangan"] = datetime.now().strftime("%d/%m/%Y")
            mijoz_ismi = q["ismi"]
            uid = q.get("uid")
            summa = q["summa"]
            
            # Mijozga xabar
            if uid:
                try:
                    await query.bot.send_message(
                        uid,
                        f"✅ *Avex Auto Oil*\n\n"
                        f"Hurmatli *{mijoz_ismi}*,\n"
                        f"*{fmt(summa)} so'm* qarzingiz to'landi deb belgilandi.\n"
                        f"Rahmat! 🙏",
                        parse_mode="Markdown"
                    )
                except:
                    pass
            break
    
    db_save(db)
    keyboard = [[InlineKeyboardButton("◀️ Qarzdorlar", callback_data="adm_qarzdorlar")]]
    await query.edit_message_text(f"✅ *{qarz_id}* — to'landi deb belgilandi!", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def adm_eslatma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = db_load()
    faol = [q for q in db["qarzlar"] if q["holat"] == "active"]
    
    yuborildi = 0
    qolda = []
    
    for q in faol:
        tugash = datetime.strptime(q["tugash"], "%d/%m/%Y")
        qoldi = (tugash - datetime.now()).days
        status = f"🔴 {abs(qoldi)} kun o'tib ketdi!" if qoldi < 0 else f"⏰ {qoldi} kun qoldi"
        
        uid = q.get("uid")
        if uid:
            try:
                await query.bot.send_message(
                    uid,
                    f"⚠️ *Eslatma — Avex Auto Oil*\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"Hurmatli *{q['ismi']}*,\n"
                    f"*{fmt(q['summa'])} so'm* qarzingiz bor.\n"
                    f"📝 {q['izoh']}\n"
                    f"{status}\n\n"
                    f"📞 +998 91 549 53 35",
                    parse_mode="Markdown"
                )
                yuborildi += 1
            except:
                qolda.append(f"{q['ismi']} — {q['telefon']}")
        else:
            qolda.append(f"{q['ismi']} — {q['telefon']}")
    
    matn = f"✅ *{yuborildi} ta* mijozga xabar yuborildi!"
    if qolda:
        matn += f"\n\n⚠️ *Qo'lda xabardor qiling:*\n" + "\n".join(qolda)
    
    keyboard = [[InlineKeyboardButton("◀️ Qarzdorlar", callback_data="adm_qarzdorlar")]]
    await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ============ BOSHQA CALLBACK ============
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    
    if data == "bosh": await bosh_menyu(update, context)
    elif data == "narxlar":
        await query.answer()
        matn = (
            "📋 *BARCHA NARXLAR*\n━━━━━━━━━━━━━━━\n\n"
            "🛢️ *MOY (1 litr):*\n"
            "🟤 Mineral — 45,000 so'm\n"
            "🟡 Yarim sintetik — 80,000 so'm\n"
            "🟢 Sintetik — 120,000 so'm\n\n"
            "🔧 *FILTR:*\n"
            "Nexia/Cobalt/Gentra — 25-30,000\n"
            "Spark/Lacetti — 25-35,000\n"
            "Damas/Labo — 20,000\n"
            "Tracker/Malibu — 40-45,000\n"
            "Captiva/Camry/Prius — 50-60,000\n\n"
            "👨‍🔧 *ISHCHI HAQI:* 30,000 so'm"
        )
        keyboard = [[InlineKeyboardButton("🧮 Narx hisoblash", callback_data="narx")],
                    [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
        await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    elif data == "manzil":
        await query.answer()
        matn = "📍 *FILIALLAR*\n━━━━━━━━━━━━━━━\n\n"
        for f in FILIALLAR:
            matn += f"🏢 *{f['nom']}*\n📍 {f['manzil']}\n⏰ {f['ish_vaqti']}\n📞 {f['telefon']}\n\n"
        keyboard = [[InlineKeyboardButton("📅 Bron qilish", callback_data="bron")],
                    [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
        await query.edit_message_text(matn, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    elif data == "operator":
        await query.answer()
        keyboard = [[InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")]]
        await query.edit_message_text("📞 *Operator:*\n\n☎️ +998 91 549 53 35\n💬 @samauto_oil\n⏰ 08:00-18:00", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    elif data == "mening": await mening(update, context)
    elif data == "boshqa_mashina": await query.answer(); await mashina_korsат(query)
    elif data == "qayta_mashina": await query.answer(); await mashina_korsат(query)
    elif data == "filial_sel": await filial_sel(update, context)
    elif data == "adm_panel":
        await query.answer()
        keyboard = [
            [InlineKeyboardButton("📋 Bronlar", callback_data="adm_bronlar"),
             InlineKeyboardButton("👥 Mijozlar", callback_data="adm_mijozlar")],
            [InlineKeyboardButton("💰 Qarz qo'shish", callback_data="adm_qarz"),
             InlineKeyboardButton("📊 Qarzdorlar", callback_data="adm_qarzdorlar")],
            [InlineKeyboardButton("🏠 Bosh menyu", callback_data="bosh")],
        ]
        await query.edit_message_text("⚙️ *ADMIN PANEL*\n━━━━━━━━━━━━━━━", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    elif data == "adm_bronlar": await adm_bronlar(update, context)
    elif data == "adm_mijozlar": await adm_mijozlar(update, context)
    elif data == "adm_qarzdorlar": await adm_qarzdorlar(update, context)
    elif data == "adm_tolandi": await adm_tolandi(update, context)
    elif data == "adm_eslatma": await adm_eslatma(update, context)
    elif data.startswith("tol_"): await qarz_tolandi(update, context)
    elif data == "reg_yangi":
        await query.answer()
        await query.edit_message_text("👤 *Yangi ismingizni kiriting:*", parse_mode="Markdown")

# ============ MAIN ============
def main():
    app = Application.builder().token(TOKEN).build()

    reg_conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            REG_ISMI: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_ismi)],
            REG_TELEFON: [MessageHandler(filters.CONTACT | filters.TEXT & ~filters.COMMAND, reg_telefon)],
            REG_MASHINA: [CallbackQueryHandler(reg_mashina, pattern="^reg_m_")],
            REG_RAQAM: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_raqam)],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    narx_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(narx_start, pattern="^narx$")],
        states={
            MASHINA_SEL: [CallbackQueryHandler(mashina_tanlandi, pattern="^m_")],
            MOY_SEL: [CallbackQueryHandler(moy_tanlandi, pattern="^moy_")],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    bron_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(bron_start, pattern="^bron$")],
        states={
            MASHINA_SEL: [CallbackQueryHandler(mashina_tanlandi, pattern="^m_")],
            MOY_SEL: [CallbackQueryHandler(moy_tanlandi, pattern="^moy_")],
            FILIAL_SEL: [CallbackQueryHandler(filial_tanlandi, pattern="^fil_")],
            KUN_SEL: [CallbackQueryHandler(kun_tanlandi, pattern="^kun_")],
            SOAT_SEL: [CallbackQueryHandler(soat_tanlandi, pattern="^soat_")],
            TEL_SEL: [
                CallbackQueryHandler(lambda u, c: None, pattern="^tel_yubor$"),
                MessageHandler(filters.CONTACT | filters.TEXT & ~filters.COMMAND, tel_keldi),
            ],
            TASDIQ: [CallbackQueryHandler(bron_ok, pattern="^bron_ok$")],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    qarz_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(adm_qarz_boshlash, pattern="^adm_qarz$")],
        states={
            QARZ_MIJOZ: [CallbackQueryHandler(qarz_mijoz, pattern="^qm_")],
            QARZ_SUMMA: [MessageHandler(filters.TEXT & ~filters.COMMAND, qarz_summa)],
            QARZ_MUDDAT: [MessageHandler(filters.TEXT & ~filters.COMMAND, qarz_muddat)],
            QARZ_IZOH: [MessageHandler(filters.TEXT & ~filters.COMMAND, qarz_izoh)],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    app.add_handler(reg_conv)
    app.add_handler(narx_conv)
    app.add_handler(bron_conv)
    app.add_handler(qarz_conv)
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CallbackQueryHandler(callback_handler))

    print("✅ Avex Auto Oil Bot ishga tushdi!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
