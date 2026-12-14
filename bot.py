import asyncio
import logging
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

import ai_helper
import db
from docx_generator import create_mustaqil_ish

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or "0")

router = Router()


class MustaqilIshForm(StatesGroup):
    yunalish_nomi = State()
    guruhi = State()
    talaba_ismi = State()
    fan_nomi = State()
    uqituvchi = State()
    mavzu_nomi = State()


class ContactAdminForm(StatesGroup):
    waiting_message = State()


class AdminAddChannelForm(StatesGroup):
    chat_id = State()
    title = State()
    invite_link = State()
    reward = State()


class AdminGiveCreditsForm(StatesGroup):
    user_id = State()
    amount = State()


class AdminBroadcastForm(StatesGroup):
    text = State()


def main_menu(user_id: int) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="📄 Mustaqil ish yaratish")],
        [KeyboardButton(text="💎 Generatsiya olish"), KeyboardButton(text="👤 Mening hisobim")],
        [KeyboardButton(text="📞 Admin bilan bog'lanish")],
    ]
    if user_id == ADMIN_ID and ADMIN_ID != 0:
        buttons.append([KeyboardButton(text="🛠 Admin panel")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Kanal/Guruh qo'shish", callback_data="admin:add_channel")],
            [InlineKeyboardButton(text="📋 Kanallar ro'yxati", callback_data="admin:list_channels")],
            [InlineKeyboardButton(text="🎁 Foydalanuvchiga generatsiya berish", callback_data="admin:give_credits")],
            [InlineKeyboardButton(text="📢 Hammaga xabar yuborish", callback_data="admin:broadcast")],
            [InlineKeyboardButton(text="📊 Statistika", callback_data="admin:stats")],
        ]
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    args = message.text.split(maxsplit=1)
    referred_by = None
    if len(args) > 1 and args[1].isdigit():
        referred_by = int(args[1])

    is_new, rewarded_referrer = db.register_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        referred_by=referred_by,
    )

    if rewarded_referrer:
        try:
            await bot.send_message(
                rewarded_referrer,
                "🎉 Tabriklaymiz! Sizning referal havolangiz orqali 2 ta yangi foydalanuvchi "
                "qo'shildi va sizga +1 ta generatsiya imkoniyati berildi!",
            )
        except Exception:
            pass

    user = db.get_user(message.from_user.id)
    greeting = (
        f"Assalomu alaykum, {message.from_user.full_name}!\n"
        f"Sizga botdan foydalanish uchun {user['credits']} ta generatsiya imkoniyati berilgan.\n\n"
        "Kerakli bo'limni tanlang yoki AI bilan suhbatlashish uchun istalgan savol yozing."
    )
    if not is_new:
        greeting = (
            f"Xush kelibsiz, {message.from_user.full_name}!\n"
            f"Sizda {user['credits']} ta generatsiya imkoniyati mavjud."
        )

    await message.answer(greeting, reply_markup=main_menu(message.from_user.id))


@router.message(F.text == "👤 Mening hisobim")
async def my_account(message: Message) -> None:
    user = db.get_user(message.from_user.id)
    if not user:
        db.register_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
        user = db.get_user(message.from_user.id)
    await message.answer(
        f"👤 <b>Sizning hisobingiz</b>\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"💎 Generatsiya imkoniyati: <b>{user['credits']}</b>\n"
        f"👥 Taklif qilgan do'stlaringiz: <b>{user['referral_count']}</b>",
        parse_mode="HTML",
    )


@router.message(F.text == "💎 Generatsiya olish")
async def earn_credits(message: Message, bot: Bot) -> None:
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={message.from_user.id}"
    channels = db.list_channels()

    text = (
        "💎 <b>Generatsiya imkoniyatini oshirish usullari:</b>\n\n"
        "<b>A-usul: Referal yig'ish</b>\n"
        f"Quyidagi havolani do'stlaringizga yuboring. Har <b>2 ta</b> yangi foydalanuvchi uchun "
        f"<b>+1 ta</b> generatsiya beriladi:\n"
        f"<code>{ref_link}</code>\n\n"
        "<b>B-usul: Kanal/Guruhlarga a'zo bo'lish</b>\n"
    )

    kb_rows = []
    if channels:
        for ch in channels:
            text += f"• {ch['title']} (+{ch['reward']} generatsiya)\n"
            kb_rows.append([InlineKeyboardButton(text=f"📢 {ch['title']}", url=ch["invite_link"])])
        kb_rows.append([InlineKeyboardButton(text="✅ A'zolikni tekshirish", callback_data="check_channels")])
    else:
        text += "Hozircha faol kanallar yo'q.\n"

    text += "\n<b>C-usul: Admin bilan bog'lanish</b>\nPastdagi '📞 Admin bilan bog'lanish' tugmasi orqali adminga yozing."

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows) if kb_rows else None,
    )


@router.callback_query(F.data == "check_channels")
async def check_channels_cb(callback: CallbackQuery, bot: Bot) -> None:
    channels = db.list_channels()
    if not channels:
        await callback.answer("Kanallar mavjud emas.", show_alert=True)
        return

    total_awarded = 0
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch["chat_id"], callback.from_user.id)
            if member.status in {
                ChatMemberStatus.MEMBER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.CREATOR,
            }:
                if db.claim_channel(callback.from_user.id, ch["id"], ch["reward"]):
                    total_awarded += ch["reward"]
        except Exception:
            continue

    if total_awarded > 0:
        await callback.message.answer(
            f"🎉 Tabriklaymiz! Sizga <b>+{total_awarded}</b> ta generatsiya imkoniyati qo'shildi!",
            parse_mode="HTML",
        )
        await callback.answer("Tekshirildi!")
    else:
        await callback.answer(
            "Yangi a'zo bo'lingan kanallar topilmadi yoki mukofot allaqachon olingan.",
            show_alert=True,
        )


# --- C-usul: Admin bilan bog'lanish ---
@router.message(F.text == "📞 Admin bilan bog'lanish")
async def contact_admin_start(message: Message, state: FSMContext) -> None:
    await state.set_state(ContactAdminForm.waiting_message)
    await message.answer("Adminga yubormoqchi bo'lgan xabaringizni yozing (bekor qilish uchun /cancel):")


@router.message(Command("cancel"))
async def cancel_state(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Amal bekor qilindi.", reply_markup=main_menu(message.from_user.id))


@router.message(ContactAdminForm.waiting_message)
async def contact_admin_send(message: Message, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    if ADMIN_ID == 0:
        await message.answer("Admin ID sozlanmagan.")
        return

    username = f"@{message.from_user.username}" if message.from_user.username else "yo'q"
    admin_text = (
        f"📩 <b>Yangi xabar!</b>\n"
        f"👤 Foydalanuvchi: {message.from_user.full_name} ({username})\n"
        f"🆔 ID: <code>{message.from_user.id}</code>\n\n"
        f"💬 Xabar:\n{message.text}"
    )
    await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")
    await message.answer("✅ Xabaringiz adminga yuborildi!", reply_markup=main_menu(message.from_user.id))


# --- Mustaqil ish yaratish ---
@router.message(F.text == "📄 Mustaqil ish yaratish")
async def mustaqil_ish_start(message: Message, state: FSMContext) -> None:
    user = db.get_user(message.from_user.id)
    if not user or user["credits"] <= 0:
        await message.answer(
            "❌ Sizda generatsiya imkoniyati qolmagan.\n"
            "💎 'Generatsiya olish' bo'limi orqali yangi imkoniyatlar oling!"
        )
        return

    await state.set_state(MustaqilIshForm.yunalish_nomi)
    await message.answer("1/6. Ta'lim yo'nalishi nomini kiriting (masalan: Dasturiy injiniring):")


@router.message(MustaqilIshForm.yunalish_nomi)
async def step_yunalish(message: Message, state: FSMContext) -> None:
    await state.update_data(yunalish_nomi=message.text.strip())
    await state.set_state(MustaqilIshForm.guruhi)
    await message.answer("2/6. Guruhingizni kiriting (masalan: DI-21):")


@router.message(MustaqilIshForm.guruhi)
async def step_guruh(message: Message, state: FSMContext) -> None:
    await state.update_data(guruhi=message.text.strip())
    await state.set_state(MustaqilIshForm.talaba_ismi)
    await message.answer("3/6. Talabaning to'liq ismini kiriting:")


@router.message(MustaqilIshForm.talaba_ismi)
async def step_talaba(message: Message, state: FSMContext) -> None:
    await state.update_data(talaba_ismi=message.text.strip())
    await state.set_state(MustaqilIshForm.fan_nomi)
    await message.answer("4/6. Fan nomini kiriting:")


@router.message(MustaqilIshForm.fan_nomi)
async def step_fan(message: Message, state: FSMContext) -> None:
    await state.update_data(fan_nomi=message.text.strip())
    await state.set_state(MustaqilIshForm.uqituvchi)
    await message.answer("5/6. Qabul qiluvchi o'qituvchi ismini kiriting:")


@router.message(MustaqilIshForm.uqituvchi)
async def step_uqituvchi(message: Message, state: FSMContext) -> None:
    await state.update_data(uqituvchi=message.text.strip())
    await state.set_state(MustaqilIshForm.mavzu_nomi)
    await message.answer("6/6. Mustaqil ish mavzusini kiriting:")


@router.message(MustaqilIshForm.mavzu_nomi)
async def step_mavzu(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    mavzu_nomi = message.text.strip()

    if not db.use_credit(message.from_user.id):
        await message.answer("❌ Generatsiya imkoniyati yetarli emas.")
        return

    wait_msg = await message.answer("⏳ Mustaqil ish matni AI yordamida tayyorlanmoqda, kuting...")
    try:
        matn = await ai_helper.generate_mustaqil_ish_text(data["fan_nomi"], mavzu_nomi)
        file_path = create_mustaqil_ish(
            yunalish_nomi=data["yunalish_nomi"],
            guruhi=data["guruhi"],
            talaba_ismi=data["talaba_ismi"],
            fan_nomi=data["fan_nomi"],
            uqituvchi=data["uqituvchi"],
            mavzu_nomi=mavzu_nomi,
            matn=matn,
        )
        await message.answer_document(
            FSInputFile(file_path),
            caption=f"✅ Mustaqil ishingiz tayyor!\nMavzu: {mavzu_nomi}",
        )
        Path(file_path).unlink(missing_ok=True)
    except Exception as e:
        db.add_credits(message.from_user.id, 1)
        await message.answer(f"❌ Xatolik yuz berdi (generatsiya qaytarildi): {e}")
    finally:
        await wait_msg.delete()


# --- Admin Panel ---
@router.message(F.text == "🛠 Admin panel")
@router.message(Command("admin"))
async def open_admin_panel(message: Message) -> None:
    if message.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        await message.answer("⛔ Sizda admin huquqi yo'q.")
        return
    await message.answer("🛠 <b>Admin panel</b>", parse_mode="HTML", reply_markup=admin_menu())


@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    stats = db.get_stats()
    await callback.message.answer(
        f"📊 <b>Statistika</b>\n👥 Foydalanuvchilar: <b>{stats['users']}</b>\n📢 Kanallar: <b>{stats['channels']}</b>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:add_channel")
async def admin_add_channel_start(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(AdminAddChannelForm.chat_id)
    await callback.message.answer("Kanal/guruh @username yoki ID sini kiriting (masalan: @mychannel):")
    await callback.answer()


@router.message(AdminAddChannelForm.chat_id)
async def admin_add_channel_id(message: Message, state: FSMContext) -> None:
    await state.update_data(chat_id=message.text.strip())
    await state.set_state(AdminAddChannelForm.title)
    await message.answer("Kanal/guruh nomini kiriting:")


@router.message(AdminAddChannelForm.title)
async def admin_add_channel_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminAddChannelForm.invite_link)
    await message.answer("Kanal/guruh havolasini (link) kiriting:")


@router.message(AdminAddChannelForm.invite_link)
async def admin_add_channel_link(message: Message, state: FSMContext) -> None:
    await state.update_data(invite_link=message.text.strip())
    await state.set_state(AdminAddChannelForm.reward)
    await message.answer("A'zo bo'lganlik uchun beriladigan generatsiya sonini kiriting (butun son):")


@router.message(AdminAddChannelForm.reward)
async def admin_add_channel_reward(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, butun son kiriting:")
        return
    data = await state.get_data()
    await state.clear()
    db.add_channel(data["chat_id"], data["title"], data["invite_link"], int(message.text.strip()))
    await message.answer("✅ Kanal muvaffaqiyatli qo'shildi!")


@router.callback_query(F.data == "admin:list_channels")
async def admin_list_channels(callback: CallbackQuery) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    channels = db.list_channels()
    if not channels:
        await callback.message.answer("Kanallar ro'yxati bo'sh.")
        await callback.answer()
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"🗑 {ch['title']} (+{ch['reward']})", callback_data=f"admin:del_ch:{ch['id']}")]
            for ch in channels
        ]
    )
    await callback.message.answer("O'chirish uchun kanalni tanlang:", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("admin:del_ch:"))
async def admin_delete_channel(callback: CallbackQuery) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    ch_id = int(callback.data.split(":")[-1])
    db.delete_channel(ch_id)
    await callback.message.answer("✅ Kanal o'chirildi.")
    await callback.answer()


@router.callback_query(F.data == "admin:give_credits")
async def admin_give_credits_start(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(AdminGiveCreditsForm.user_id)
    await callback.message.answer("Foydalanuvchi ID sini kiriting:")
    await callback.answer()


@router.message(AdminGiveCreditsForm.user_id)
async def admin_give_credits_uid(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, to'g'ri raqamli ID kiriting:")
        return
    await state.update_data(user_id=int(message.text.strip()))
    await state.set_state(AdminGiveCreditsForm.amount)
    await message.answer("Qo'shiladigan generatsiya sonini kiriting:")


@router.message(AdminGiveCreditsForm.amount)
async def admin_give_credits_amount(message: Message, state: FSMContext, bot: Bot) -> None:
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, butun son kiriting:")
        return
    data = await state.get_data()
    await state.clear()
    amount = int(message.text.strip())
    uid = data["user_id"]
    if db.add_credits(uid, amount):
        await message.answer(f"✅ Foydalanuvchi {uid} ga +{amount} generatsiya qo'shildi.")
        try:
            await bot.send_message(uid, f"🎁 Admin tomonidan sizga +{amount} ta generatsiya imkoniyati berildi!")
        except Exception:
            pass
    else:
        await message.answer("❌ Bunday foydalanuvchi bazada topilmadi.")


@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_start(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        return
    await state.set_state(AdminBroadcastForm.text)
    await callback.message.answer("Barcha foydalanuvchilarga yuboriladigan xabar matnini kiriting:")
    await callback.answer()


@router.message(AdminBroadcastForm.text)
async def admin_broadcast_send(message: Message, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    user_ids = db.get_all_user_ids()
    sent, failed = 0, 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, message.text)
            sent += 1
        except Exception:
            failed += 1
    await message.answer(f"📢 Xabar yuborildi!\n✅ Yetkazildi: {sent}\n❌ Xato: {failed}")


# --- General AI Chat fallback ---
@router.message()
async def general_ai_chat(message: Message) -> None:
    if not message.text:
        return
    reply = await ai_helper.chat_with_ai(message.text)
    await message.answer(reply)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN .env faylida topilmadi!")
    db.init_db()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
