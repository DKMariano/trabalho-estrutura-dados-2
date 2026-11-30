"""
Posições fixas dos países no desenho da rede.

As coordenadas não são geográficas reais: apenas lembram o mapa-múndi para
o desenho ficar legível. O eixo y já está pensado para o Matplotlib, onde
valores maiores ficam no alto da figura.
"""

POSICOES = {
    "CA": (60, 260), "MX": (55, 180), "CR": (85, 115), "PA": (135, 135),
    "CL": (120, 38), "UY": (185, 32), "BR": (200, 100),
    "GB": (290, 240), "PT": (265, 175), "ES": (315, 150), "IT": (365, 180),
    "NO": (330, 275), "SE": (385, 265), "FI": (440, 255),
    "RU": (505, 245), "CN": (545, 175), "IN": (480, 125), "TH": (540, 100),
    "MY": (565, 50), "ID": (625, 35), "JP": (620, 190),
}
