.. _architecture_app:

Приложение и компоненты
=======================

Приложение
----------

*Conclave* имеет простую, но при этом гибкую архитектуру. Всё начинается с приложения.
Приложение - это экземпляр класса ``conclave.platform.app.App``.

Само приложение не умеет ни работать с Telegram, ни выдавать товары на торговых площадках, этим занимаются :ref:`компоненты <architecture_components>`.
Приложение управляет ими и их расширениями: регистрирует, настраивает, запускает и останавливает.

Кроме того, в приложении хранится всё общее, чем могут пользоваться компоненты и плагины:

* ``app.components`` - зарегистрированные компоненты;
* ``app.properties`` - настройки приложения;
* ``app.app_context`` - контекст: общие объекты, доступные по имени в хэндлерах компонентов;
* ``app.goods_manager`` - менеджер источников товаров;
* ``app.expressions_manager`` - менеджер выражений;
* ``app.translator`` - переводчик;
* ``app.plugin_manager`` - менеджер плагинов.

.. autoclass:: conclave.platform.app::App
   :members:


Компоненты
----------

Компонент - это самостоятельная часть приложения, которая отвечает за одну большую задачу.
На данный момент в *Conclave* есть два стандартных компонента:

* ``app:telegram`` - Telegram-бот, через который пользователь управляет приложением;
  Экземпляр ``conclave.app.components.telegram_component:TelegramComponent``.
  В контексте доступен под ключом ``telegram_component``.

* ``app:funpay`` - FunPay бот: выдача заказов, авто-ответы на сообщения и т.д.
  Экземпляр ``conclave.app.components.funpay_component:FunPayComponent``.
  В контексте доступен под ключом ``funpay_component``.


Получить компонент можно по его имени:

.. code-block:: python

    lazy from conclave.app.components.funpay_component import FunPayComponent
    lazy from conclave.platform.app import App

    def some_function(app: App) -> None:
        funpay_component: FunPayComponent = app.components['app:funpay']

или же из параметров контекстных функций:

.. code-block:: python

    from aiogram import Router
    from aiogram.types import Message
    lazy from conclave.app.components.funpay_component import FunPayComponent

    router = Router()

    @router.message()
    async def on_message(event: Message, funpay_component: FunPayComponent):
        print(funpay_component.offers_raiser.running)

Компонент - это класс, который наследуется от ``AppComponent``:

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

Чтобы добавить свой компонент, зарегистрируйте его в ``pre_setup`` плагина:

.. code-block:: python

    async def pre_setup(self) -> None:
        self.app.add_component(MyComponent())


Расширения компонентов
----------------------

Расширение добавляет новые возможности в уже существующий компонент.
Например, с помощью расширения плагин добавляет в Telegram-бота свои меню, команды и обработчики:

.. code-block:: python

    async def pre_setup(self) -> None:
        self.app.add_component_extension(
            'hubplatform.telegram',
            TelegramComponentExtension(ui=[registry], routers=[router]),
        )

Каждый компонент сам решает, какие расширения он принимает. Подробнее об этом - на страницах компонентов.

.. note::

    Если компонента с указанным именем нет, *Conclave* пропустит расширение без ошибки.


Жизненный цикл
--------------

При запуске *Conclave*:

1. загружает плагины и вызывает их ``pre_setup``;
2. вызывает ``setup`` каждого компонента;
3. устанавливает расширения компонентов;
4. закрывает контекст: добавить в него новые значения больше нельзя;
5. вызывает ``post_setup`` плагинов;
6. запускает ``run`` всех компонентов одновременно.

Если один из компонентов завершится с ошибкой, остальные продолжат работать, а ошибка появится в логах.

При остановке *Conclave* вызывает ``stop`` каждого компонента и ждёт до 30 секунд.
Компоненты, которые не успели завершиться, отменяются принудительно.