"""Ukuran alas dan posisi penanda dalam milimeter."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Board:
    label: str
    dictionary: str
    size: tuple
    marker: int
    positions: tuple
    roi: tuple


BOARDS = {
    'legacy': Board('A4 landscape 5×5', 'DICT_5X5_100', (297, 210), 30,
                    ((12, 12), (255, 12), (255, 168), (12, 168)), (48, 48, 249, 162)),
    'a4_25': Board('A4 25 mm', 'DICT_4X4_50', (210, 297), 25,
                   ((12, 13), (173, 13), (173, 259), (12, 259)), (47, 49, 163, 245)),
    'a4_30': Board('A4 30 mm', 'DICT_4X4_50', (210, 297), 30,
                   ((11, 11), (169, 11), (169, 255), (11, 255)), (47, 49, 163, 245)),
}


def print_scale(settings, profile):
    if profile == 'legacy':
        scale = settings.get('marker_mm', 30) / 30
        return scale, scale
    return tuple((settings.get(f'printed_{axis}_100mm') or 100) / 100 for axis in ('x', 'y'))
