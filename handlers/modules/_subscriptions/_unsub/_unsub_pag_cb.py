from typing import Final

from aiogram import Router
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram_i18n import I18nContext

from handlers.modules._subscriptions._unsub.callbacks import (
    PaginationUSubsArtistsCallback,
    UnSubCallback,
)
from helpers.get_page_content import get_page_content
from helpers.get_ytm_links import get_browse_link
from localization import L10N
from schemas.states import TypedState

router = Router()


@router.callback_query(PaginationUSubsArtistsCallback.filter())
async def process_pagination(
    callback: CallbackQuery,
    callback_data: PaginationUSubsArtistsCallback,
    state: FSMContext,
    i18n: I18nContext,
):
    S: Final = TypedState(state)
    data = await S.get_data()
    subs = data.get("usubs_artists", [])

    if not subs or not len(subs):
        return await callback.answer(
            i18n.get(L10N["shared"].too_old_result), show_alert=True
        )

    target_page = callback_data.page

    content, _nav_markup, _drop_builder, start_idx = get_page_content(
        subs, page=target_page, pag_cb_type=PaginationUSubsArtistsCallback, max=0
    )

    builder = InlineKeyboardBuilder()

    text = f"{i18n.get(L10N['subs'].sub_results_title_pag, num=target_page + 1)}\n\n"
    for idx, artist in enumerate(content, start=start_idx + 1):
        title = artist["name"]
        text += (
            f'#{idx}. <a href="{get_browse_link(artist["browse_id"])}">{title}</a>\n'
        )
        builder.button(
            text=f"🔔{idx}",
            callback_data=UnSubCallback(author_id=artist["browse_id"]),
        )

    builder.attach(_nav_markup).attach(_drop_builder).adjust(3, repeat=True)

    message = callback.message
    if message and isinstance(message, Message):
        await message.edit_text(
            text=text, reply_markup=builder.as_markup(), parse_mode=ParseMode.HTML
        )

    await callback.answer()
