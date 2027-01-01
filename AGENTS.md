# AGENTS.md

Rules for AI agents that work in this repository. The key words **MUST**, **SHOULD** and **MAY** have
their RFC 2119 meanings.

## Naming

### Identifiers

These rules apply to every unique name: IDs, i18n string keys and any other type of identifier.
You **MUST** follow all of them, except in the cases listed in [Exceptions](#exceptions).

1. Logical sections **MUST** be separated by `-`.
   Example: `app-properties-appearance-name`.
2. Words inside one section **MUST** be separated by `_`.
   Example: `app-properties-telegram_component-appearance-name`.
3. The first section **MUST** say where the identifier comes from:
   - the app (*Conclave*) or the platform: `app`;
   - a plugin: the plugin name or its package name. It **MUST** be identical in every identifier of that
     plugin, including its extensions.
4. The first section **SHOULD** be followed by a section that names the part the identifier belongs to:
   - for a component, it **MUST** be the component name, for example `telegram_component`;
   - for a global feature, it **MUST** be the feature name, for example `goods_manager`.
5. If the identifier belongs to an extension of a component, the third section **MUST** be the extension
   name. Example: `some_plugin-some_component-telegram_extension-*`, where `*` is the rest of the
   identifier.
6. Every identifier **MUST** fully match the regular expression `[a-z][a-z-_]*`.

#### Exceptions

You **MAY** break the [identifier rules](#identifiers) only in these cases:

1. **The identifier has a size limit.** For example, a callback identifier whose callback must not be
   hashed or compressed, so the callback has to fit in 64 characters. Such an identifier **MAY** break all
   the rules and even be 1 character long. Before you use it, you **MUST** check it for every possible name
   collision.
2. **The developer said otherwise.** Follow the developer's instruction.

### i18n strings

1. You **MUST** use the shortcut `i` instead of `I18nString`. Import it with
   `from conclave.platform.i18n import i`.
2. You **MUST** pass its arguments positionally, not by keyword. The order is `key`, `fallback`, `kwargs`.

```python
# Correct
i('app-properties-telegram_component-appearance-name', 'Appearance')

# Wrong
I18nString(key='app-properties-telegram_component-appearance-name', fallback='Appearance')
```
