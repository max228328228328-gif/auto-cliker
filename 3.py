class Car:
    def __init__(self, mark, model, year):
        self.mark = mark
        self.model = model
        self.year = year

class Customer:
    def __init__(self, number, name):
        self.number = number
        self.name = name

class Service:
    def __init__(self):
        self.Car = []
        self.Customer = []

    def add_car(self, car, customer):
        self.Car.append(car)
        self.Customer.append(customer)

    def show_information(self):
        for car, customer in zip(self.Car, self.Customer):
            print("Марка:", car.mark, "Модель:", car.model, "Год:", car.year)
            print("Клиент:", customer.name, "Номер:", customer.number)

service = Service()
service.add_car(Car("Toyota", "Camry", 2020), Customer(1, "Иван"))
service.add_car(Car("BMW", "X5", 2019), Customer(2, "Пётр"))
service.add_car(Car("BMW", "X3", 2000), Customer(3, "Максим"))
service.show_information()