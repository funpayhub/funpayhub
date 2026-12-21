fp_component-logs-setting_up_component = Загруза компонента...
fp_component-logs-setting_up_properties = Устанавливаю параметры...
fp_component-logs-loading_greetings_cache = Загружаю кэш приветствий...
fp_component-logs-setting_up_context = Заполняю контекст...
fp_component-logs-setting_up_handlers = Интегрирую хэндлеры...
fp_component-logs-setting_up_expressions = Декларирую выражения...
fp_component-logs-setting_up_telegram = Расшираю Telegram модуль...
fp_component-logs-checking_golden_key = Проверяю golden_key...
fp_component-logs-error_while_checking_golden_key = Произошла ошибка при проверке golden key.
fp_component-logs-invalid_golden_key = Не удалось авторизировать на FunPay: неверный golden key.
fp_component-logs-fp_auth_succeeded = Успешно автроизировался на FunPay!
fp_component-logs-fp_auth_userid = ID пользователя: %d
fp_component-logs-fp_auth_username = Имя пользователя: %s
fp_component-logs-locale = Язык: %s
fp_component-logs-cant_start_component_not_ready = FunPay компонент не готов к запуску.
fp_component-logs-bot_not_ready = FunPay бот не готов к запуску.
fp_component-logs-bot_stopped_with_error = FunPay бот остановился с ошибкой.

fp_component-logs-session-429_paused = FunPay ответил на %s кодом 429 (слишком частые запросы). Приостанавливаю такие запросы на %.1f сек.
fp_component-logs-session-429_gave_up = FunPay ответил на %s кодом 429 (слишком частые запросы) %d раз подряд. Больше не повторяю.

fp_component-logs-offers_raiser-started = Подниматор предложений запущен.
fp_component-logs-offers_raiser-stopped = Подниматор предложений остановлен.
fp_component-logs-offers_raiser-429 = Не удалось поднять предложения категории %s: слишком частые запросы. Ожидаю %d сек.
fp_component-logs-offers_raiser-loop_started = Цикл поднятия предложений категории %s запущен.
fp_component-logs-offers_raiser-loop_stopped = Цикл поднятия предложения категории %s остановлен.
fp_component-logs-offers_raiser-unable_to_raise-unauthorized = Не удалось поднять предложения категории %s: аккаунт не авторизирован.
fp_component-logs-offers_raiser-unable_to_raise-server_error = Не удалось поднять предложения категории %s: ошибка на стороне FunPay.
fp_component-logs-offers_raiser-unable_to_raise-unexpected_error = Произошла непредвиденная ошибка при попытке поднять предложения категории %s.
fp_component-logs-offers_raiser-raised = Предложения категории %s подняты! Следущая попытка через %d сек.
fp_component-logs-offers_raiser-unable_to_raise-wait = Не удалось поднять предложения категории %s: необходимо подождать %d сек.

fp_component-on_sale_confirmation-detected = Проверяю, возможно ли отправить сообщение пользователю %s в ответ на подтверждение заказа %s (%s).
fp_component-on_sale_confirmation-override_disabled = Нашел настройки ответа на подтверждение заказа для лота %s, но в них отключен ответ. Сообщение не отправлено.
fp_component-on_sale_confirmation-override_found = Нашел настройки ответа на подтверждение заказа для лота %s.
fp_component-on_sale_confirmation-using_default = Не нашел отдельные настройки, которые бы подошли к лоту %s. Использую настройки по умолчанию.
fp_component-on_sale_confirmation-disabled = Не нашел отдельные настройки, которые бы подошли к лоту %s, а настройки по умолчанию отключены. Сообщение не отправлено.
fp_component-on_sale_confirmation-done = Сообщение в ответ на подтверждение заказа отправлено.

fp_component-auto_delivery-no_rule = Не нашел правило автовыдачи для заказа %s (%s). Товар не выдан.
fp_component-auto_delivery-disabled = Правило автовыдачи %s для заказа %s отключено. Товар не выдан.
fp_component-auto_delivery-unable_to_get_goods = Не удалось взять %d шт. товара из источника %s для заказа %s.
fp_component-auto_delivery-unable_to_deliver = Не удалось выдать товар по заказу %s.
fp_component-auto_delivery-done = Товар по заказу %s выдан (%d шт. из источника %s).
fp_component-auto_delivery-unable_to_return_goods = Не удалось вернуть товары заказа %s в источник %s: %s
