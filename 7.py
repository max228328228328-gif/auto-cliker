class Book:
    def __init__(self, title="", author="", year=0):
        self.__title = title
        self.__author = author
        self.__year = year
    def set_title(self, title):
        self.__title = title
    def set_author(self, author):
        self.__author = author
    def set_year(self, year):
        self.__year = year
    def get_title(self):
        return self.__title
    def get_author(self):
        return self.__author
    def get_year(self):
        return self.__year
    def display_info(self):
        print(f"Название: '{self.__title}' | Автор: {self.__author} | Год издания: {self.__year}")
if __name__ == "__main__":
    book1 = Book("Преступление и наказание", "Фёдор Достоевский", 1866)
    book2 = Book()
    book2.set_title("Мастер и Маргарита")
    book2.set_author("Михаил Булгаков")
    book2.set_year(1967)
    book3 = Book("Капитанская дочка", "Александр Пушкин", 1836)
    print("Список книг:")
    book1.display_info()
    book2.display_info()
    book3.display_info()
