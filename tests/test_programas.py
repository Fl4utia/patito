"""
Pruebas de ejecucion completas (programas de tests/programas/).

Cada prueba compila un programa, lo ejecuta en la maquina virtual con
entradas fijas para read() y compara la salida de print().

Como correrlo:
    python -m pytest tests/test_programas.py -v
"""
from pathlib import Path

import pytest

from generated.main import analizar_semantica
from semantics.maquina_virtual import MaquinaVirtual, ErrorEjecucion

CARPETA = Path(__file__).parent / "programas"


def ejecutar_fuente(fuente, entradas=()):
    errores, directorio, fila = analizar_semantica(fuente)
    assert fila is not None, "el programa tiene errores lexicos o de sintaxis"
    assert errores == []
    return MaquinaVirtual(fila, directorio, [str(e) for e in entradas]).ejecutar()


def ejecutar(nombre, entradas=()):
    return ejecutar_fuente((CARPETA / nombre).read_text(encoding="utf-8"), entradas)


def numeros(salida):
    """Solo los valores numericos impresos (sin letreros)."""
    return [v for v in salida if not isinstance(v, str)]


FACTORIAL = ["factorial_main.txt", "factorial_ciclico.txt", "factorial_recursivo.txt"]
FIBONACCI = ["fibonacci_ciclico.txt", "fibonacci_recursivo.txt"]


# ---------------------------------------------------------------------
# FACTORIAL: main, ciclico en funcion y recursivo
# ---------------------------------------------------------------------
@pytest.mark.parametrize("archivo", FACTORIAL)
@pytest.mark.parametrize("n, esperado", [(0, 1), (1, 1), (5, 120), (10, 3628800)])
def test_factorial(archivo, n, esperado):
    assert numeros(ejecutar(archivo, [n])) == [n, esperado]


@pytest.mark.parametrize("archivo", FACTORIAL)
def test_factorial_negativo(archivo):
    salida = ejecutar(archivo, [-3])
    assert salida[-1] == "No existe el factorial de un negativo"


# ---------------------------------------------------------------------
# FIBONACCI: main, ciclico en funcion y recursivo
# ---------------------------------------------------------------------
SERIE = [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]


@pytest.mark.parametrize("n", [0, 1, 2, 10])
def test_fibonacci_main(n):
    salida = ejecutar("fibonacci_main.txt", [n])
    assert numeros(salida) == SERIE[:n]
    assert salida[-1] == "Fin de la serie"


@pytest.mark.parametrize("archivo", FIBONACCI)
@pytest.mark.parametrize("n", [0, 1, 2, 10])
def test_fibonacci_funcion(archivo, n):
    # Cada linea imprime: "fib(", i, ") =", fib(i)
    pares = numeros(ejecutar(archivo, [n]))
    assert pares[0::2] == list(range(n))
    assert pares[1::2] == SERIE[:n]


def test_versiones_coinciden():
    """Las tres versiones de cada algoritmo dan el mismo resultado."""
    assert len({tuple(numeros(ejecutar(a, [7]))) for a in FACTORIAL}) == 1
    assert len({tuple(numeros(ejecutar(a, [8]))[1::2]) for a in FIBONACCI}) == 1
    assert numeros(ejecutar("fibonacci_main.txt", [8])) == numeros(ejecutar(FIBONACCI[0], [8]))[1::2]


# ---------------------------------------------------------------------
# CONTROL DE FLUJO
# ---------------------------------------------------------------------
def test_control_flujo():
    salida = ejecutar("control_flujo.txt", [5])
    texto = [str(v) for v in salida]

    # 1) if/else anidados dentro de while
    assert texto[1:13] == [
        "1", "es impar",
        "2", "es par y menor o igual que 3",
        "3", "es impar",
        "4", "es par y mayor que 3",
        "5", "es impar",
        "6", "es par y mayor que 3",
    ]
    # 2) while anidado: 9 productos de la tabla 3x3
    inicio = texto.index("2) while anidado (tabla de multiplicar 3x3)") + 1
    fin = texto.index("3) while que nunca entra e if sin else falso")
    tabla = salida[inicio:fin]
    assert len(tabla) == 9 * 5
    assert tabla[4::5] == [i * j for i in (1, 2, 3) for j in (1, 2, 3)]
    # 3) ninguno de los dos bloques se ejecuta
    assert "esto no se imprime" not in texto and "esto tampoco" not in texto
    # 4) expresiones
    inicio = texto.index("4) expresiones: precedencia, signo y float") + 1
    assert numeros(salida[inicio:inicio + 12]) == [3, 14, 20, 2, 6, 2.5]
    # 5) suma con valor leido
    assert salida[-4:] == ["suma de 1 a", 5, "=", 15]


# ---------------------------------------------------------------------
# CONTEXTOS (globales, locales, llamadas anidadas y recursion)
# ---------------------------------------------------------------------
def test_contextos():
    salida = ejecutar("contextos.txt")

    def despues_de(letrero, cuantos=1):
        i = salida.index(letrero) + 1
        return salida[i:i + cuantos]

    assert despues_de("g =") == [10]                       # void modifica global
    assert despues_de("3^2 + 4^2 =", 3) == [25, "y g =", 11]  # funciones anidadas
    assert despues_de("cuadrado(cuadrado(2)) =") == [16]   # llamada en argumento
    assert despues_de("suma_cuadrados(cuadrado(1), 2 + 1) =") == [10]
    assert despues_de("promedio * 2 =") == [6.0]
    assert despues_de("cuadrado(3) + cuadrado(2) * 2 =") == [17]

    # Recursion: al regresar, cada nivel conserva su propia local
    inicio = salida.index("5) recursion: cada llamada conserva sus locales") + 1
    niveles = salida[inicio:inicio + 16]
    assert niveles[1::4] == [0, 1, 2, 3]
    assert niveles[3::4] == [0, 10, 20, 30]
    assert despues_de("regreso de profundidad =") == [30]

    # Llamadas en condiciones de while e if
    assert despues_de("6) llamada dentro de condiciones y ciclos", 4) == [
        3, "al cuadrado pasa de 8", 4, "al cuadrado pasa de 8",
    ]
    assert salida[-2:] == ["g final =", 5]


def test_mismo_nombre_local_en_distintas_funciones():
    """Dos funciones pueden usar el mismo nombre de local sin interferir."""
    salida = ejecutar_fuente("""program locales;
var r : int;
int f(n : int) [ var t : int; { t = n + 100; return t; } ];
int g(n : int) [ var t : int; { t = f(n) * 2; return t + n; } ];
main { r = g(1); print(r); }
end""")
    assert salida == [203]


def test_recursion_infinita_se_detiene():
    with pytest.raises(ErrorEjecucion, match="Desbordamiento de pila"):
        ejecutar_fuente("""program infinito;
var r : int;
int f(n : int) [ { return f(n + 1); } ];
main { r = f(0); }
end""")
