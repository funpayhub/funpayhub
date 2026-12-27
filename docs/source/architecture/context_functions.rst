.. _context_functions:

Контекстные функции
===================

**Контекстная функция** - это функция, аргументы которой *Conclave* подставляет сам.
Он смотрит на имя параметра и ищет его в контексте приложения / события, после чего
подставляет значение из контекста при вызове этой функции.

**Контекст** - это, по сути, обычный словарь: ключ - это имя, а значение - объект, который *Conclave* передаст
в параметр с таким же именем.

.. code-block:: python

    @router.on_new_sale(name='my-plugin:new_sale')
    async def on_new_sale(event: NewSale, goods_manager: GoodsSourcesManager) -> None:
        ...

Здесь *Conclave* видит параметры ``event`` и ``goods_manager``, находит в контексте значения с этими именами
и передаёт их в функцию. Указывайте только те параметры, которые вам нужны. Их порядок не важен,
кроме случаев, описанных в разделе :ref:`context_functions_first_parameter`.

Контекстными функциями являются:

* обработчики событий (хэндлеры);
* фильтры;
* функции, которые создают или изменяют меню;
* функции, которые выполняют выражения;
* и т.д.

Если функция является контекстной, об этом всегда будет сказано в документации.

.. warning::

    *Conclave* смотрит только на **имя** параметра. Аннотация типа нужна вам и вашему редактору кода,
    на подстановку значений она не влияет.


.. _context_functions_first_parameter:

Позиционные параметры
---------------------

Некоторые функции получают первые аргументы **по позиции**, а не по имени. Такие параметры всегда должны стоять
в начале и назвать их можно как угодно.

Такими функциями являются, например:

* хэндлеры и фильтры *aiogram*: в качестве первого аргумента им всегда прокидывается само событие;
* фабрики Telegram меню: в качестве первого аргумента всегда получают ``MenuBuildContxt``;
* модификаторы меню: в качестве первого аргумента всегда получают ``MenuBuildContext``, а вторым - ``MenuBuildingState``.

.. code-block:: python

    from aiogram import Router
    from conclave.platform.telegram.ui import UIManager


    router = Router()

    @router.message(Command('sales'))
    async def show_sales(m: Message, telegram_ui_manager: UIManager) -> None:
        ...

В данном примере мы рассматриваем хэндлер *aiogram*. В качестве первого аргумента *aiogram* всегда прокидывает
само событие, в нашем случае - ``m: Message``. Тут имя параметра неважно.
Далее мы пишем ``telegram_ui_manager: UIManager`` - это значение уже будет искаться в контексте и подставляться приложением.


Откуда берутся значения
-----------------------

* **Общий контекст приложения** - это глобальный контекст. В него свои ключи добавляют само приложение, компоненты, расширения компонентов.
  Ключи из этого контекста доступны в любой контекстной функции.

* **Контекст события** - данные, которые есть только у этого события. Например, FunPay событие ``on_new_message`` добавляет в контекст
  объект ``funpaybotengine.types.Message`` под ключом ``message``.

* **Фильтры.** Если фильтр вернёт словарь, его значения станут доступны обработчику:

.. code-block:: python

    from funpaybotengine.dispatching import NewMessage
    from funpaybotengine import Router

    router = Router()

    async def has_order_id(event: NewMessage) -> bool | dict[str, str]:
        order_id = event.message.meta.order_id
        return {'order_id': order_id} if order_id else False


    @router.on_new_message(has_order_id, name='my-plugin:order_message')
    async def on_order_message(event: NewMessage, order_id: str) -> None:
        ...

Самые часто-используемые значения из глобального контекста приложения:

.. list-table::
   :header-rows: 1

   * - Имя
     - Что это
   * - ``app``
     - приложение
   * - ``app_context``
     - глобальный контекст приложения
   * - ``properties``
     - настройки приложения
   * - ``translator``
     - переводчик
   * - ``goods_manager``
     - менеджер источников товаров
   * - ``expressions_manager``
     - менеджер выражения
   * - ``telegram_component``, ``telegram_bot``
     - Telegram компонент и его бот (*aiogram* бот)
   * - ``telegram_ui_manager``
     - менеджер Telegram UI
   * - ``telegram_properties``
     - настройки Telegram компонента
   * - ``funpay_component``, ``funpay_bot``
     - FunPay компонент и его бот (*funpaybotengine* бот)
   * - ``funpay_properties``
     - настройки FunPay компонента


Свои значения
-------------

Вы можете добавлять свои значения в контекст. Для этого используйте ``app.app_context.provide``.

.. code-block:: python

    from conclave.platform.app import App

    def some_function(app: App) -> None:
        app.app_context.provide('some_function', 'some_storage', SomeStorage())

Первый аргументом сообщается кто добавил значение в контекст. Это может быть название плагина или название компонента.
На данный момент эта информация никак не используется, но в будущем появится функционал.

Вторым аргументом передается ключ, по которому значение будет доступно в контекстных функциях.
Третьим аргументом передается само значение.

После этого ``some_storage`` можно указать в параметрах любой контекстной функции, в том числе в другом плагине.

.. note::

    Имя должно быть уникальным: если оно уже занято, ``provide`` выбросит исключение.
    Чтобы избежать коллизии имен, указывайте название плагина или компонента в начале имени, например:

    * ``my_plugin_storage``;
    * ``telegram_properties``;
    * ``funpay_greetings_cache``;


Если значения нет
-----------------

Если *Conclave* не найдёт значение, вызов функции завершится ошибкой. Проверьте, нет ли опечатки в имени параметра.

Если значение необязательное, укажите значение по умолчанию:

.. code-block:: python

    async def on_new_sale(event: NewSale, other_plugin_storage: Storage | None = None) -> None:
        ...