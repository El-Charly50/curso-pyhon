def saludos(nombre):
    print("¡Hola " + nombre + "!")
    print("¿Cómo estás ?")

def main():
    nombre_usuario = input("Por favor, introduce tu nombre: ")
    saludos(nombre_usuario)

if __name__ == "__main__":
    main()