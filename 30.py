input_string = input("ВВедите строки через пробел:")

string_list = input_string.split()
print('\nСтроки, содержащие не менее 5 символов:')

for line in string_list:
    if len(line) >= 5:
        print(line)