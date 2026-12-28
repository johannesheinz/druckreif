---
title: Ready to print
subtitle: Plain Markdown in, a well-set document out
lang: en
---

Good typography is easy to overlook and hard to do without. **druckreif** takes the Markdown you already write and sets it with care: even spacing, *real italics*, proper “quotes” and margins that leave room to breathe.[^1]

![From a text file to a finished page](images/pipeline.png){width=88%}

## Code that reads well

```python
# Count the words that matter
def density(text: str, common: set[str]) -> float:
    words = text.lower().split()
    return sum(w not in common for w in words) / len(words)
```

## Facts at a glance

| Feature | Details | Status |
|:--|:--|:-:|
| Input | One `.md` file, or a ZIP with images | ✅ |
| Scripts | Ελληνικά, Русский, 日本語, 中文 | ✅ |
| Safety | No raw HTML, no remote images | ✅ |

> [!TIP]
> Every theme is a small JSON file. Copy one, change the fonts and colors, and make it yours.

## Formulas included

A line is comfortable to read at about $n \approx 66$ characters, and the headings grow by a fixed ratio $r$:

$$s_k = s_0 \cdot r^{k}, \qquad 1 < r \le 1.6$$

[^1]: Two-sided themes also mirror their margins and add space for the binding.
