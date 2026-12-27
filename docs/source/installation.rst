Установка
=========

Conclave может быть установлен несколькими способами, в завимости от ваших целей.
Если вы хотите просто установить Conclave и пользоваться им, :ref:`используйте установщик <install_via_installer>`.
Если вы хотите участвовать в разработке или написать свой плагин, используйте :ref:`Git <install_via_git>`.


.. _install_via_installer:

С помощью установщика
---------------------

Установщик позволит вам установить Conclave как на локальный компьютер, так и на удалённый через SSH.

1. `Скачайте установщик. <https://github.com/conclaveapp/installer>`_
2. Следуйте инструкциям из установщика.


.. _install_via_git:

С помощью Git
-------------

1. Установите `Git <https://git-scm.com/>`_.
2. Установите `UV <https://docs.astral.sh/uv/getting-started/installation/>`_.
3. Склонируйте репозиторий `Conclave <https://github.com/conclaveapp/conclave>`_:

.. code-block:: console

    $ git clone https://github.com/conclaveapp/conclave
    $ cd conclave

4. Создайте виртуальное окружение и установите зависимости

.. code-block:: console

    $ uv venv --activate
    $ uv sync

.. note::

    Если ваша цель - участие в разработке Conclave, вам так же может понадобится установить
    дополнительные зависимости: для приведения кода к общему стилю, для тестов и т.д.
    Для этого используйте флаг ``--group``:

    * ``uv sync --group dev`` - для установки линтеров и форматтеров, и т.д.;
    * ``uv sync --group docs`` - для установки Sphinx и дополнений к нему;
    * ``uv sync --group tests`` - для установки завимистей для тестирования;

    Вы можете комбинировать группы:

    * ``uv sync --group dev --group tests`` - для установки зависимостей из групп ``dev`` и ``tests``;
    * ``uv sync --all-extras`` - для установки абсолютно всех зависимостей.
