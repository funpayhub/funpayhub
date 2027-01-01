.. _architecture_app:

Приложение, компоненты и расширения
===================================

Приложение
----------

*Conclave* имеет простую, но при этом гибкую архитектуру. Всё начинается с приложения.
Приложение - это экземпляр класса :class:`~conclave.platform.app.app.App`.

Само приложение не умеет ни работать с Telegram, ни выдавать товары на торговых площадках, этим занимаются :ref:`компоненты <architecture_components>`.
Приложение управляет ими и их расширениями: регистрирует, настраивает, запускает и останавливает.

Кроме того, в приложении хранятся общие объекты, которые используют компоненты и плагины.
Краткий список того, что вы будете использовать чаще всего:

.. list-table::
   :header-rows: 1
   :widths: 30 25 45

   * - Атрибут
     - Ключ в контексте
     - Описание
   * - :attr:`app.components <conclave.platform.app.App.components>`
     - —
     - Зарегистрированные компоненты по их именам
   * - :attr:`app.properties <conclave.platform.app.App.properties>`
     - ``properties``
     - Настройки приложения
   * - :attr:`app.app_context <conclave.platform.app.App.app_context>`
     - ``app_context``
     - :ref:`Контекст приложения <app_context>`
   * - :attr:`app.translator <conclave.platform.app.App.translator>`
     - ``translator``, ``tr``
     - Переводчик
   * - :attr:`app.goods_manager <conclave.platform.app.App.goods_manager>`
     - ``goods_manager``
     - Менеджер источников товаров
   * - :attr:`app.expressions_manager <conclave.platform.app.App.expressions_manager>`
     - ``expressions_manager``
     - Менеджер выражений
   * - :attr:`app.environment <conclave.platform.app.App.environment>`
     - ``app_env``
     - Параметры окружения приложения
   * - :attr:`app.router <conclave.platform.app.App.router>`
     - —
     - Главный роутер событий приложения
   * - :attr:`app.plugin_manager <conclave.platform.app.App.plugin_manager>`
     - ``plugins_manager``
     - Менеджер плагинов

Само приложение доступно в :ref:`контексте <app_context>` по ключ ``app``.
Полный список доступных атрибутов вы можете посмотреть в разделе :class:`~conclave.platform.app.app.App`.


.. _architecture_components:

Компоненты
----------

Компонент - это самостоятельная часть приложения, которая отвечает за одну большую задачу.
На данный момент в *Conclave* есть два стандартных компонента:

* | ``app-telegram_component`` - Telegram-бот, через который пользователь управляет приложением;
  | Экземпляр :class:`~conclave.app.components.telegram_component.component.TelegramComponent`.
  | В контексте доступен под ключом ``telegram_component``.

* | ``app-funpay_component`` - FunPay бот: выдача заказов, авто-ответы на сообщения и т.д.
  | Экземпляр :class:`~conclave.app.components.funpay_component.component.FunPayComponent`.
  | В контексте доступен под ключом ``funpay_component``.


Получить компонент можно по его имени:

.. code-block:: python

    lazy from conclave.app.components.funpay_component import FunPayComponent
    lazy from conclave.platform.app import App

    def some_function(app: App) -> None:
        funpay_component: FunPayComponent = app.components['app-funpay_component']

или же из параметров :ref:`контекстных функций <context_functions>`:

.. code-block:: python

    from aiogram import Router
    from aiogram.types import Message
    lazy from conclave.app.components.funpay_component import FunPayComponent

    router = Router()

    @router.message()
    async def on_message(event: Message, funpay_component: FunPayComponent):
        print(funpay_component.offers_raiser.running)

Для создания собственного компонента необходимо наследоваться от класса :class:`~conclave.platform.app.app_component.AppComponent`:

.. code-block:: python

    import asyncio

    from conclave.platform.app.app_component import AppComponent


    class MyComponent(AppComponent):
        def __init__(self) -> None:
            self._stop_signal = asyncio.Event()

        @property
        def component_name(self) -> str:
            return 'my-plugin:my-component'

        async def setup(self, app) -> None:
            app.app_context.provide(self.component_name, 'my_plugin_component', self)

        async def run(self) -> None:
            self._stop_signal.clear()
            print('Компонент запущен!')
            await self._stop_signal.wait()

        def stop(self) -> None:
            self._stop_signal.set()

* ``component_name`` - уникальное имя компонента. Единственное, что обязательно нужно реализовать;
* ``setup`` - подготовка к запуску. Обычно здесь компонент добавляет свои объекты в контекст;
* ``run`` - основная работа. Метод выполняется, пока компонент запущен;
* ``stop`` - просьба остановиться. После неё ``run`` должен завершиться.

Лучший способ добавить свой компонент - зарегистрировать его в ``pre_setup()`` вашего плагина:

.. code-block:: python

    async def pre_setup(self) -> None:
        self.app.add_component(MyComponent()):