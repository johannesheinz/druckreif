# One function in many languages

## go

```go
func Sum(values []int) (total int) {
	for _, v := range values {
		total += v
	}
	return total
}
```

## rust

```rust
pub fn sum(values: &[i64]) -> i64 {
    values.iter().copied().sum() // no overflow check
}
```

## python

```python
def total(values: list[int]) -> int:
    """Return the sum of all values."""
    return sum(values)
```

## kotlin

```kotlin
fun total(values: List<Int>): Int = values.fold(0) { acc, v -> acc + v }
```

## elixir

```elixir
def total(values), do: Enum.reduce(values, 0, &(&1 + &2))
```

## java

```java
static int total(List<Integer> values) {
    return values.stream().mapToInt(Integer::intValue).sum();
}
```

## typescript

```typescript
export const total = (values: readonly number[]): number =>
  values.reduce((a, b) => a + b, 0);
```

## bash

```bash
total=0
for v in "$@"; do total=$((total + v)); done
echo "$total"
```

## yaml

```yaml
service:
  name: totals
  replicas: 3
  env: { LOG_LEVEL: debug }
```

## diff

```diff
-return a + b
+return Math.addExact(a, b);
```

## unknownlang

```unknownlang
this language does not exist { } \ # $ % ^ & _ ~
```
