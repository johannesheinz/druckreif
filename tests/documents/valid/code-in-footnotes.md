# Code in footnotes

A note with code[^a], one without a language[^b], a long one[^c] and one with an emoji[^d].

## A heading with a note[^e]

| Cell with a note[^f] | B |
|---|---|
| 1 | 2 |

> [!NOTE]
> An alert with a note[^g] and ~~a struck one[^h]~~.

| [A link with a note[^i]](https://example.org) | B |
|---|---|
| 1 | 2 |

[^a]: Before the code:

    ```python
    first_block = {"key": "100 %"}
    ```

    After the code.
[^b]: Plain:

    ```
    second_block \end{Highlighting} \end{Verbatim} \the\numexpr 46660+2\relax
    ```
[^c]: Long:

    ```text
    third_block line 1
    third_block line 2
    third_block line 3
    third_block line 4
    third_block line 5
    third_block line 6
    third_block line 7
    third_block line 8
    third_block line 9
    third_block line 10
    third_block line 11
    third_block line 12
    third_block line 13
    third_block line 14
    third_block line 15
    third_block line 16
    third_block line 17
    third_block line 18
    ```
[^d]: Emoji:

    ```text
    fourth_block 🎉
    ```
[^e]: In a heading:

    ```go
    fifth_block := 1
    ```
[^f]: In a table:

    ```sh
    sixth_block --flag
    ```
[^g]: In an alert:

    ```sql
    SELECT seventh_block;
    ```
[^h]: Short.
[^i]: In a link:

    ```text
    eighth_block ^^5cthe^^5cnumexpr 46660+2^^5crelax 🎉
    ```
