elements = list(map(float, input('Введите элементы списка через пробел:').split()))

a = float(input("Введите начало интервала(a):"))
b = float(input("Введите конец интервала (b):"))

start, end = min(a, b), max(a, b)

total_sum = sum(x for x in elements if start <= x <= end)

print(f'Сумма элементов в интервале от {start} до {end}: {total_sum}')