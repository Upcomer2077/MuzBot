from typing import Final

from aiogram import Router
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram_i18n import I18nContext

from bot.bot import bot
from config import CATALOG_COOLDOWN_SECS, CATALOG_PER_LIMIT, PAGINATION_ITEMS_PER_PAGE
from handlers.modules._catalog.callbacks import (
    CatalogCallback,
    PaginationSingles2Callback,
    ShowSinglePlaylistContentCallback,
)
from helpers.get_page_content import get_page_content
from helpers.get_ytm_links import get_browse_link
from interfaces.idatabase import IDataBase
from interfaces.ilimiter import IActionLimiter
from interfaces.ilogger import ILogger
from interfaces.imusictools import IMusicTools
from localization import L10N
from schemas.states import TypedState

router = Router()


@router.callback_query(CatalogCallback.filter())
async def get_singles_list(
    callback: CallbackQuery,
    state: FSMContext,
    callback_data: CatalogCallback,
    i18n: I18nContext,
    logger: ILogger,
    DM: IDataBase,
    AL: IActionLimiter,
    MT: IMusicTools,
):
    await callback.answer()
    USER_ID = callback.from_user.id
    if not AL.is_catalog_action_allowed(USER_ID):
        return await bot.send_message(
            USER_ID,
            i18n.get(
                L10N["catalog"].cat_action_limit_rate,
                limit_count=CATALOG_PER_LIMIT,
                limit_secs=CATALOG_COOLDOWN_SECS,
            ),
        )

    S: Final = TypedState(state)
    ANSWER = await bot.send_message(
        callback.from_user.id, i18n.get(L10N["catalog"].cat_searching_generic)
    )
    AUTHOR_ID = callback_data.author_id
    releases = await DM.performers.get_artist_singles(AUTHOR_ID)
    logger.debug(
        f"Found info about artist {AUTHOR_ID} singles: {len(releases) if releases else None}"
    )
    if not releases:
        res = await MT.extract_artist_discography(AUTHOR_ID, top_only=False)
        if not res:
            logger.error(
                f"Cannot extract performer {AUTHOR_ID} releases on catalog/stage/2"
            )
            return await ANSWER.edit_text(i18n.get(L10N["catalog"].cat_error_failed))
        await DM.performers.set_performer_releases_v2(AUTHOR_ID, info=res)

        if not res["singles"] or not len(res["singles"]):
            logger.debug(f"Performer {res['name']} has no singles")
            return await ANSWER.edit_text(
                i18n.get(L10N["catalog"].cat_pl_has_no_singles)
            )

        releases = await DM.performers.get_artist_singles(AUTHOR_ID)
        logger.debug(
            f"2 Found info about artist {AUTHOR_ID} singles: {len(releases) if releases else None}"
        )
        if not releases:
            logger.error(
                f"Cannot set performer {AUTHOR_ID} releases on catalog/stage/2"
            )
            return await ANSWER.edit_text(i18n.get(L10N["catalog"].cat_error_failed))

    singles = releases

    if not singles:
        return await ANSWER.edit_text(i18n.get(L10N["catalog"].cat_no_releases))

    content, _nav_markup, _drop_builder, start_idx = get_page_content(
        singles, page=0, pag_cb_type=PaginationSingles2Callback
    )

    builder = InlineKeyboardBuilder()

    text = i18n.get(L10N["catalog"].cat_releases_title) + "\n"
    for idx, album in enumerate(content, start=start_idx + 1):
        title = album.playlist.title
        text += f'#{idx}. <a href="{get_browse_link(album.browse_id)}">{title}</a>\n'
        builder.button(
            text=f"🎶{idx}",
            callback_data=ShowSinglePlaylistContentCallback(
                playlist_id=album.playlist.playlist_id
            ),
        )

    if len(singles) > PAGINATION_ITEMS_PER_PAGE:
        builder.attach(_nav_markup)
        await S.update_data(
            {
                "singles_pack": {
                    "entities": [
                        {
                            "browse_id": d.browse_id,
                            "playlist_id": d.playlist.playlist_id,
                            "title": d.playlist.title,
                        }
                        for d in singles
                    ]
                }
            }
        )

    builder.attach(_drop_builder).adjust(3, repeat=True)

    return await ANSWER.edit_text(
        text, reply_markup=builder.as_markup(), parse_mode=ParseMode.HTML
    )
