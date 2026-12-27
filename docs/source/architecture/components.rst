.. _architecture_components:

Компоненты
==========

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
        self.app.add_component(MyComponent()):