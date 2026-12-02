import asyncio
import logging
import re
import time
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from config import ADMIN_IDS, STORAGE_CHAT_ID
import db
import texts

router = Router()


class AdminStates(StatesGroup):
    waiting_channel_input = State()       # @username, t.me link or forwarded post
    waiting_channel_invite = State()      # invite link https://t.me/+...
    waiting_channel_update_link = State() # new invite link for an existing channel
    waiting_movie_code = State()          # new code
    waiting_movie_media = State()         # media for new movie
    waiting_edit_old_code = State()       # existing code to edit
    waiting_edit_choice = State()         # choose edit code or media
    waiting_edit_new_code = State()       # new code number
    waiting_edit_new_media = State()      # new media
    waiting_add_admin = State()           # user_id or forwarded message
    waiting_del_admin = State()           # user_id to remove
    waiting_broadcast_message = State()   # message to broadcast
    waiting_broadcast_confirm = State()   # confirmation before sending


async def is_admin(user_id: int) -> bool:
    if user_id in ADMIN_IDS:
        return True
    if hasattr(db, "is_db_admin"):
        return await db.is_db_admin(user_id)
    return False


def get_cancel_keyboard(callback_data: str = "admin_main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="❌ Bekor qilish", callback_data=callback_data)]]
    )


def get_admin_main_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="📢 Kanallar", callback_data="admin_channels")],
        [InlineKeyboardButton(text="🎬 Kino kodlari", callback_data="admin_movies")],
        [InlineKeyboardButton(text="👥 Adminlar", callback_data="admin_users")],
        [InlineKeyboardButton(text=texts.ADMIN_BROADCAST_BTN, callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🧹 Eski so‘rovlarni tozalash", callback_data="admin_clean_reqs")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_admin(user_id):
        await message.answer(f"Siz admin emassiz. Sizning ID: {user_id}")
        return
    await state.clear()
    await message.answer(
        "🛠 <b>Admin Panel</b>\n\nQuyidagi bo'limlardan birini tanlang:",
        reply_markup=get_admin_main_keyboard(),
    )


@router.callback_query(F.data == "admin_main")
async def cb_admin_main(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.clear()
    try:
        await callback.message.edit_text(
            "🛠 <b>Admin Panel</b>\n\nQuyidagi bo'limlardan birini tanlang:",
            reply_markup=get_admin_main_keyboard(),
        )
    except Exception:
        await callback.message.answer(
            "🛠 <b>Admin Panel</b>", reply_markup=get_admin_main_keyboard()
        )
    await callback.answer()


# ===================== CHANNELS MANAGEMENT =====================


@router.callback_query(F.data == "admin_channels")
async def cb_admin_channels(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.clear()
    channels = await db.list_channels()
    buttons = []

    text = "📢 <b>Ulangan kanallar (Maksimal 7 ta):</b>\n\n"
    if not channels:
        text += "<i>Hozircha kanallar mavjud emas.</i>\n"
    else:
        for idx, ch in enumerate(channels[:7], start=1):
            chat_id = ch[0] if isinstance(ch, (list, tuple)) else ch.get("chat_id")
            invite = ch[1] if isinstance(ch, (list, tuple)) else ch.get("invite_link")
            text += f"{idx}. <code>{chat_id}</code>\n🔗 {invite or 'Havola yoq'}\n\n"
            buttons.append([
                InlineKeyboardButton(text=f"🔄 {idx}-havolani yangilash", callback_data=f"ch_upd_{chat_id}"),
                InlineKeyboardButton(text=f"🗑 {idx}-o'chirish", callback_data=f"ch_del_{chat_id}"),
            ])

    if len(channels) < 7:
        buttons.append([InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="ch_add")])

    buttons.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_main")])

    try:
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    except Exception:
        await callback.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data == "ch_add")
async def cb_ch_add(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_channel_input)
    text = (
        "➕ <b>Kanal qo'shish</b>\n\n"
        "1. Ochiq kanal bo'lsa: username yoki havolasini yuboring (masalan: <code>@kanal</code> yoki <code>https://t.me/kanal</code>)\n"
        "2. Yopiq kanal bo'lsa: kanaldan biror postni bu yerga <b>forward</b> (uzatib) yuboring.\n\n"
        "<i>Eslatma: Bot kanalda administrator bo'lishi shart!</i>"
    )
    await callback.message.edit_text(text, reply_markup=get_cancel_keyboard("admin_channels"))
    await callback.answer()


@router.message(AdminStates.waiting_channel_input)
async def process_channel_input(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return

    chat_id = None
    if message.forward_from_chat:
        chat_id = message.forward_from_chat.id
    elif message.text:
        text = message.text.strip()
        if text.startswith("-100") and text[1:].replace("-", "").isdigit():
            chat_id = int(text)
        else:
            username = text
            if "t.me/" in username:
                username = username.split("t.me/")[-1].replace("+", "").replace("/", "").strip()
            if not username.startswith("@") and not username.startswith("-"):
                username = f"@{username}"
            try:
                chat = await message.bot.get_chat(username)
                chat_id = chat.id
            except Exception as e:
                logging.exception("get_chat error: %s", e)
                await message.answer(
                    "❌ Kanal topilmadi. Bot kanalda admin ekanligiga ishonch hosil qiling va qayta yuboring:",
                    reply_markup=get_cancel_keyboard("admin_channels"),
                )
                return

    if not chat_id:
        await message.answer(
            "❌ Kanal aniqlanmadi. Iltimos kanal linki/username'ini yuboring yoki post forward qiling:",
            reply_markup=get_cancel_keyboard("admin_channels"),
        )
        return

    await state.update_data(target_chat_id=chat_id)
    # Check if bot can auto-create invite link
    auto_link = None
    try:
        inv = await message.bot.create_chat_invite_link(
            chat_id=chat_id,
            name=f"sub_{int(time.time())}",
            creates_join_request=True,
        )
        auto_link = inv.invite_link
    except Exception:
        pass

    if auto_link:
        await db.add_channel(chat_id, auto_link)
        await state.clear()
        await message.answer(
            f"✅ Kanal muvaffaqiyatli qo'shildi!\nID: <code>{chat_id}</code>\nHavola: {auto_link}",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="📢 Kanallarga qaytish", callback_data="admin_channels")]]
            ),
        )
    else:
        await state.set_state(AdminStates.waiting_channel_invite)
        await message.answer(
            f"Kanal ID aniqlandi: <code>{chat_id}</code>\n\n"
            "Endi ushbu kanal uchun kirish so'rovi yoqilgan taklif havolasini yuboring (masalan: <code>https://t.me/+...</code>):",
            reply_markup=get_cancel_keyboard("admin_channels"),
        )


@router.message(AdminStates.waiting_channel_invite)
async def process_channel_invite(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    link = message.text.strip() if message.text else ""
    if not (link.startswith("https://t.me/+") or link.startswith("https://t.me/joinchat/") or "t.me/" in link):
        await message.answer(
            "Iltimos to'g'ri taklif havolasini yuboring (https://t.me/+...):",
            reply_markup=get_cancel_keyboard("admin_channels"),
        )
        return

    data = await state.get_data()
    chat_id = data.get("target_chat_id")
    await db.add_channel(chat_id, link)
    await state.clear()
    await message.answer(
        f"✅ Kanal muvaffaqiyatli saqlandi!\nID: <code>{chat_id}</code>\nHavola: {link}",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📢 Kanallarga qaytish", callback_data="admin_channels")]]
        ),
    )


@router.callback_query(F.data.startswith("ch_upd_"))
async def cb_ch_update_link(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    chat_id = int(callback.data.replace("ch_upd_", ""))
    await state.update_data(target_chat_id=chat_id)
    await state.set_state(AdminStates.waiting_channel_update_link)
    await callback.message.edit_text(
        f"Kanal (<code>{chat_id}</code>) uchun yangi taklif havolasini yuboring (https://t.me/+...):",
        reply_markup=get_cancel_keyboard("admin_channels"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_channel_update_link)
async def process_channel_update_link(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    link = message.text.strip() if message.text else ""
    if "t.me/" not in link:
        await message.answer(
            "Iltimos to'g'ri havola yuboring:",
            reply_markup=get_cancel_keyboard("admin_channels"),
        )
        return

    data = await state.get_data()
    chat_id = data.get("target_chat_id")
    if hasattr(db, "update_channel_link"):
        await db.update_channel_link(chat_id, link)
    else:
        await db.add_channel(chat_id, link)

    await state.clear()
    await message.answer(
        f"✅ Kanal havolasi yangilandi!\nID: <code>{chat_id}</code>\nYangi havola: {link}",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📢 Kanallarga qaytish", callback_data="admin_channels")]]
        ),
    )


@router.callback_query(F.data.startswith("ch_del_"))
async def cb_ch_del(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    chat_id = int(callback.data.replace("ch_del_", ""))
    await db.delete_channel(chat_id)
    await callback.answer("Kanal o'chirildi!", show_alert=True)
    await cb_admin_channels(callback, state)


# ===================== MOVIES MANAGEMENT =====================


@router.callback_query(F.data == "admin_movies")
async def cb_admin_movies(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.clear()
    buttons = [
        [InlineKeyboardButton(text="➕ Kino kodi qo'shish", callback_data="mv_add")],
        [InlineKeyboardButton(text="✏️ Kino kodini tahrirlash", callback_data="mv_edit")],
        [InlineKeyboardButton(text="📋 Kinolar ro'yxati / O'chirish", callback_data="mv_list_0")],
        [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_main")],
    ]
    text = "🎬 <b>Kinolarni boshqarish bo'limi:</b>"
    try:
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    except Exception:
        await callback.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data == "mv_add")
async def cb_mv_add(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_movie_code)
    await callback.message.edit_text(
        "➕ <b>Yangi kino qo'shish</b>\n\nKino uchun kod kiriting (masalan: <code>101</code>):",
        reply_markup=get_cancel_keyboard("admin_movies"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_movie_code)
async def process_movie_code(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    code = message.text.strip()
    if not code:
        await message.answer("Iltimos kod kiriting:")
        return

    existing = await db.get_movie(code)
    if existing:
        await message.answer(
            f"⚠️ <b>{code}</b> kodli kino allaqachon mavjud! Boshqa kod kiriting yoki tahrirlash bo'limidan foydalaning:",
            reply_markup=get_cancel_keyboard("admin_movies"),
        )
        return

    await state.update_data(new_movie_code=code)
    await state.set_state(AdminStates.waiting_movie_media)
    await message.answer(
        f"Kino kodi: <b>{code}</b>\n\nEndi kinoning o'zini (video, fayl yoki rasm) ixtiyoriy izohi (caption) bilan yuboring:",
        reply_markup=get_cancel_keyboard("admin_movies"),
    )


@router.message(AdminStates.waiting_movie_media)
async def process_movie_media(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return

    # Forward or copy to STORAGE_CHAT_ID if configured, else use message.message_id
    data = await state.get_data()
    code = data.get("new_movie_code")

    saved_msg_id = message.message_id
    if STORAGE_CHAT_ID:
        try:
            copied = await message.copy_to(chat_id=STORAGE_CHAT_ID)
            saved_msg_id = copied.message_id
        except Exception as e:
            logging.exception("Failed to copy movie to STORAGE_CHAT_ID: %s", e)

    await db.add_movie(code, saved_msg_id)
    await state.clear()
    await message.answer(
        f"✅ <b>Kino saqlandi!</b>\nKod: <code>{code}</code>\nMessage ID: <code>{saved_msg_id}</code>",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🎬 Kinolarga qaytish", callback_data="admin_movies")]]
        ),
    )


@router.callback_query(F.data.startswith("mv_list_"))
async def cb_mv_list(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.clear()
    page = int(callback.data.replace("mv_list_", ""))
    movies = await db.list_movies(limit=100)
    per_page = 8
    total_pages = max(1, (len(movies) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))

    current_slice = movies[page * per_page : (page + 1) * per_page]
    buttons = []
    text = f"📋 <b>Saqlangan kinolar ro'yxati</b> ({page + 1}/{total_pages}):\n\n"

    if not movies:
        text += "<i>Hozircha kinolar yo'q.</i>"
    else:
        for m in current_slice:
            code = m["code"]
            text += f"▫️ Kod: <code>{code}</code> (ID: {m['message_id']})\n"
            buttons.append([
                InlineKeyboardButton(text=f"✏️ {code}", callback_data=f"mv_edit_code_{code}"),
                InlineKeyboardButton(text=f"🗑 {code} ni o'chirish", callback_data=f"mv_del_{code}_{page}"),
            ])

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"mv_list_{page - 1}"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"mv_list_{page + 1}"))
    if nav:
        buttons.append(nav)

    buttons.append([InlineKeyboardButton(text="⬅️ Kinolar menyusi", callback_data="admin_movies")])

    try:
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    except Exception:
        await callback.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data.startswith("mv_del_"))
async def cb_mv_del(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    parts = callback.data.split("_")
    code = parts[2]
    page = int(parts[3]) if len(parts) > 3 else 0
    await db.delete_movie(code)
    await callback.answer(f"Kino {code} o'chirildi!", show_alert=True)
    callback.data = f"mv_list_{page}"
    await cb_mv_list(callback, state)


@router.callback_query(F.data == "mv_edit")
async def cb_mv_edit(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_edit_old_code)
    await callback.message.edit_text(
        "✏️ <b>Kino tahrirlash</b>\n\nTahrirlamoqchi bo'lgan kino kodini yuboring:",
        reply_markup=get_cancel_keyboard("admin_movies"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_edit_old_code)
async def process_edit_old_code(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    code = message.text.strip()
    movie = await db.get_movie(code)
    if not movie:
        await message.answer(
            f"❌ <code>{code}</code> kodli kino topilmadi. Qayta kod yuboring:",
            reply_markup=get_cancel_keyboard("admin_movies"),
        )
        return

    await state.update_data(edit_movie_code=code)
    buttons = [
        [InlineKeyboardButton(text="🔢 Kod raqamini o'zgartirish", callback_data="ed_code_num")],
        [InlineKeyboardButton(text="🎞 Media/Faylni almashtirish", callback_data="ed_code_media")],
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_movies")],
    ]
    await message.answer(
        f"Kino topildi: <code>{code}</code>\n\nNimasini o'zgartirmoqchisiz?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(F.data.startswith("mv_edit_code_"))
async def cb_direct_edit_code(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    code = callback.data.replace("mv_edit_code_", "")
    await state.update_data(edit_movie_code=code)
    buttons = [
        [InlineKeyboardButton(text="🔢 Kod raqamini o'zgartirish", callback_data="ed_code_num")],
        [InlineKeyboardButton(text="🎞 Media/Faylni almashtirish", callback_data="ed_code_media")],
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_movies")],
    ]
    await callback.message.edit_text(
        f"Kino: <code>{code}</code>\n\nNimasini o'zgartirmoqchisiz?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data == "ed_code_num")
async def cb_ed_code_num(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_edit_new_code)
    await callback.message.edit_text(
        "Yangi kod raqamini kiriting:",
        reply_markup=get_cancel_keyboard("admin_movies"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_edit_new_code)
async def process_edit_new_code(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    new_code = message.text.strip()
    data = await state.get_data()
    old_code = data.get("edit_movie_code")

    existing = await db.get_movie(new_code)
    if existing and new_code != old_code:
        await message.answer(
            f"⚠️ <code>{new_code}</code> kod allaqachon band. Boshqa kod kiriting:",
            reply_markup=get_cancel_keyboard("admin_movies"),
        )
        return

    await db.update_movie_code(old_code, new_code)
    await state.clear()
    await message.answer(
        f"✅ Kod muvaffaqiyatli o'zgartirildi: <code>{old_code}</code> ➡️ <code>{new_code}</code>",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🎬 Kinolarga qaytish", callback_data="admin_movies")]]
        ),
    )


@router.callback_query(F.data == "ed_code_media")
async def cb_ed_code_media(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_edit_new_media)
    await callback.message.edit_text(
        "Yangi media (video, rasm yoki hujjat) yuboring:",
        reply_markup=get_cancel_keyboard("admin_movies"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_edit_new_media)
async def process_edit_new_media(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    data = await state.get_data()
    code = data.get("edit_movie_code")

    saved_msg_id = message.message_id
    if STORAGE_CHAT_ID:
        try:
            copied = await message.copy_to(chat_id=STORAGE_CHAT_ID)
            saved_msg_id = copied.message_id
        except Exception as e:
            logging.exception("Failed to copy media to STORAGE_CHAT_ID: %s", e)

    await db.add_movie(code, saved_msg_id)
    await state.clear()
    await message.answer(
        f"✅ <code>{code}</code> kodining mediasi yangilandi!\nYangi Message ID: <code>{saved_msg_id}</code>",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🎬 Kinolarga qaytish", callback_data="admin_movies")]]
        ),
    )


@router.callback_query(F.data == "admin_clean_reqs")
async def cb_admin_clean_reqs(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    await callback.answer("Tozalash boshlandi...", show_alert=False)
    if hasattr(db, "list_join_requests"):
        requests = await db.list_join_requests()
    else:
        requests = []

    cleaned = 0
    for uid, cid in requests:
        try:
            member = await callback.bot.get_chat_member(chat_id=cid, user_id=uid)
            if member.status in ("left", "kicked"):
                if hasattr(db, "remove_join_request"):
                    await db.remove_join_request(uid, cid)
                    cleaned += 1
        except Exception:
            pass

    await callback.message.answer(f"🧹 Tozalash yakunlandi: {cleaned} ta so'rov tozalandi.")


# ===================== ADMINS MANAGEMENT =====================


@router.callback_query(F.data == "admin_users")
async def cb_admin_users(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.clear()
    db_admins = await db.list_admins()
    all_admin_ids = sorted(list(set(ADMIN_IDS + db_admins)))

    text = "👥 <b>Adminlar ro'yxati:</b>\n\n"
    buttons = []
    for idx, aid in enumerate(all_admin_ids, start=1):
        is_super = aid in ADMIN_IDS
        role = "⭐ Asosiy Super-admin" if is_super else "👤 Admin"
        text += f"{idx}. <code>{aid}</code> ({role})\n"
        if not is_super:
            buttons.append([
                InlineKeyboardButton(text=f"🗑 {aid} ni o'chirish", callback_data=f"adm_del_{aid}")
            ])

    buttons.append([InlineKeyboardButton(text="➕ Admin qo'shish", callback_data="adm_add")])
    buttons.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_main")])

    try:
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    except Exception:
        await callback.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data == "adm_add")
async def cb_adm_add(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_add_admin)
    await callback.message.edit_text(
        "➕ <b>Yangi admin qo'shish</b>\n\n"
        "Foydalanuvchining Telegram ID raqamini yuboring yoki undan kelgan biror xabarni bu yerga <b>forward</b> qiling:",
        reply_markup=get_cancel_keyboard("admin_users"),
    )
    await callback.answer()


@router.message(AdminStates.waiting_add_admin)
async def process_add_admin(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return

    target_id = None
    if message.forward_from:
        target_id = message.forward_from.id
    elif message.text:
        txt = message.text.strip()
        if txt.isdigit():
            target_id = int(txt)

    if not target_id:
        await message.answer(
            "❌ Foydalanuvchi ID raqami aniqlanmadi. Iltimos raqamli ID yuboring yoki xabarni forward qiling:",
            reply_markup=get_cancel_keyboard("admin_users"),
        )
        return

    if target_id in ADMIN_IDS:
        await message.answer(
            f"ℹ️ <code>{target_id}</code> allaqachon asosiy super-admin hisoblanadi.",
            reply_markup=get_cancel_keyboard("admin_users"),
        )
        return

    await db.add_admin(target_id)
    await state.clear()
    await message.answer(
        f"✅ <b>Admin muvaffaqiyatli qo'shildi!</b>\nTelegram ID: <code>{target_id}</code>\nUnga to'liq admin huquqlari berildi.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="👥 Adminlar ro'yxati", callback_data="admin_users")]]
        ),
    )


@router.callback_query(F.data.startswith("adm_del_"))
async def cb_adm_del(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    target_id = int(callback.data.replace("adm_del_", ""))

    # Protect primary super-admins
    if target_id in ADMIN_IDS:
        await callback.answer("Asosiy super-adminni o'chirib bo'lmaydi!", show_alert=True)
        return

    await db.remove_admin(target_id)
    await callback.answer(f"Admin ({target_id}) huquqlari olib tashlandi!", show_alert=True)
    await cb_admin_users(callback, state)


# ===================== BROADCAST =====================


@router.callback_query(F.data == "admin_broadcast")
async def cb_admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await state.set_state(AdminStates.waiting_broadcast_message)
    try:
        await callback.message.edit_text(
            texts.BROADCAST_PROMPT_TEXT,
            reply_markup=get_cancel_keyboard("admin_main"),
        )
    except Exception:
        await callback.message.answer(
            texts.BROADCAST_PROMPT_TEXT,
            reply_markup=get_cancel_keyboard("admin_main"),
        )
    await callback.answer()


@router.message(AdminStates.waiting_broadcast_message)
async def process_broadcast_message(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return

    if not (message.text or message.photo or message.video):
        await message.answer(
            texts.BROADCAST_UNSUPPORTED_TEXT,
            reply_markup=get_cancel_keyboard("admin_main"),
        )
        return

    users = await db.get_all_users()
    if not users:
        await state.clear()
        await message.answer(
            texts.BROADCAST_NO_USERS_TEXT,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_main")]]
            ),
        )
        return

    await state.update_data(
        broadcast_chat_id=message.chat.id,
        broadcast_message_id=message.message_id,
    )
    await state.set_state(AdminStates.waiting_broadcast_confirm)

    confirm_markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts.BROADCAST_CONFIRM_BTN, callback_data="broadcast_confirm"),
                InlineKeyboardButton(text=texts.BROADCAST_CANCEL_BTN, callback_data="admin_main"),
            ]
        ]
    )
    await message.answer(
        texts.BROADCAST_CONFIRM_TEXT.format(count=len(users)),
        reply_markup=confirm_markup,
    )


@router.callback_query(AdminStates.waiting_broadcast_confirm, F.data == "broadcast_confirm")
async def cb_broadcast_confirm(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return

    data = await state.get_data()
    broadcast_chat_id = data.get("broadcast_chat_id")
    broadcast_message_id = data.get("broadcast_message_id")
    await state.clear()

    if not broadcast_chat_id or not broadcast_message_id:
        await callback.answer(texts.ERROR_ALERT_TEXT, show_alert=True)
        return

    try:
        await callback.message.edit_text(texts.BROADCAST_STARTED_TEXT)
    except Exception:
        pass
    await callback.answer()

    users = await db.get_all_users()
    sent = 0
    failed = 0
    for uid in users:
        try:
            await callback.bot.copy_message(
                chat_id=uid,
                from_chat_id=broadcast_chat_id,
                message_id=broadcast_message_id,
            )
            sent += 1
        except Exception as e:
            logging.warning("Broadcast failed for user %s: %s", uid, e)
            failed += 1
        await asyncio.sleep(0.05)

    back_markup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_main")]]
    )
    try:
        await callback.message.edit_text(
            texts.BROADCAST_DONE_TEXT.format(sent=sent, failed=failed),
            reply_markup=back_markup,
        )
    except Exception:
        await callback.message.answer(
            texts.BROADCAST_DONE_TEXT.format(sent=sent, failed=failed),
            reply_markup=back_markup,
        )
