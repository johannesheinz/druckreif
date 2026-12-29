---
lang: en
---

# Hidden code in the language of a code block

The language is text from the document. It must never run as code.

~~~ x```#("INJ"+"ECTED")```
first block
~~~

~~~ `````#("INJ"+"ECTED")
second block
~~~

~~~ {.x```#("INJ"+"ECTED")```}
third block
~~~

~~~ python```#("INJ"+"ECTED")```
def fourth_block():
~~~

~~~ x]\number\numexpr6*7*1111\relax
fifth block
~~~

Normal languages still work:

```c++
int sixth_block = 1;
```

```objective-c
int seventh_block = 1;
```
