# AGENTS.md

Rules for AI agents that work in this repository. The key words **MUST**, **SHOULD** and **MAY** have
their RFC 2119 meanings.

## Naming

### Identifiers

These rules apply to every unique name: IDs, i18n string keys and any other type of identifier.
You **MUST** follow all of them, except in the cases listed in [Exceptions](#exceptions).

1. Logical sections **MUST** be separated by `-`.
   Example: `app-properties-name`.
2. Words inside one section **MUST** be separated by `_`.
   Example: `app-telegram_component-properties-appearance-name`.
3. Sections **MUST** go from general to specific and follow this pattern:

   `{source}-{owner}-{feature}-{block}-...-{what exactly}`

   - `{source}`: where the identifier comes from. It is always the first section:
     - the app (*Conclave*) or the platform: `app`;
     - a plugin: the plugin name or its package name. It **MUST** be identical in every identifier of that
       plugin, including its extensions.
   - `{owner}` (optional): the component name, followed by the extension name as a separate section if the
     identifier belongs to an extension of that component. If the identifier belongs to the whole app and not
     to a component, there is no owner, and `{feature}` comes right after `{source}`: `app-properties-name`.
   - `{feature}` (optional): the feature of the owner or of the whole app, for example `properties` or
     `plugins`. If the identifier belongs to the component or extension itself and not to one of its features,
     skip this part: `app-funpay_component-logs-setting_up_handlers`.
   - `{block}`: a logical block inside the feature. Use as many nested blocks as the code really has, each one
     inside the previous one, or none. A block gets its own section only if it contains something else.
     Otherwise, its words **MUST** be joined with `_` into one section.
   - `{what exactly}`: the exact thing that the identifier names, for example `name`, `description` or
     `error`. It is always the last section.
4. In identifiers of log messages, `logs` **MUST** be the second to last section, right before the message
   name:

   `{source}-{owner}-{feature}-{block}-...-logs-{message}`
5. Every identifier **MUST** fully match the regular expression `[a-z][a-z-_]*`.

Examples (`*` is the rest of the identifier):

| Identifier | Sections |
|---|---|
| `app-properties-name` | No owner, feature `properties` |
| `app-telegram_component-properties-bot-token-name` | Owner `telegram_component`, feature `properties`, blocks `bot` and `token` |
| `app-funpay_component-telegram_extension-properties-*` | Owner `funpay_component` with its extension `telegram_extension`, feature `properties` |
| `some_plugin-some_component-telegram_extension-*` | Source `some_plugin`, owner `some_component` with its extension `telegram_extension` |
| `app-plugins-logs-loaded` | No owner, feature `plugins`, log message `loaded` |
| `app-funpay_component-auto_delivery-logs-goods_sent` | Owner `funpay_component`, feature `auto_delivery`, log message `goods_sent` |
| `app-funpay_component-logs-setting_up_handlers` | Owner `funpay_component`, no feature, log message `setting_up_handlers` |

#### Exceptions

You **MAY** break the [identifier rules](#identifiers) only in these cases:

1. **The identifier has a size limit.** For example, a callback identifier whose callback must not be
   hashed or compressed, so the callback has to fit in 64 characters. Such an identifier **MAY** break all
   the rules and even be 1 character long. Before you use it, you **MUST** check it for every possible name
   collision.
2. **The developer said otherwise.** Follow the developer's instruction.
3. **The identifier already has another convention.** If the language, a library, an external service or a
   common standard defines the name or its format, follow that convention instead.
4. **The identifier is a `node_id` of a property.** None of the identifier rules apply to it, because its place
   in the properties tree already gives the context.

### i18n strings

1. You **MUST** use the shortcut `i` instead of `I18nString`. Import it with
   `from conclave.platform.i18n import i`.
2. You **MUST** pass its arguments positionally, not by keyword. The order is `key`, `fallback`, `kwargs`.

```python
# Correct
i('app-telegram_component-properties-appearance-name', 'Appearance')

# Wrong
I18nString(key='app-telegram_component-properties-appearance-name', fallback='Appearance')
```
