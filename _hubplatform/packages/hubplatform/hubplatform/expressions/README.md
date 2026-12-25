# Expressions

## Purpose
Expressions allow embedding evaluated values in string literals.

## Syntax
### General
- An expression is written as `$` followed by its name and, optionally, arguments list: `$expression`, `$expression()`.

### Expression names
- An expression name must immediately follow `$`, with no whitespaces in between.
  `$ expression` is an expression without name, followed by text ` expression`, and an expression
  without a name is a syntax error.
- An expression name must contain only ASCII letters, digits and `_` (`[a-zA-Z0-9_]+`). 
  A name may start with any allowed character, including a digit or _.
  A name made only of digits is also valid: $5 is the expression named 5.
- An expression name ends at the first character that is not allowed in it (i.e., not in `[a-zA-Z0-9_]`). 
  That character is not part of the expression and is not a syntax error:
  `Hello, $username!` is the `$username` expression followed by the text `!`.

### Expression arguments
- Expressions can accept arguments enclosed in parentheses `()`:
  `$expression(1, 123.321, "some_string", flag=true)`.
  Arguments must be separated by a comma (`,`). 
  Trailing commas are not allowed. The Arguments list can be empty.
- The opening `(` of the argument list must immediately follow the expression name, with no whitespaces in between.
  `$expression (1)` is an expression with name `expression` followed by text ` (1)`.
- `$expression` and `$expression()` are equivalent. 
- An empty argument list lets you put text immediately after an expression when that text would otherwise be parsed as part of the expression name:
  - `Your balance is $balanceusd` looks for an expression named `balanceusd`.
  - `Your balance is $balance()usd` calls the expression `balance` and puts `usd` immediately after its result.
- Arguments can be positional or keyword (`name=value`):
  - A keyword argument name can be any valid Python identifier (`str.isidentifier()`) except a Python
    keyword (`keyword.iskeyword()`: `class`, `if`, `None`, ...). Unlike expression names, it may contain
    non-ASCII letters, and it cannot start with a digit.
  - A keyword argument name is normalized to Unicode NFKC before it is checked, the same way Python
    normalizes identifiers in source code, and the expression receives the normalized name. For example,
    `ℌ=1` is passed as `H=1`, and the fullwidth `ｉｆ=1` becomes `if`, which is a keyword and a syntax
    error. Normalization is applied before the keyword and duplicate checks.
  - A keyword argument value can be of any supported type, including another expression call.
  - Positional arguments must come before keyword arguments, and a keyword name
    must not be repeated. Names are compared after normalization: `ℌ=1, H=2` is a duplicate.
- Inside an argument list, whitespace between values and separators / brackets is allowed and is not part of the values:
  `$expression( a , b )` is the same as `$expression(a,b)`. Whitespace inside an unquoted
  string is kept: `$expression(hello world)` receives `hello world`. To keep leading or
  trailing whitespace, enclose the string in double quotes: `" a "`.
- An expression can be passed as an argument to another expression.
  In this case, the result of the passed expression is not converted to a string,
  but is passed directly to the receiving expression.
- The result of an expression is inserted into the text as-is and is never parsed again:
  a `$` in the result is neither an expression nor an escape.

### Escaping
- A literal `$` in text must always be escaped as `$$`: `Price: $$5` is rendered as `Price: $5`.
- The single `$` is never treated as literal text. A `$` that is neither part of `$$` nor followed
  by a valid expression name is a syntax error. For example, `$ `, `$!` and a trailing `$` are
  errors. `$5` is not an error in the syntax: it is a call of the expression named `5`, so a literal
  `$5` must be written as `$$5`.
- `$$` is processed first, from left to right:
  - `$$name` is rendered as `$name`;
  - `$$$name` is rendered as `$` followed by the value of the `$name` expression.
- Escaping applies only to the text of a string. Inside quoted string arguments `$` has no
  special meaning and is passed as-is: `$expression("cost: $5")` receives the string `cost: $5`.

### Argument types
Expressions can accept values of any type, including values returned by other expressions.
However, the syntax for passing arguments directly is defined only for the following types:

- **Integers**: an optional leading `-` followed by digits, without leading zeros (`-?(0|[1-9][0-9]*)`), e.g., `0`, `123`, `-5`.

- **Floats**
  - an optional leading `-`, an integer part without leading zeros, and a fractional part,
    an exponent, or both. The fractional part is a decimal point (`.`) followed by at least one digit.
    The exponent is `e` or `E`, an optional sign (`+` or `-`) and at least one digit. 
  - Regexp: (`-?(0|[1-9][0-9]*)(\.[0-9]+([eE][+-]?[0-9]+)?|[eE][+-]?[0-9]+)`). 
  - Examples: `123.321`, `-0.5`, `10.0`, `1e5`, `1.5E3`, `1e+16`, `1e-07`. 
  - Any other numeric-looking value is a string, not a number: for example 
    `007`, `01e5`, `1.`, `.5`, `1.e5`, `.5e1`, `1e`, `1e+`, `+1`, are all strings.
    
- **Booleans**: `true` or `false`, case-sensitive.

- **Null**: `null`, case-sensitive.

- **Strings**
  - Strings can be written without quotes if they contain no characters from the set
    `[](){}:=,$\"`. 
  - Whitespace inside an unquoted string is allowed and kept, but leading and
    trailing whitespace is ignored: `$expression( two words )` receives `two words`. 
  - Strings that contain characters from the set above, are empty, or have leading or
    trailing whitespace must be enclosed in double quotes (`"`). 
  - A quoted string follows JSON string syntax. A backslash starts an escape sequence, and only
    these are valid: `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t` and `\uXXXX`. Any other
    backslash sequence is a syntax error, so a literal backslash must be doubled: `"C:\\path"`.
    Raw control characters (U+0000 to U+001F, including a newline and a tab) are allowed inside
    quotes and are kept as-is; `\n`, `\t` and so on are equivalent. Escape sequences are not processed
    in unquoted strings, where a backslash is simply not allowed. 
  - If an unquoted value (with its leading and trailing whitespace removed) matches the syntax of
    another supported type, it is interpreted as that type.
    For example, `123` is interpreted as an integer, not a string. To represent it as a string, write `"123"`.
    The same applies to `true`, `false` and `null`.
    Examples: `some_string`, `"quoted string"`.

- **Sequences**
  - Sequences are written using square brackets `[]`. An empty sequence `[]` is allowed. 
  - A sequence can contain values of any supported type, including nested sequences, mappings and
    expression calls. 
    Expression calls inside a sequence are evaluated, and their results become items of the sequence. 
  - Values must be separated by commas. Trailing commas are not allowed. 
  - Example: `[123, "123", [nested, list], [[true, false]]]`
- **Mappings**
  - Mapping written using braces `{}`. An empty mapping `{}` is allowed. 
  - Key-value pairs must be separated with `:`, pairs with a comma. Trailing commas are not allowed.
    Keys can be a value of any supported type, including sequences, mappings and expression calls.
  - Expression calls in mapping values are evaluated. Expression calls in keys are not evaluated:
    the expression receives the call itself as a key, not its result. 
  - Duplicate keys are not allowed and cause a parsing error. Keys are compared the same way as Python `dict` keys.
  - Calls are compared by their written form, the name and the arguments: `{$a: x, $a(): y}` is a duplicate-key error, 
    and `{$a(1): x, $a(2): y}` is valid.


## Architecture


### Fundamentals
The architecture of expressions consists of the following parts:

- **Traits**: small pieces of data that are provided to expression callables.
- **Traits container**: a container that holds the traits provided to an expression callable.
- **Expression callable**: a callable that receives a traits container and the arguments passed
  by the user, and returns the value of the expression.
- **Renderer**: an optional callable that receives a traits container and the value returned by
  an expression callable, and returns the string that is inserted into the text. Usually it is
  stored in the same class as its expression callable.
- **Expression definition**: an object that stores an expression callable, an optional renderer, 
  documentation and required trait types.
- **Expression category**: a named group of expressions, shown to users as a folder in the expressions list.
  A category has a name and a description, and categories form a tree. A category is identified
  by a path of IDs from the root, e.g. `('general', 'math')`.
- **Situation**: a moment when a text with expressions is used, e.g. a reply to a new order or to a review.
  Situations form a graph: each situation has one or more parents and inherits expressions
  registered in them. The root situation (`hubplatform.always`) contains expressions that are available
  at any moment. An expression is registered in one situation and is available in it and in its descendants.
  If the same call key is registered in several of them, the closest to the situation wins.
  Situations only describe where an expression is meant to be used, and are used to show expressions
  in the UI. Which expression is executed is decided by its required traits.
- **Expressions manager**: an object that owns everything above: registered expressions, the categories tree,
  the situations graph and trait providers. It evaluates texts: parses expressions in a text, collects traits
  for an event, selects an expression for each call, executes it with the user's arguments, renders the result and
  inserts it into the text.
