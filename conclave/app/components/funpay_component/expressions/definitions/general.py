from __future__ import annotations

from typing import Any
from pathlib import Path
from contextlib import suppress

from conclave.platform.expressions.docs import ArgDocs, UsageExample, ExpressionDocs
from conclave.platform.expressions.traits import TraitsContainer
from conclave.platform.expressions.manager import ExpressionsManager
from conclave.platform.expressions.definition import expression

lazy from conclave.app.components import FunPayComponent
lazy from conclave.app.components.funpay_component.images_storage import ImagesStorage

from ..traits import FunPayTrait
from ..fragments import FunPayImageFragment


_mgr = ExpressionsManager({})


@_mgr.register(
    call_key='image',
    category=('app-expressions-categories-attachments',),
    situations=['app-funpay_component-expressions-situations-event'],
)
@expression(
    FunPayTrait,
    docs=ExpressionDocs(
        name='Изображение',
        overview=(
            'Добавляет в сообщение изображение. Это может быть изображение, которое уже '
            'загружено на FunPay, или файл с компьютера, на котором запущен Conclave.'
        ),
        args_docs={
            'image': ArgDocs(
                name='Изображение',
                key='image',
                overview=(
                    'ID изображения на FunPay или полный путь до файла. '
                    'Папки в пути разделяйте знаком «/». '
                    'Если файла по этому пути нет, выражение не сработает.'
                ),
                possible_values='ID изображения или путь до файла',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}(123456789)',
                description='Результат: изображение с ID 123456789.',
            ),
            UsageExample(
                example='${expression_call_key}("C:/images/thanks.png")',
                description=(
                    'Результат: изображение из файла thanks.png.\n'
                    'Файл каждый раз заново загружается на FunPay.'
                ),
            ),
            UsageExample(
                example='Спасибо за заказ! ${expression_call_key}("C:/images/thanks.png")',
                description=(
                    'Результат: текст «Спасибо за заказ!» и изображение из файла thanks.png.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}($random_choice(123456789, 987654321))',
                description=(
                    'Результат: изображение с ID 987654321.\n'
                    'Одно из двух изображений каждый раз выбирается случайно.'
                ),
            ),
        ],
    ),
)
async def funpay_image(
    _: TraitsContainer,
    image: int | str,
    funpay_component: FunPayComponent,
    funpay_images_storage: ImagesStorage,
) -> FunPayImageFragment:
    if isinstance(image, int):
        return FunPayImageFragment(image)

    if funpay_component.bot.userid == -1:
        raise ValueError(
            'Не удалось выгрузить изображение на сервера FunPay: компонент запущен как анонимный.',
        )

    if not isinstance(image, str):
        raise ValueError(
            'Аргумент `image` должен быть целым числом (ID изображения на серверах FunPay) '
            'или строкой (путь до изображения).',
        )

    path = Path(image)
    if not path.is_file():
        raise ValueError(f'Файл {path} не найден.')

    stored_id = await funpay_images_storage.get_image_id_by_path(funpay_component.bot.userid, path)
    if stored_id is not None:
        return FunPayImageFragment(stored_id)

    try:
        result = await funpay_component.bot.upload_chat_image(str(path))

        with suppress(Exception):
            await funpay_images_storage.add_image_by_path(
                funpay_component.bot.userid,
                path,
                result,
            )
    except Exception as exc:
        raise Exception('Произошла ошибка при выгрузке изображения на сервера FunPay.') from exc

    return FunPayImageFragment(result)


@_mgr.register(call_key='my_funpay', category=('app-expressions-categories-profile_info',))
@expression(
    docs=ExpressionDocs(
        name='Мой аккаунт FunPay',
        overview=(
            'Показывает имя пользователя или ID вашего аккаунта FunPay. '
            'Если аккаунт не подключён к Conclave, выражение не сработает.'
        ),
        args_docs={
            'mode': ArgDocs(
                name='Что показать',
                key='mode',
                overview='Какие данные аккаунта показать.',
                possible_values={
                    'username': 'Имя пользователя',
                    'id': 'ID аккаунта',
                },
                default='username',
            ),
        },
        usage_examples=[
            UsageExample(
                example='${expression_call_key}',
                description='Результат: «BestSeller».\nЗависит от вашего имени на FunPay.',
            ),
            UsageExample(
                example='Спасибо за заказ! С уважением, ${expression_call_key}(username)',
                description=(
                    'Результат: «Спасибо за заказ! С уважением, BestSeller».\n'
                    'Зависит от вашего имени на FunPay.'
                ),
            ),
            UsageExample(
                example='${expression_call_key}(id)',
                description='Результат: «1234567».\nЗависит от ID вашего аккаунта.',
            ),
            UsageExample(
                example='Все мои товары: https://funpay.com/users/${expression_call_key}(id)/',
                description=(
                    'Результат: «Все мои товары: https://funpay.com/users/1234567/».\n'
                    'Из ID получается ссылка на ваш профиль.'
                ),
            ),
        ],
    ),
)
async def my_funpay(
    _: TraitsContainer,
    mode: Any = 'username',
    *,
    funpay_component: FunPayComponent,
) -> str:
    bot = funpay_component.bot
    if bot.anonymous or not bot.initialized:
        raise ValueError('Аккаунт FunPay не подключён.')

    if mode == 'username':
        return str(bot.username)
    if mode == 'id':
        return str(bot.userid)
    raise ValueError(f'Неизвестный режим: {mode!r}. Доступные режимы: username, id.')
