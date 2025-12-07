# python_gui/ui_config.py
from typing import Dict, Any, List

# Lista de ataques disponibles
ATTACK_NAMES: List[str] = [
    "RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva",
    "DrenajeEscudo", "CampoFuerza", "ContramedidaEMP", "BombaHumo",
    "ReparacionRapida", "Sobrecarga"
]

# Conjunto de ataques ofensivos (el resto se considera defensivo)
OFFENSIVE = {"RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva", "Sobrecarga"}

# Costos de energía (EN) por ataque
ATTACK_COSTS: Dict[str, float] = {
    "RayoLaser": 15.0,
    "MisilPlasma": 10.0,
    "PulsoIones": 12.0,
    "MinaExplosiva": 11.0,
    "DrenajeEscudo": 14.0,
    "CampoFuerza": 15.0,
    "ContramedidaEMP": 12.0,
    "BombaHumo": 9.0,
    "ReparacionRapida": 10.0,
    "Sobrecarga": 20.0,
    # "CargaEnergia" es acción interna (recarga forzada) no elegible por jugador
}

# Propiedades visuales / animación por ataque (color: hex, size px, speed factor, type)
ATTACK_VIS: Dict[str, Dict[str, Any]] = {
    "RayoLaser":        {"color":"#4EE2FF", "size":6,  "speed":12, "type":"beam",   "label": "Rayo L"},
    "MisilPlasma":      {"color":"#FF7C7C", "size":10, "speed":8,  "type":"missile","label": "Misil P"},
    "PulsoIones":       {"color":"#E4FF7C", "size":14, "speed":6,  "type":"pulse",  "label": "Pulso I"},
    "MinaExplosiva":    {"color":"#FFB84D", "size":18, "speed":0,  "type":"bomb",   "label": "Mina E"},
    "DrenajeEscudo":    {"color":"#B3FFFF", "size":12, "speed":7,  "type":"beam",   "label": "Drenaje E"},
    "CampoFuerza":      {"color":"#B9B9FF", "size":0,  "speed":0,  "type":"shield", "label": "Campo F"},
    "ContramedidaEMP":  {"color":"#C8C8C8", "size":0,  "speed":0,  "type":"emp",    "label": "EMP"},
    "BombaHumo":        {"color":"#888888", "size":0,  "speed":0,  "type":"smoke",  "label": "Bomba H"},
    "ReparacionRapida": {"color":"#7CFFB8", "size":0,  "speed":0,  "type":"heal",   "label": "Rep. Ráp"},
    "Sobrecarga":       {"color":"#FF5DAF", "size":10, "speed":10, "type":"charge", "label": "Sobrecarga"},
    "CargaEnergia":     {"color":"#6bd3ff", "size":0,  "speed":0,  "type":"heal",   "label": "Recarga"},
}

# Helpers
def classify_attack(name: str) -> str:
    """Clasifica un ataque como Ofensivo (OFE) o Defensivo (DEF)."""
    return " (OFE)" if name in OFFENSIVE else " (DEF)"

def get_attack_display(name: str) -> str:
    """Retorna el nombre del ataque con su tipo y coste de energía."""
    cost = ATTACK_COSTS.get(name, 0.0)
    return f"{name}{classify_attack(name)} [EN: {cost:.0f}]"
