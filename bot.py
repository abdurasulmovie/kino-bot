import asyncio
import sqlite3
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, InlineQuery, InlineQueryResultArticle, InputTextMessageContent
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties

# --- 1. SOZLAMALAR ---
TOKEN = '8628793854:AAHHbKFq3djy3t8HunZYmbrWiG_DxNHvrY0'
ADMIN_ID = 6834542994

# Sening kanallaring
CHANNELS = [
    {"id": -1003859551668, "url": "https://t.me/cinemotionmovie"},
    {"id": -1003752664553, "url": "https://t.me/seriall_hub"}
]

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

# --- 2. BAZA BILAN ISHLASH ---
db = sqlite3.connect("kino_bazasi.db")
cursor = db.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS movies (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, file_id TEXT)")
db.commit()

class AddMovie(StatesGroup):
    waiting_for_video = State()
    waiting_for_title = State()

# --- 3. MAJBURIY OBUNANI TEKSHIRISH ---
async def check_sub(user_id):
    for channel in CHANNELS:
        try:
            member = await bot.get_chat_member(chat_id=channel['id'], user_id=user_id)
            if member.status in ["left", "kicked"]:
                return False
        except Exception:
            # Bot kanalda admin bo'lmasa tekshira olmaydi
            continue
    return True

# --- 4. START KOMANDASI ---
@dp.message(Command("start"))
async def start(message: types.Message):
    if not await check_sub(message.from_user.id):
        buttons = [[InlineKeyboardButton(text=f"{i+1}-kanalga obuna bo'lish", url=ch['url'])] for i, ch in enumerate(CHANNELS)]
        buttons.append([InlineKeyboardButton(text="Tekshirish ✅", callback_data="check_sub")])
        
        markup = InlineKeyboardMarkup(inline_keyboard=buttons)
        await message.answer("❌ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:", reply_markup=markup)
        return

    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Kino izlash", switch_inline_query_current_chat="")]
    ])
    await message.answer(
        f"Salom, {message.from_user.full_name}!\n\n"
        f"✅ Obuna tasdiqlandi. Kinolar olamiga xush kelibsiz!\n\n"
        f"🎬 Kino kodini yozing yoki izlash tugmasini bosing:", 
        reply_markup=markup
    )

@dp.callback_query(F.data == "check_sub")
async def check_callback(call: types.CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.message.delete()
        await start(call.message)
    else:
        await call.answer("Hali hamma kanalga obuna bo'lmadingiz! ❌", show_alert=True)

# --- 5. ADMIN QISMI (KINO QO'SHISH) ---
@dp.message(Command("admin"), F.from_user.id == ADMIN_ID)
async def admin_panel(message: types.Message, state: FSMContext):
    await message.answer("Kino videosini yuboring (file_id olish uchun):")
    await state.set_state(AddMovie.waiting_for_video)

@dp.message(AddMovie.waiting_for_video, F.video)
async def get_video(message: types.Message, state: FSMContext):
    await state.update_data(file_id=message.video.file_id)
    await message.answer("Kino nomini (yoki kodini) yozing:")
    await state.set_state(AddMovie.waiting_for_title)

@dp.message(AddMovie.waiting_for_title)
async def get_title(message: types.Message, state: FSMContext):
    data = await state.get_data()
    cursor.execute("INSERT INTO movies (title, file_id) VALUES (?, ?)", (message.text, data['file_id']))
    db.commit()
    await message.answer(f"✅ Kino saqlandi! Kodu: <b>{message.text}</b>")
    await state.clear()

# --- 6. INLINE QIDIRUV (TO'G'RILANGAN) ---
@dp.inline_query()
async def inline_search(query: InlineQuery):
    if not await check_sub(query.from_user.id):
        return
    text = query.query.strip()
    
    # Agar qidiruv maydoni bo'sh bo'lsa, hech narsa chiqmaydi
    if not text:
        await query.answer([], is_personal=True, cache_time=5, 
                           switch_pm_text="Kino kodini yoki ismini yozing...", 
                           switch_pm_parameter="start")
        return

    cursor.execute("SELECT title, file_id FROM movies WHERE title LIKE ?", (f"%{text}%",))
    results = cursor.fetchall()

    items = []
    for i, (title, file_id) in enumerate(results[:50]):
        items.append(InlineQueryResultArticle(
            id=str(i),
            title=title,
            input_message_content=InputTextMessageContent(message_text=title),
            description="Kinoni tanlash uchun bosing"
        ))
    
    await query.answer(items, is_personal=True, cache_time=5)

# --- 7. TO'G'RIDAN-TO'G'RI KOD YUBORILGANDA ---
@dp.message()
async def search_movie(message: types.Message):
    if not await check_sub(message.from_user.id):
        await start(message)
        return

    cursor.execute("SELECT file_id FROM movies WHERE title = ?", (message.text,))
    res = cursor.fetchone()
    if res:
        await message.answer_video(res[0], caption=f"🎬 Kino: {message.text}")
    else:
        await message.answer("😔 Bunday kodli kino topilmadi.")

# --- 8. ISHGA TUSHIRISH ---
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
