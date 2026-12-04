"""Reglas puras del rompecabezas deslizante: modelo del tablero, adyacencia, movimientos y detección de resolución.

Este módulo depende solo de la biblioteca estándar. No tiene dependencias de base de datos, HTTP,
reloj ni Django, por lo que puede importarse y probarse de forma aislada.

Un tablero es una tupla plana de enteros en orden de filas. Las fichas ``1 .. size*size-1``
aparecen una vez cada una y ``0`` es el hueco. La disposición objetivo es la de las fichas en orden
ascendente, con el hueco en la última casilla.
"""

import random
from math import isqrt
from types import MappingProxyType

SUPPORTED_SIZES = (3, 4, 5)
GAP = 0
# Longitud del paseo aleatorio de mezcla por tamaño de tablero.
DEFAULT_STEPS = MappingProxyType({3: 40, 4: 100, 5: 200})

Board = tuple[int, ...]


class InvalidBoard(ValueError):
    """El tamaño no es compatible o las casillas no forman un tablero válido."""


class InvalidMove(Exception):
    """La ficha no está en el tablero o no comparte un borde con el hueco."""


def validate_board(board: Board, size: int) -> None:
    """Lanza InvalidBoard si ``board`` no es un tablero válido de ``size``."""
    if size not in SUPPORTED_SIZES:
        raise InvalidBoard(f"unsupported size: {size!r}")
    if len(board) != size * size:
        raise InvalidBoard(f"expected {size * size} cells, got {len(board)}")
    if sorted(board) != list(range(size * size)):
        raise InvalidBoard("a board holds each tile once plus exactly one gap")


def solved_board(size: int) -> Board:
    """Devuelve la disposición objetivo de ``size``."""
    if size not in SUPPORTED_SIZES:
        raise InvalidBoard(f"unsupported size: {size!r}")
    return (*range(1, size * size), GAP)


def is_solved(board: Board) -> bool:
    """Devuelve True si y solo si ``board`` equivale a la disposición objetivo de su tamaño."""
    size = isqrt(len(board))
    return size in SUPPORTED_SIZES and tuple(board) == solved_board(size)


def neighbors(board: Board, size: int) -> frozenset[int]:
    """Devuelve las fichas que comparten un borde con el hueco (las fichas móviles)."""
    validate_board(board, size)
    return frozenset(board[i] for i in _adjacent_cells(board.index(GAP), size))


def apply_move(board: Board, size: int, tile: int) -> Board:
    """Devuelve un tablero nuevo con ``tile`` intercambiada con el hueco.

    Lanza InvalidMove si la ficha no está en el tablero o no es adyacente al hueco.
    El tablero de entrada nunca se modifica.
    """
    validate_board(board, size)
    gap = board.index(GAP)
    if tile == GAP or tile not in board:
        raise InvalidMove(f"tile {tile!r} is not on the board")
    position = board.index(tile)
    if position not in _adjacent_cells(gap, size):
        raise InvalidMove(f"tile {tile!r} is not next to the gap")
    return _swap(board, gap, position)


def tile_in_place(board: Board, tile: int) -> bool:
    """Devuelve True si ``tile`` está en su casilla objetivo.

    Lanza InvalidMove si ``tile`` no es una ficha numerada del tablero.
    """
    if not 1 <= tile < len(board) or tile not in board:
        raise InvalidMove(f"tile {tile!r} is not on the board")
    return board.index(tile) == tile - 1


def is_solvable(board: Board) -> bool:
    """Devuelve True si ``board`` puede alcanzar la disposición objetivo con movimientos legales.

    Se decide por la paridad de las inversiones, con independencia de cómo se generó el tablero.
    La disposición objetivo tiene el hueco en la última casilla, por lo que con un ancho impar el
    número de inversiones debe ser par; con un ancho par, las inversiones más la fila del hueco
    contada desde abajo (empezando en 1) deben ser impares.
    """
    size = isqrt(len(board))
    validate_board(board, size)
    tiles = [tile for tile in board if tile != GAP]
    inversions = sum(
        1
        for i, tile in enumerate(tiles)
        for later in tiles[i + 1 :]
        if tile > later
    )
    if size % 2 == 1:
        return inversions % 2 == 0
    gap_row_from_bottom = size - board.index(GAP) // size
    return (inversions + gap_row_from_bottom) % 2 == 1


def shuffle(size: int, rng: random.Random, steps: int | None = None) -> Board:
    """Devuelve un tablero resoluble y no resuelto, alcanzado mediante un paseo aleatorio desde el objetivo.

    Cada paso desliza una ficha hacia el hueco, por lo que el resultado es resoluble
    por construcción. Ningún paso deshace el anterior. Se hace una llamada a
    ``rng.choice`` por paso, a partir de una lista ordenada de fichas candidatas, de modo
    que la misma semilla produce siempre el mismo tablero. Si el paseo termina en el objetivo,
    se vuelve a generar. ``steps`` vale ``DEFAULT_STEPS[size]`` por omisión.
    """
    if size not in SUPPORTED_SIZES:
        raise InvalidBoard(f"unsupported size: {size!r}")
    if steps is None:
        steps = DEFAULT_STEPS[size]
    if steps < 1:
        raise ValueError("steps must be at least 1")
    while True:
        board = _random_walk(size, rng, steps)
        if not is_solved(board):
            return board


def _random_walk(size: int, rng: random.Random, steps: int) -> Board:
    cells = list(solved_board(size))
    gap = cells.index(GAP)
    previous_tile = None
    for _ in range(steps):
        candidates = sorted(
            cells[i] for i in _adjacent_cells(gap, size) if cells[i] != previous_tile
        )
        tile = rng.choice(candidates)
        target = cells.index(tile)
        cells[gap], cells[target] = tile, GAP
        gap = target
        previous_tile = tile
    return tuple(cells)


def _adjacent_cells(index: int, size: int) -> list[int]:
    """Índices de las casillas que comparten un borde con ``index``: sin diagonales ni vuelta al inicio."""
    row, col = divmod(index, size)
    cells = []
    if row > 0:
        cells.append(index - size)
    if row < size - 1:
        cells.append(index + size)
    if col > 0:
        cells.append(index - 1)
    if col < size - 1:
        cells.append(index + 1)
    return cells


def _swap(board: Board, i: int, j: int) -> Board:
    cells = list(board)
    cells[i], cells[j] = cells[j], cells[i]
    return tuple(cells)
